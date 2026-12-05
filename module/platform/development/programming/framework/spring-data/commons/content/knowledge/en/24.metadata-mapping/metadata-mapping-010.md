# Boundaries Between Commons Mapping and External ORM-Managed Mapping

In Spring Data, the word "mapping" can refer to metadata describing the Java model, value conversion rules, or the full process of saving and reconstructing objects from a data store. These meanings are related, yet they do not belong to the same component.

Spring Data Commons provides shared abstractions for describing entities, properties, and type information. An integration module decides how to apply those abstractions to a specific store. When using Spring Data JPA, the ORM provider also manages a distinct set of responsibilities: mapping entities to tables, the persistence context, change tracking, and executing SQL.

Understanding this boundary helps you choose the right annotations, configure the right converters, and identify the responsible layer when a repository persists data differently from expectations.

## 1. Three Layers of Responsibility to Distinguish

A JPA repository can be viewed across three layers:

```mermaid
flowchart TD
    A[Application and domain model] --> B[Repository API and shared infrastructure]
    B --> C[Spring Data JPA]
    C --> D[JPA EntityManager]
    D --> E[ORM provider]
    E --> F[Relational database]
    B -. metadata abstractions .-> G[Spring Data Commons]
    C -. JPA integration metadata .-> G
```

The diagram illustrates roles; it does not claim every call always passes through each box like a fixed interceptor chain.

| Layer | Primary Question | Examples |
| --- | --- | --- |
| Spring Data Commons | Which types, properties, and repository abstractions exist for shared infrastructure use? | `PersistentEntity`, `PersistentProperty`, `MappingContext`, `Repository` |
| Store's Spring Data module | Which data-access API does the repository use? How is metadata interpreted for the store? | Spring Data JPA, Spring Data MongoDB, Spring Data JDBC |
| Underlying persistence technology | Under which persistence model is data mapped, read, written, and managed? | JPA provider such as Hibernate in a JPA application |

Not every Spring Data module places an ORM underneath. MongoDB has a document model; Spring Data JDBC has its own aggregate and relational mapping model. Sharing Commons does not give modules the same lifecycle or persistence capabilities.

In this lesson, "external ORM" refers to an ORM provider outside Spring Data Commons. For instance, JPA uses Hibernate or another compatible JPA provider; Spring Data JPA is the repository integration layer with JPA, not that ORM provider itself.

## 2. Mapping Metadata Differs from the Mapping Engine

### 2.1. Metadata Describes Java Objects

Metadata can answer:

- Which Java type is being described?
- Which persistent properties does it have?
- Which property serves as the identifier under the active metadata model?
- Does a property have a simple type, collection type, or nested type?
- Which annotations or details are needed by property-handling infrastructure?

Metadata lets multiple Spring Data features share an understanding of the domain model instead of each feature re-implementing class analysis.

### 2.2. The Mapping Engine Executes Persistence

An ORM may also have to answer:

- Which table is the entity stored in?
- Which column, data type, and conversion strategy does a property correspond to?
- Which relationships are associations, and which side owns the relationship?
- When should SQL `INSERT`, `UPDATE`, or `DELETE` be generated?
- Is the current object managed or detached?
- Which changes need to be synchronized on flush?
- Which version must be checked to perform optimistic locking?

Having metadata about a property does not mean Commons will generate SQL or track changes on the object holding that property.

For example, knowing that property `total` has type `Money` is not enough to know whether it will be stored as two columns, a JSON string, or a nested document. That decision belongs to the mapping model and configuration of the specific persistence technology.

### 2.3. Mapping Context Differs from Persistence Context

Two concepts with similar names have completely different purposes:

| Concept | Managed Objects | Purpose |
| --- | --- | --- |
| Spring Data `MappingContext` | Type and property metadata | Provides mapping model to infrastructure |
| JPA persistence context | Entity instances within a persistence context | Manages identity, managed state, and change synchronization |

Registering a class into a mapping context does not turn instances of that class into JPA managed entities. Reading metadata is also not equivalent to `EntityManager.find(...)`, `persist(...)`, or `merge(...)`.

