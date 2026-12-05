# @Id, @Version, @Transient, @Persistent, and Common Annotations

## 1. Annotations Provide Metadata to the Mapping Layer

In the **Mapping Metadata** chapter of the **SPRING_DATA_COMMONS** module, annotations are one source of information for the infrastructure to recognize the roles of data types and properties. Three questions must be distinguished: which property identifies the object, which properties participate in storage, and which mechanism executes write operations.

Spring Data Commons provides shared abstractions; the specific module and data store determine execution. Therefore, sharing a repository interface does not mean annotations work identically across all stores. Commons' foundational object mapping content applies to modules that implement mapping themselves; Spring Data JPA delegates mapping to the JPA provider. [Object Mapping Fundamentals](https://docs.spring.io/spring-data/commons/reference/object-mapping.html)

After this lesson, learners will be able to:

- Choose the right imports for identifier, version-control, and property-exclusion annotations.
- Explain the marker role of `@Persistent` and the limits of shared metadata.
- Read a domain model to predict persisted data, reconstructed data, and in-memory-only data.
- Connect metadata with CRUD, custom repositories, projections, Query by Example, and auditing while still verifying store capabilities.

## 2. Four Core Annotations

The annotations in the table belong to the `org.springframework.data.annotation` package.

| Annotation | Question Answered | What to Distinguish |
| --- | --- | --- |
| `@Id` | Which property is the identifier? | Marking an identifier does not simultaneously define an ID generation strategy. |
| `@Version` | Which property holds the version to support optimistic locking? | Having version metadata still requires a write path that enforces version checking. |
| `@Transient` | Which property is excluded from the persistence mechanism? | Not synonymous with hiding the property from JSON or the UI. |
| `@Persistent` | Which type, field, or parameter is marked as persistence-related? | A generic marker that does not replace store-specific mapping configuration. |

Short names are easily confused when an IDE auto-adds imports. Checking the full package is the first step when reading an entity. The common annotation catalog is described in [the annotation package API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/annotation/package-summary.html).

## 3. @Id: Identifying Entity Identity

### 3.1. Explicit Identifier Declaration

```java
import org.springframework.data.annotation.Id;

public class Customer {

    @Id
    private Long customerId;

    private String email;
}
```

`customerId` carries the identifier role even though the property name is not `id`. `@Id` can be declared on a field or method according to the annotation API. How the mapper handles the specific accessor still follows the active mapping model. [@Id API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/annotation/Id.html)

When declaring `CrudRepository<Customer, Long>`, the `Long` parameter expresses the ID type accepted by the repository API. Keep it aligned with the identifier type recognized by mapping. If the domain uses a string business code, the repository design must reflect that choice as well.

Distinguish three concepts in a customer problem:

- `customerId`: identity used to locate the right entity.
- `email`: business data that may need a separate uniqueness constraint.
- `version`: state serving concurrent-update detection.

Do not use `@Id` to infer uniqueness constraints for other properties, nor infer that `equals()` and `hashCode()` have been implemented properly. Those are separate design decisions to handle explicitly.

### 3.2. ID Generation Belongs to the Module and Database