## 3. Commons Metadata Abstractions

### `PersistentEntity`

`PersistentEntity` represents metadata of a persistent type in the mapping model in use. Depending on the implementation, it provides information such as the Java type, identifier property, version property, and persistent properties.

It describes a type, not an individual record in the database.

### `PersistentProperty`

`PersistentProperty` represents metadata of a single property. Infrastructure can use it to look up the property name, type, annotation details, and persistence characteristics supported by the implementation.

The Java property name does not have to match the storage field name. For instance, `status` can be mapped to column `order_status`.

### `MappingContext`

`MappingContext` supplies and connects entity and property metadata for a specific mapping model. Module-provided implementations can add interpretations suited to the store.

The snippet below illustrates reading metadata supported by a context:

```java
import org.springframework.data.mapping.PersistentEntity;
import org.springframework.data.mapping.PersistentProperty;
import org.springframework.data.mapping.context.MappingContext;

public final class MetadataInspector {

    private MetadataInspector() {
    }

    public static void printIdentityMetadata(
            MappingContext<?, ?> mappingContext,
            Class<?> domainType) {

        PersistentEntity<?, ?> entity =
                mappingContext.getRequiredPersistentEntity(domainType);

        PersistentProperty<?> idProperty = entity.getIdProperty();

        System.out.println("Java type: " + entity.getType().getName());

        if (idProperty == null) {
            System.out.println("No single id property exposed here");
            return;
        }

        System.out.println("Id property: " + idProperty.getName());
        System.out.println("Id Java type: " + idProperty.getType().getName());
    }
}
```

Limits of this example:

- You must pass the exact mapping context of the active module and model. Do not assume an application has only one mapping context.
- `getRequiredPersistentEntity(...)` requires the context to supply metadata; it is not a schema discovery tool for arbitrary classes.
- Composite identifier metadata may require APIs and interpretations specific to the integrated technology. Do not assume every entity has a single simple `id` field.
- This snippet does not prove the ORM has mapped the class, the schema is valid, or the database is connected.

With JPA, Spring Data JPA integrates metadata with the JPA metamodel, such as via `JpaMetamodelMappingContext`. Having shared abstractions does not mean a pure Commons context can replace all JPA metadata.

## 4. Crucial Rule: Identify Which Component Reads an Annotation

An annotation takes effect only when a responsible component reads and applies it.

```java
import jakarta.persistence.Id;
```

and:

```java
import org.springframework.data.annotation.Id;
```

are two different annotation types. Sharing the simple name `Id` does not create a universal contract across all stores.

| Intent | In a JPA Entity | In Other Spring Data Ecosystems |
| --- | --- | --- |
| Declare identifier | `jakarta.persistence.Id` or matching JPA mechanism | Modules may use `org.springframework.data.annotation.Id` |
| Exclude a property | `jakarta.persistence.Transient` per JPA rules | Commons has `org.springframework.data.annotation.Transient`, interpreted per module |
| Declare version | `jakarta.persistence.Version` | Commons has `org.springframework.data.annotation.Version` for supporting integrations |
| Instantiate object on read | Per JPA rules and provider capabilities | Some mapping engines use Commons' `@PersistenceCreator` |
| Record modifier/timestamps | Commons auditing annotations can be used with JPA integration | Requires auditing infrastructure of the corresponding module |

Do not use `org.springframework.data.annotation.Id` as a default replacement for `jakarta.persistence.Id` in JPA. Similarly, Commons' `@Version` annotation does not instruct a JPA provider to perform optimistic locking the way JPA's annotation does.

Modules may add support for certain shared annotations. When evaluating an annotation, know its full package and which component reads it.

### An Easy-to-Miss Import Mistake

```java
import jakarta.persistence.Entity;
import org.springframework.data.annotation.Id;

@Entity
public class Product {

    @Id
    private Long id;
}
```

At a quick glance this looks reasonable, but `@Id` here is not JPA's identifier annotation. Do not rely on Commons recognizing an identifier marker to assume the JPA provider will accept this entity.

For JPA entities, declare identifiers according to JPA. Also do not add two identifier annotations from different frameworks just to make startup errors go away: that can mask an inconsistent metadata model.

## 5. JPA Example: Each Mapping Rule Has an Owning Component

Assume the application has configured Spring Data JPA, a JPA provider, a datasource, a transaction manager, and component scanning for package `com.example.order`. Each `public` type below sits in a file of the same name. The example uses the `jakarta.persistence` namespace and Java with `record` support.

### 5.1. Entity Using JPA Mapping

```java
package com.example.order;

import jakarta.persistence.Column;
import jakarta.persistence.Convert;
import jakarta.persistence.Embedded;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import java.util.Objects;

@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {

    @Id
    @GeneratedValue
    private Long id;

    @Version
    private Long version;

    @Convert(converter = OrderCodeConverter.class)
    @Column(name = "order_code", nullable = false, unique = true, length = 50)
    private OrderCode code;

    @Embedded
    private Money total;

    @Enumerated(EnumType.STRING)
    @Column(name = "order_status", nullable = false, length = 20)
    private OrderStatus status;

    protected PurchaseOrder() {
    }

    public PurchaseOrder(OrderCode code, Money total) {
        this.code = Objects.requireNonNull(code);
        this.total = Objects.requireNonNull(total);
        this.status = OrderStatus.NEW;
    }

    public Long getId() {
        return id;
    }

    public void markPaid() {
        this.status = OrderStatus.PAID;
    }
}
```

```java
package com.example.order;

public enum OrderStatus {
    NEW,
    PAID
}
```

Because `@Id` is on a field, the example uses field access according to JPA rules. The ORM does not need public setters to access these persistent fields.

Corresponding responsibilities:

| Declaration | Meaning in Example | Primary Executing Component |
| --- | --- | --- |
| `@Entity`, `@Table` | Type is an entity and expected table name | JPA provider |
| `@Id`, `@GeneratedValue` | Identifier and configured identifier generation strategy | JPA provider |
| `@Version` | State serving optimistic locking | JPA provider |
| `@Column` | Column metadata and mapping constraints | JPA provider |
| `@Embedded` | Maps a value object as an embeddable | JPA provider |
| `@Convert` | Uses a JPA converter for `OrderCode` | JPA provider |
| Repository interface | Provides persistence entry point | Spring Data JPA built on repository abstractions |

`@Column(nullable = false, unique = true)` is not a migration program. Its effect on the schema also depends on schema generation/validation configuration and the application's migration mechanism. The actual database must carry matching constraints if integrity needs to be enforced.

### 5.2. Value Object Stored Across Multiple Columns

```java
package com.example.order;

import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;
import java.math.BigDecimal;
import java.util.Objects;

@Embeddable
public class Money {

    @Column(name = "total_amount", precision = 19, scale = 2, nullable = false)
    private BigDecimal amount;

    @Column(name = "total_currency", length = 3, nullable = false)
    private String currency;

    protected Money() {
    }

    public Money(BigDecimal amount, String currency) {
        this.amount = Objects.requireNonNull(amount);
        this.currency = Objects.requireNonNull(currency);
    }
}
```

In this example, the ORM maps `Money` into columns of the table storing `PurchaseOrder`. Commons does not decide on its own that a `Money` property must be "flattened" into two columns.

If the same Java type is used with a document store, that module may choose a nested representation. JPA's `@Embeddable` rule does not automatically become another module's document rule.

### 5.3. Value Object Converted to a Single Column Value

```java
package com.example.order;

public record OrderCode(String value) {

    public OrderCode {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Order code must not be blank");
        }
    }
}
```

```java
package com.example.order;

import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;

@Converter(autoApply = false)
public class OrderCodeConverter
        implements AttributeConverter<OrderCode, String> {

    @Override
    public String convertToDatabaseColumn(OrderCode attribute) {
        return attribute == null ? null : attribute.value();
    }

    @Override
    public OrderCode convertToEntityAttribute(String dbData) {
        return dbData == null ? null : new OrderCode(dbData);
    }
}
```