With Spring Data JDBC, an auto-increment ID column can supply a value after insert; `@Id` merely identifies the property serving as the identifier. The database and schema must be prepared appropriately. With MongoDB, identifiers relate to the `_id` field and its own type-conversion rules. Do not carry over assumptions about auto-increment `Long` from JDBC to a document store. [JDBC: ID Generation](https://docs.spring.io/spring-data/relational/reference/jdbc/entity-persistence.html#id-generation), [MongoDB: ID handling](https://docs.spring.io/spring-data/mongodb/reference/mongodb/template-crud-operations.html#id-handling)

### 3.3. ID Relates to New-Entity Detection

Some default strategies inspect `null` ID, or `0` for primitives, to recognize new entities. When a `@Version` property exists, the infrastructure may inspect the version first; if implementing `Persistable`, `isNew()` can decide the state. Read the rules of the actual module. [Entity State Detection Strategies](https://docs.spring.io/spring-data/commons/reference/is-new-state-detection.html)

For example, assigning a UUID yourself before saving does not prove the entity already exists in the database. If the design uses pre-assigned IDs, choose an appropriate new-state detection mechanism instead of clearing the ID arbitrarily.

## 4. @Version: Detecting Updates Based on Stale Data

```java
import org.springframework.data.annotation.Version;

public class StockItem {

    @Version
    private Long version;
}
```

`@Version` marks the version property for optimistic locking. It differs from the application's release version number and from the last-updated timestamp. [@Version API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/annotation/Version.html)

### 4.1. A Lost-Update Scenario

Suppose two processes both read inventory at version `7`:

| Time | Process A | Process B | Stored Data |
| --- | --- | --- | --- |
| T1 | Reads quantity 20, version 7 | Reads quantity 20, version 7 | quantity 20, version 7 |
| T2 | Writes quantity 18 with version 7 | Has not written yet | quantity 18, version 8 |
| T3 | Completed | Writes quantity 19 with version 7 | Operation B must be rejected if the write path enforces version checking. |

The conditional update idea can be illustrated with SQL:

```sql
UPDATE stock_item
SET quantity = :new_quantity,
    version = version + 1
WHERE item_id = :item_id
  AND version = :expected_version;
```

This illustrates the principle, not universal SQL for every module. When an update fails to modify the expected record, the application needs to distinguish whether data was modified, deleted, or no longer meets business conditions.

Spring Data MongoDB describes adding the version to the write condition and throwing `OptimisticLockingFailureException` when data has changed. This mechanism requires write acknowledgement; only certain template CRUD operations handle version under the corresponding contract. [MongoDB: Optimistic Locking](https://docs.spring.io/spring-data/mongodb/reference/mongodb/template-crud-operations.html#optimistic-locking)

### 4.2. Usage Habits

- Let the persistence mechanism manage the version value in standard save flows.
- Use a type like `Long` when needing to represent an unversioned state as `null`, after checking the module's rules.
- Reload data before recomputing business operations after a conflict.
- If an API accepts edit requests from a stale screen, design how to carry or verify the version the user read.

Do not manually increment the version before each `save()` call. Do not endlessly retry a stale object. For inventory deduction, retrying must recompute against the new state and verify the condition remains valid; detecting a conflict does not decide how to reconcile it.

Bulk updates, hand-written SQL, and direct driver operations must be treated as separate write paths. When implementing them yourself, explicitly check where the version condition is added and where the write result is verified.

## 5. @Transient: Data Meaningful Only in Memory

```java
import org.springframework.data.annotation.Transient;

public class SearchResult {

    private String title;

    @Transient
    private String highlightedTitle;
}
```

In this example, `highlightedTitle` may be computed after querying to serve the results screen. The annotation excludes the property from the mapping framework's persistence; it does not turn it into a field read back from the database. This mechanism is independent of Java's `transient` keyword, which serves Java Serialization. [@Transient API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/annotation/Transient.html)

### 5.1. Distinguishing by Processing Layer

| Mechanism | Processing Layer to Check |
| --- | --- |
| `org.springframework.data.annotation.Transient` | Corresponding Spring Data persistence metadata. |
| `jakarta.persistence.Transient` | Mapping managed by the JPA provider. |
| Java `transient` keyword | Java Serialization; must check separately if a persistence library also interprets this modifier. |
| JSON control annotations | JSON serializer; cannot be inferred from persistence metadata. |

An unpersisted value can still appear in JSON, logs, or debuggers. If `temporaryToken` is sensitive data, choosing `@Transient` only addresses storage via the mapper; output control must be designed at the corresponding layer.

### 5.2. Computed Data and Constructors

For values derived from stored data, it is often clearer to compute them from the source properties:

```java
import java.math.BigDecimal;
import org.springframework.data.annotation.Transient;

public class Quote {

    private BigDecimal subtotal;
    private BigDecimal discount;

    @Transient
    public BigDecimal getPayableAmount() {
        return subtotal.subtract(discount);
    }
}
```

The example assumes the two source values are validly initialized. Annotating a getter only matters when the mapper recognizes the corresponding accessor.

Do not require a transient property to be reconstructed from a non-existent column or field. Choose a persistence constructor based on mappable data and supply derived values in application logic. Rules for handling transient parameters should be checked against the mapper version; do not design assuming the mapper can reconstruct data excluded from storage.

`@Transient` is also not a migration: adding the annotation does not delete SQL columns or old data already present in documents.

## 6. @Persistent: Common Marker for Metadata Infrastructure

`org.springframework.data.annotation.Persistent` is defined to identify types, fields, and parameters as persistent. This role differs from specifying a table, collection, column, or index. [@Persistent API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/annotation/Persistent.html)

The marker can be used inside a composed annotation:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import org.springframework.data.annotation.Persistent;

@Persistent
@Retention(RetentionPolicy.RUNTIME)
@Target(ElementType.TYPE)
public @interface DomainRecord {
}
```

This example only illustrates how to express metadata. A custom `DomainRecord` annotation does not yet provide mapping rules for a specific database, nor does it provide a repository registration mechanism.

When inspecting a class marked persistent, go on to determine:

1. Which module will manage this class?
2. Which mapping context recognizes it?
3. Where do table or collection naming rules come from?
4. Which constructor and properties does the mapper use?

Do not use `@Persistent` as a command to create tables, open transactions, or enable optimistic locking. When specific storage traits are needed, use the metadata and configuration supported by that module.

## 7. Common Annotations That Frequently Appear Together

### 7.1. @AccessType: Reading and Writing via Field or Property

`@AccessType` allows choosing `FIELD` or `PROPERTY`; the annotation's default is field access. [@AccessType API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/annotation/AccessType.html)

```java
import org.springframework.data.annotation.AccessType;

public class Contact {

    @AccessType(AccessType.Type.PROPERTY)
    private String displayName;

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
```

If a setter has side effects such as publishing events, making network calls, or writing additional data, object materialization can become hard to control. Keep property access operations simple and place business logic in clearly named methods.

### 7.2. @PersistenceCreator: Choosing How to Reconstruct Objects

This annotation marks the constructor or factory method preferred when instantiating an object from stored data. [@PersistenceCreator API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/annotation/PersistenceCreator.html)

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.PersistenceCreator;

public class Warehouse {

    @Id
    private final Long id;
    private final String name;

    @PersistenceCreator
    public Warehouse(Long id, String name) {
        this.id = id;
        this.name = name;
    }

    public Warehouse(String name) {
        this(null, name);
    }
}
```

The single-parameter constructor is convenient for business code; the two-parameter constructor serves full reconstruction. Matching parameter names to properties must be preserved during compilation, such as via `-parameters` per mapper requirements. When only one constructor exists, in many cases the infrastructure selects it automatically and does not need an annotation to disambiguate. [Object Mapping: object creation](https://docs.spring.io/spring-data/commons/reference/object-mapping.html#mapping.object-creation)

### 7.3. @ReadOnlyProperty: Readable, Skipped on Write

This is metadata for a property that is read-only to the mapping framework. Unlike transient, data can be reconstructed on read, but is not written out by the mapper through the corresponding persistence flow. [@ReadOnlyProperty API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/annotation/ReadOnlyProperty.html)

```java
import java.math.BigDecimal;
import org.springframework.data.annotation.ReadOnlyProperty;

public class BillingSummary {

    @ReadOnlyProperty
    private BigDecimal calculatedByDatabase;
}
```

A suitable scenario is a database-computed value that has a valid read mapping. The annotation does not create a generated column and does not promise to auto-reload the new value after `save()`. If you need the latest value, use a refresh or re-read mechanism supported by the module.

### 7.4. @TypeAlias and @Immutable

`@TypeAlias("invoice")` supplies an alias name used when writing type information through infrastructure that supports type metadata. It differs from a table or collection name; changing an alias must consider readability of existing data. [@TypeAlias API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/annotation/TypeAlias.html)

`@Immutable` expresses the immutable design intent of a persistent entity. It does not replace designing appropriate fields, constructors, and update APIs. When using immutable objects, always use the returned result from repository operations because the infrastructure may return a different instance.

### 7.5. Auditing Annotations

| Annotation | Business Metadata |
| --- | --- |
| `@CreatedDate` | Creation timestamp. |
| `@LastModifiedDate` | Last modification timestamp. |
| `@CreatedBy` | Creator principal. |
| `@LastModifiedBy` | Last modifier principal. |

Auditing must be enabled via module configuration. Determining the principal can use `AuditorAware<T>`; if only tracking timestamps, providing an auditor is not required. Auditing does not replace conflict detection via `@Version` and does not create a full history of every change. [Spring Data Commons: Auditing](https://docs.spring.io/spring-data/commons/reference/auditing.html)

## 8. Complete Model Example for Spring Data JDBC

This section chooses **Spring Data JDBC** for a concrete storage context. The application must have JDBC, datasource, and repository scanning configured; tables are created beforehand by the project's schema management tool. This is a learning example, not a standalone runnable configuration.

### 8.1. Invoice Aggregate

Illustrative Java file `Invoice.java`:

```java
package example.billing;

import java.math.BigDecimal;
import java.util.Objects;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Transient;
import org.springframework.data.annotation.Version;
import org.springframework.data.relational.core.mapping.Table;

@Table("invoice")
public class Invoice {

    @Id
    private Long id;

    @Version
    private Long version;

    private String code;
    private BigDecimal subtotal;
    private BigDecimal discount;

    @Transient
    private String uiLabel;

    public Invoice() {
    }

    public static Invoice draft(String code, BigDecimal subtotal) {
        Invoice invoice = new Invoice();
        invoice.code = Objects.requireNonNull(code);
        invoice.subtotal = Objects.requireNonNull(subtotal);
        invoice.discount = BigDecimal.ZERO;
        return invoice;
    }

    public void applyDiscount(BigDecimal amount) {
        Objects.requireNonNull(amount);
        if (amount.signum() < 0 || amount.compareTo(subtotal) > 0) {
            throw new IllegalArgumentException("Invalid discount");
        }
        this.discount = amount;
    }

    public Long getId() {
        return id;
    }

    public Long getVersion() {
        return version;
    }

    public String getCode() {
        return code;
    }

    public BigDecimal getSubtotal() {
        return subtotal;
    }

    public BigDecimal getDiscount() {
        return discount;
    }

    public String getUiLabel() {
        return uiLabel;
    }

    public void setUiLabel(String uiLabel) {
        this.uiLabel = uiLabel;
    }
}
```

`@Table` in the example belongs to the Relational module; `@Id`, `@Version`, and `@Transient` belong to Commons. The `invoice` table needs suitable columns for `id`, `version`, `code`, `subtotal`, and `discount`; `id` is configured as auto-generated according to the chosen database. No `ui_label` column is needed for the transient property. JDBC mapping combines conventions with annotation metadata. [Spring Data JDBC: Mapping](https://docs.spring.io/spring-data/relational/reference/jdbc/mapping.html)

The `draft()` factory creates a new business object. The no-arg constructor serves materialization under the mutable model in the example. Database constraints still need separate design: e.g., numeric precision for monetary amounts, non-null requirements, and uniqueness for invoice codes if required by the business.

Illustrative Java file `InvoiceRepository.java`:

```java
package example.billing;

import org.springframework.data.repository.CrudRepository;

public interface InvoiceRepository extends CrudRepository<Invoice, Long> {
}
```

### 8.2. Creation and Update Flow

The following code runs inside an application method injected with `InvoiceRepository repository`:

```java
Invoice saved = repository.save(
    Invoice.draft("INV-2026-008", new BigDecimal("120000"))
);

Long invoiceId = saved.getId();

Invoice loaded = repository.findById(invoiceId).orElseThrow();
loaded.setUiLabel("Invoice: " + loaded.getCode());
loaded.applyDiscount(new BigDecimal("10000"));

Invoice updated = repository.save(loaded);
```

Reading the code by metadata role:

- ID identifies the invoice being retrieved and updated.
- Version carries comparison data when the write flow enforces optimistic locking.
- `subtotal` and `discount` are data that must be retained for business calculations.
- `uiLabel` serves display on the current instance, not state to be reconstructed on every read.

Do not infer the initial version value from the `Long` type name; use the actual rules of the module and version running. When two requests edit the same invoice concurrently, the service layer must have a conflict-handling policy rather than silently overwriting with a stale object.

## 9. Reading Metadata When Extending Repositories

When writing repository fragments, converters, or diagnostic utilities, use metadata abstractions instead of guessing that ID is always named `id`.

Example utility accepting a `PersistentEntity` provided by the active mapping context:

```java
import org.springframework.data.mapping.PersistentEntity;
import org.springframework.data.mapping.PersistentProperty;

public final class MetadataPrinter {

    private MetadataPrinter() {
    }

    public static void print(PersistentEntity<?, ?> entity) {
        for (PersistentProperty<?> property : entity) {
            System.out.printf(
                "%s: id=%s, version=%s, writable=%s%n",
                property.getName(),
                property.isIdProperty(),
                property.isVersionProperty(),
                property.isWritable()
            );
        }
    }
}
```

`PersistentProperty` provides checks such as `isIdProperty()`, `isVersionProperty()`, and `isWritable()`. When writing reusable tools, this expresses intent more clearly than merely reading field names via reflection. [PersistentProperty API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/mapping/PersistentProperty.html)

Obtain the entity from the actual module's mapping context. A tool creating a standalone context may miss converters or mapping rules configured in the application. Do not assume transient properties necessarily appear in the persistent properties list and wait for `isTransient()` to report `true`; the infrastructure may have already excluded them before iteration.

## 10. Connecting with Other Shared Abstractions

| Abstraction | What to Check in Metadata |
| --- | --- |
| CRUD repository | ID type, new-entity detection, and version of the instance being saved. |
| Derived query | Property name belongs to the model recognized by the module; store-specific query rules. |
| Pagination and sorting | Property to sort by can map to store data and is supported by queries. |
| Projection | Returned fields can be selected or computed per module-supported projection mechanisms. |
| Query by Example | Which probe properties participate in mapping and matching per module rules. |
| Repository fragment | Whether custom write paths preserve necessary ID, version, and auditing rules. |

Do not use a transient `uiLabel` property as if it were an SQL column eligible for `ORDER BY`. If the product needs sorting by a composite label, explicit options include a query expression, intentionally persisted data, or in-memory processing after accepting pagination trade-offs. Evaluate each option against the data and store capabilities.

Projections define result shape; persistence annotations define model metadata. The two concepts are related but do not replace each other. A projection with a computed getter does not prove the corresponding domain needs an extra persistent field.

## 11. Common Confusions

| Symptom | What to Revisit |
| --- | --- |
| JPA entity does not recognize ID properly | Check `jakarta.persistence.Id` import and JPA provider rules, instead of using Commons annotations out of habit. |
| Assuming `@Id` auto-generates UUID or auto-increment column | Check the actual module's ID generation strategy and schema. |
| `@Version` is present yet hand-written SQL overwrites | Check version condition and affected-rows check in the custom write path. |
| Transient value disappears after a fresh read | Check where display data is recomputed or re-assigned. |
| Unpersisted field still appears in responses | Check DTOs, projections, and serializer configuration. |
| Annotated `@Persistent` yet class is not handled as expected | Check managing module, scanning, and mapping context. |
| Read-only value unchanged immediately after `save()` | Check mechanism to fetch database-computed values back. |
| Auditing annotations are not populated | Check the module's auditing configuration and auditor source. |

With Spring Data JPA, `save()` coordinates with `EntityManager.persist()` or `merge()`, and new-entity detection has its own rules, including differences with primitive versions. Do not apply JDBC or MongoDB assumptions directly to JPA flows. [Spring Data JPA: Persisting Entities](https://docs.spring.io/spring-data/jpa/reference/jpa/entity-persistence.html)

## 12. Guiding Principles

Before adding an annotation, determine which question it answers in the model. Use `@Id` for identity, `@Version` for version metadata, `@Transient` for data not participating in persistence, and `@Persistent` when needing a shared marker understood by the relevant infrastructure.

Then identify the executing module, read/write paths, and required configuration. A maintainable model clearly separates business data, persistence-managed data, and per-operation processing data; repositories and extensions rely on that exact metadata to behave consistently.