Here, the JPA provider uses `AttributeConverter` because the field specifies `@Convert`. `OrderCode` is a converted value object, not a JPA entity, and does not need its own persistence identifier.

Creating a Spring `Converter<OrderCode, String>` or registering it with an arbitrary `ConversionService` does not automatically cause the ORM to invoke that converter when writing columns.

## 6. Distinguishing Three Type Conversion Flows

An application may simultaneously contain multiple conversion mechanisms:

| Flow | Example Conversion | Applicable Infrastructure |
| --- | --- | --- |
| Application binding or conversion | Input string to a Java type | `ConversionService` configured for that flow |
| Mapping of a Spring Data module | Value object to store representation | Converters and custom conversions of that module |
| Mapping of the JPA provider | `OrderCode` to `VARCHAR` | `AttributeConverter`, `@Convert`, `@Converter` |

Commons provides abstractions and annotations supporting conversion, including `@ReadingConverter` and `@WritingConverter`. They take effect when the converter is registered and used within a supporting mapping pipeline.

Simply placing a read/write direction annotation on a converter class does not make it participate in every repository.

When a converter is not invoked, identify the exact data path:

```text
HTTP input → binding → Java value
Java entity → ORM mapping → JDBC value
Store representation → module mapping → Java object
```

Registering a converter in the first path does not replace configuring the second or third path.

For applications with multiple stores, a value object may have different representations in each store. For instance, `Money` might be two columns in JPA and a subdocument in MongoDB. Choose representation and converters per pipeline.

## 7. `save`, New-Entity Detection, and Dirty Checking Belong to Different Layers

### 7.1. The Repository Must Decide How to Save per Module

The repository abstraction has a `save` method, but it does not enforce the same persistence algorithm across every store.

In Spring Data JPA, the repository implementation uses entity information to decide whether to call `EntityManager.persist(...)` or `EntityManager.merge(...)`. Default new-entity detection typically inspects a non-primitive version property first, and then the identifier when no suitable version property exists.

With `PurchaseOrder` above, `version` has type `Long`. A `null` version value can be used by Spring Data JPA's default new-entity detection strategy.

Do not generalize this into "every repository that sees a non-null ID updates." Entities with application-assigned IDs, entities implementing `Persistable`, or other modules may use different strategies.

`Persistable.isNew()` is an extension point for the new-entity decision in supporting integrations. It does not replace identifier mapping, ID generation strategies, or the ORM's managed/detached state rules.

### 7.2. Dirty Checking Is the ORM's Responsibility

```java
package com.example.order;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderPaymentService {

    private final PurchaseOrderRepository orders;

    public OrderPaymentService(PurchaseOrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public void confirmPayment(Long orderId) {
        PurchaseOrder order = orders.findById(orderId)
                .orElseThrow(() -> new IllegalArgumentException("Order not found"));

        order.markPaid();
    }
}
```

If the entity is loaded and remains managed within this JPA transaction, the ORM can detect changes and synchronize them on flush. There is no standalone Commons dirty-checking engine performing that work.

This example depends on invoking the service through a managed bean with an active JPA transaction. It does not prove that a detached object, or an aggregate from another module, will also be auto-saved just because a field changed.

### 7.3. When `save` Is Called Differs from When SQL Executes

`persist` or `merge` does not always mean every SQL statement has already been sent immediately. Execution timing also depends on flush, transactions, identifier generation strategies, and provider behavior.

With `merge`, the returned managed object may differ from the input instance. When continuing to use the save result, use the return value of `save` per the repository contract.

These details belong to JPA and ORM integration. Do not apply them as default assumptions for MongoDB, JDBC, or a custom repository.

## 8. Repository Property Paths and Storage Names

Illustrative repository for the entity above:

```java
package com.example.order;

import java.util.List;
import java.util.Optional;
import org.springframework.data.domain.Sort;
import org.springframework.data.jpa.repository.JpaRepository;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    Optional<PurchaseOrder> findByCode(OrderCode code);

    List<PurchaseOrder> findByStatus(OrderStatus status, Sort sort);
}
```

A call:

```java
orders.findByStatus(
        OrderStatus.NEW,
        Sort.by("total.amount").descending());
```

Names such as `status`, `code`, and `total.amount` are Java model property/path names in the corresponding query context.

Meanwhile:

- `order_status` is a column name.
- `order_code` is a column name.
- `total_amount` is a column name inside the example's embeddable mapping.

Therefore, renaming the column to `order_status` does not require the derived query method to be renamed to `findByOrderStatus`.

JPQL uses entities and attributes per the JPA model; native SQL uses database tables, columns, and syntax. Do not take a physical SQL name and pass it into every `Sort` API by default.

Commons and module property-path analysis assist the repository in interpreting the request. The ORM and query integration layer remain responsible for translating that request into the appropriate query model and SQL.

## 9. Relationships and Object Instantiation: Do Not Transfer Assumptions Directly Across Stores

### JPA Relationships

Annotations such as `@ManyToOne`, `@OneToMany`, `@JoinColumn`, and cascade configuration belong to the JPA model. The ORM uses them to manage associations, fetching, and relationship synchronization according to provider and JPA rules.

A metadata abstraction knowing a property is an association does not automatically provide:

- Lazy-loading proxies.
- JPA cascade persist or remove.
- Orphan removal.
- Persistence context and identity map.
- SQL joins or batch fetching strategies.

Similarly, a reference recognized by a document module does not automatically carry all the semantics of a JPA association.

### Instantiation and Property Access

Commons has infrastructure for materialization and property access for mapping implementations that use it. Some modules can select a constructor or factory method based on metadata and `@PersistenceCreator`.

A JPA provider has its own rules for entity instantiation, access strategies, and bytecode enhancement. For standard JPA entities, adhere to applicable JPA requirements, such as a no-arg constructor with appropriate visibility.

Do not add `@PersistenceCreator` and conclude the ORM will ignore JPA requirements. A materialization technique valid in another module is not necessarily a valid JPA entity design.

In the example, `PurchaseOrder` and `Money` have `protected` no-arg constructors. `OrderCode` is a record used via a converter, so its persistence role differs from the two types mapped directly by JPA.

## 10. Auditing as an Example of Coordination Between Commons and JPA

Commons provides annotations such as:

- `@CreatedDate`.
- `@LastModifiedDate`.
- `@CreatedBy`.
- `@LastModifiedBy`.

They express auditing intent. For data to be populated when a JPA entity changes, the application also needs auditing infrastructure and a JPA lifecycle integration point.

A common configuration enables `@EnableJpaAuditing` and registers `AuditingEntityListener` on the entity or an appropriate mapped superclass. If tracking the modifier/creator, provide a suitable `AuditorAware`; using timestamps alone does not require user information.

Example mapped superclass for timestamps:

```java
package com.example.order;

import jakarta.persistence.Column;
import jakarta.persistence.EntityListeners;
import jakarta.persistence.MappedSuperclass;
import java.time.Instant;
import org.springframework.data.annotation.CreatedDate;
import org.springframework.data.annotation.LastModifiedDate;
import org.springframework.data.jpa.domain.support.AuditingEntityListener;

@MappedSuperclass
@EntityListeners(AuditingEntityListener.class)
public abstract class AuditedEntity {

    @CreatedDate
    @Column(name = "created_at", updatable = false)
    private Instant createdAt;

    @LastModifiedDate
    @Column(name = "last_modified_at")
    private Instant lastModifiedAt;
}
```

If this design is chosen, entities can extend `AuditedEntity`; JPA auditing configuration must still be enabled and supporting dependencies must be present.

On the same field:

- `@CreatedDate` is used by Spring Data's auditing infrastructure to identify the role.
- `@Column` is used by the ORM to specify column mapping.
- The JPA listener connects the entity lifecycle with populating auditing metadata.

The two groups of annotations complement each other because a specific integration mechanism exists. They do not prove every Commons annotation takes effect with the ORM.

Bulk updates via queries or native SQL can bypass the standard entity lifecycle. Do not assume every data change through the database triggers the same auditing listener.

## 11. Diagnosing by Responsible Layer

| Symptom | Component to Check First | Specific Questions |
| --- | --- | --- |
| JPA reports entity lacks an identifier | Entity's JPA mapping | Is `jakarta.persistence.Id` imported? Is composite ID configuration correct? |
| Repository misclassifies new entities | Module's entity metadata and new-state strategy | Is there a version property, pre-assigned ID, or `Persistable`? |
| Column, table, or association differs from expectation | ORM metadata and actual schema | Do physical names, access strategies, converters, and migrations align? |
| Converter is not invoked | Pipeline actually reading/writing values | Is the right JPA converter or store-module converter registered? |
| Object changes yet no SQL update runs | JPA persistence context and transaction | Is the entity still managed? Are transactions, flush, or read-only settings involved? |
| `@CreatedDate` stays null | Auditing integration | Is auditing enabled and the proper listener registered? |
| Sort or derived query does not recognize property | Repository query mapping | Are Java property names or physical column names being used? |
| Same domain type picked up by multiple modules | Multi-store application repository configuration | Are annotations overlapping or scan packages not clearly separated? |

A short analysis workflow:

1. Identify which module the repository belongs to.
2. Identify how the class is recognized by that module and the underlying technology.
3. Check the full package of relevant annotations.
4. Identify which pipeline instantiates objects, converts values, or performs updates.
5. Inspect metadata/schema/transactions corresponding to that pipeline.

There is no need to hunt for a bug in Commons if the real issue is a column not yet created by migration. Conversely, a property-path parsing error at the repository layer is not always wrong SQL generated by the ORM.

## 12. Designing with Multiple Stores

A system might use JPA for transactions and a document store for a read model. The presence of Commons helps share some abstractions, yet does not automatically resolve representation differences.

There are two options to weigh:

| Design Approach | Benefits | Costs to Control |
| --- | --- | --- |
| Separate persistence models per store | Clear boundaries for mapping, ID, and lifecycle | Requires mapping between the domain model and persistence models |
| Share one type across multiple mappings | Fewer classes in some simple cases | Prone to overlapping annotations, differing IDs, constructors, converters, and relationship semantics |

There is no rule that every domain class must be split. However, when two stores have significantly different data models and lifecycles, separating persistence models usually expresses responsibilities more clearly.

If sharing a single class, clarify:

- Which module each repository belongs to and its scan scope.
- Whether identifiers in each store carry the same meaning.
- Which annotation is read by which component.
- Representation of value objects in each store.
- Version, auditing, and transaction rules for each write path.
- How data consistency between stores is maintained.

Sharing `Repository`, `Pageable`, or `Sort` does not create distributed transactions. Sharing metadata also does not synchronize data between two storage systems.

## 13. Practice Exercise on Identifying Boundaries

Using the `PurchaseOrder` example, explain the expected outcome of the following scenarios before implementing changes:

1. Rename column `order_status` to `payment_status`, keeping field name `status`. Must method `findByStatus` change? Which mechanism must update the schema?
2. Change the `@Id` import from JPA to Commons. Which component may no longer recognize a valid identifier?
3. Register a Spring `Converter<OrderCode, String>` but remove `@Convert`. Why can you not conclude JPA will keep storing `OrderCode` as before?
4. Load an entity inside a transaction, mutate state, then end the transaction. Which component can detect the change? What differs if the object is detached?
5. Add `@CreatedDate` without enabling JPA auditing. Will this annotation populate the timestamp automatically?
6. Move the same model to a document store. Which assumptions about `@Embedded`, relationships, and dirty checking must be redesigned?
7. Use `MappingContext` to read the type of `total`. Why does that information not prove `total_amount` is an existing column in the database?

The criterion for explanation is pinpointing the exact component owning each behavior: Commons describes shared abstractions; the Spring Data module connects repositories to the store; the ORM manages persistence rules belonging to its contract; the database enforces the schema and physical constraints.

When this boundary is clear, you can extend repositories, read metadata, and use converters and auditing while staying faithful to the capabilities of each storage technology.
