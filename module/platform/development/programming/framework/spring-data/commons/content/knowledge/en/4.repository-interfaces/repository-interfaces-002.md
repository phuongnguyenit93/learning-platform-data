# Choosing the Right Domain Type and ID Type

Declaring `CrudRepository<Customer, Long>` establishes two parts of a contract: the repository manages the `Customer` object and accepts identifiers of type `Long`. This is the information the compiler uses to check calls and the Spring Data infrastructure uses to determine repository metadata.

In the `SPRING_DATA_COMMONS` module, this type pair also forms the foundation for CRUD, derived queries, pagination, projections, Query by Example, and repository extensions. Choosing it incorrectly from the start can cause code to operate on the wrong object, accept the wrong identifier type, or fail when reaching the storage module.

This lesson focuses on choosing `T` and `ID` based on the Java model and actual mapping. JPA examples use `jakarta.persistence`; MongoDB examples are separated because mapping conventions differ across modules.

## 1. Understanding the Two Type Parameters of a Repository

Spring Data's base contract has the form:

```java
Repository<T, ID>
```

Where:

- `T` is the domain type managed by the repository.
- `ID` is the Java type representing the identifier of that domain type.

`CrudRepository<T, ID>` adds CRUD operations. Part of the contract looks like:

```java
<S extends T> S save(S entity);

java.util.Optional<T> findById(ID id);

boolean existsById(ID id);

void deleteById(ID id);

Iterable<T> findAll();
```

When substituted with `CrudRepository<Customer, Long>`, `findById` takes a `Long` and returns `Optional<Customer>`. A projection or another search value does not replace this type pair.

Commons uses `Repository` to record the domain type and identifier type. The storage module uses that information along with mapping metadata to provide the appropriate behavior. [Spring Data Commons — Core concepts](https://docs.spring.io/spring-data/commons/reference/repositories/core-concepts.html)

### Example of Reading the Contract Correctly

```java
import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, Long> {
}
```

| Component | Declared information |
| --- | --- |
| `Customer` | Managed object |
| `Long` | Parameter type for identifier-based operations |
| `CrudRepository` | Set of CRUD operations to expose |

Generics do not replace storage configuration. The declaration above does not mark `Customer` as a JPA entity, create a MongoDB collection, or decide how IDs are generated.

## 2. Choosing the Domain Type: Which Object Is Actually Managed?

Start with the question: "Which domain object is this repository responsible for reading and saving?"

Suppose an application has:

- `Customer`: the model persisted according to the module's mapping.
- `CreateCustomerRequest`: input data from an API.
- `CustomerResponse`: representation returned to a client.
- `CustomerSummary`: projection for a list screen.
- `CustomerService`: business orchestration component.

For a repository managing customers, `T` is typically `Customer`. The remaining types serve different roles in the application.

```java
// Contract managing Customer.
public interface CustomerRepository
        extends CrudRepository<Customer, Long> {
}
```

Do not choose `CustomerResponse` as `T` just because an endpoint returns that type. If the response is not a persistent domain type managed by the module, that repository lacks the proper mapping to perform CRUD.

### 2.1. Query Return Types Can Differ from the Domain Type

A repository can still return a projection:

```java
public interface CustomerSummary {

    String getEmail();
}
```

```java
import java.util.List;
import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, Long> {

    List<CustomerSummary> findByEmailStartingWith(String prefix);
}
```

This example assumes `Customer` has an `email` property and the storage module supports this form of projection and derived query. `CustomerSummary` describes the result of a single method; the repository's domain type remains `Customer`.

The same applies when a query returns a DTO, `Page<CustomerSummary>`, or an aggregate value. Do not change `T` for each result type.

### 2.2. Aggregates and Repository Boundaries

In aggregate-oriented design, a repository is usually tied to an aggregate root. Choose a domain type because it represents the unit of data and behavior the application wants to manage, rather than merely because a table with a matching name exists.

Some modules enforce aggregate semantics more strictly than others. Do not infer that every related entity in JPA must have its own repository, nor that every module manages relationships the same way JPA does.

### 2.3. Inheritance Does Not Eliminate Mapping Requirements

The signature `<S extends T> S save(S entity)` permits subtypes in the Java contract. To persist a specific subtype, the module and mapping must still support that subtype.

For example, a class extending `Customer` does not automatically make that class a valid JPA entity. A DTO with a few fields resembling `Customer` also does not become a subtype or the corresponding domain type.

## 3. Choosing ID Based on the Mapped Identifier Property

Consider a simple JPA domain model. Each public type in the examples belongs in its own file.

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long customerId;

    @Column(nullable = false, unique = true)
    private String email;

    protected Customer() {
    }

    public Customer(String email) {
        this.email = email;
    }

    public Long getCustomerId() {
        return customerId;
    }

    public String getEmail() {
        return email;
    }
}
```

The identifier is the `customerId` property of type `Long`. The corresponding repository is:

```java
public interface CustomerRepository
        extends org.springframework.data.repository.CrudRepository
                <Customer, Long> {
}
```

Appropriate calls:

```java
customers.findById(42L);

// With the CustomerRepository contract above:
// customers.findById("42"); // Wrong type: String is not Long.
// customers.findById(42);   // Wrong type: int does not auto-convert to Long in this call.
```

`42L` is a `long` literal that can be boxed into `Long`. That differs from passing an `int` literal or a string literal.

### 3.1. Do Not Choose ID Based on Table Name or Column Type

The SQL type of the primary key is storage-layer information. `ID` in the repository is the Java type of the identifier according to the mapping.

Examples:

| Identifier in the Java model | Repository type to match |
| --- | --- |
| `Long customerId` | `Long` |
| `UUID id` | `UUID` |
| `String code` marked as ID | `String` |
| `OrderLineId id` as an embedded ID | `OrderLineId` |

A UUID column stored as characters or binary does not turn the repository ID into `String` or `byte[]`. Converters and mappings govern the physical representation; the Java contract must still stay consistent.

### 3.2. Wrappers and Primitives

Java does not allow primitives as generic type arguments:

```java
// Invalid in Java:
// CrudRepository<Customer, long>
```

If a model has a primitive `long` identifier, the corresponding generic parameter uses `Long`. For IDs generated upon saving, wrapper types also help clearly represent an unassigned state as `null`.

However, whether an entity is new or already exists is not inferred solely from choosing a wrapper. The new-entity detection mechanism also depends on the module and configuration, discussed in Section 8.

### 3.3. A Unique Property Does Not Automatically Become an ID

In `Customer`, `email` has a unique constraint, yet the JPA identifier remains `customerId`. Looking up by email should be expressed with an appropriate method:

```java
java.util.Optional<Customer> findByEmail(String email);
```

Do not change the repository to `CrudRepository<Customer, String>` just because a screen searches customers by email. A technical identifier and a business lookup key can coexist.

If the model deliberately chooses a business key as the ID, the mapping must reflect that choice and the design must consider value stability. A unique constraint alone does not make that change.

## 4. `findById` Looks Up the Identifier, Regardless of Whether the Field Is Named `id`

In the `Customer` example, the inherited `findById(Long)` method looks up by `customerId` because that is the identifier property.

You do not need to rename the field to `id` just to make CRUD methods work.

Reserved methods such as `findById` on the base contract target the identifier property. If the domain also has an ordinary property named `id`, avoid confusing it with the actual identifier. When you need a derived query for that property, you can use a more descriptive name such as `findCustomerById` depending on the specific model. [Spring Data Commons — Reserved Method Names](https://docs.spring.io/spring-data/commons/reference/repositories/query-methods-details.html#repositories.query-methods.query-creation.reserved-methods)

Example of reading the contract via metadata:

```text
Customer.customerId: Long, mapped as identifier
Customer.email: String, lookup key with unique constraint

findById(Long)       -> identifier customerId
findByEmail(String)  -> email property
```

A method name is not a reason to change `ID` to the type of another field.

## 5. Distinguishing Domain IDs from Application Boundary IDs

An HTTP path such as `/customers/42` contains a textual representation. That does not mean the repository must accept `String`.

The sensible processing flow is:

```mermaid
flowchart LR
    A["Value from HTTP, message, or file"] --> B["Validate and convert at the boundary"]
    B --> C["Domain-typed ID"]
    C --> D["Repository with matching contract"]
    D --> E["Mapping to storage representation"]
```

Example in a method that already has a `rawId` variable and repository:

```java
Long customerId = Long.valueOf(rawId);
java.util.Optional<Customer> customer =
        customers.findById(customerId);
```

Invalid strings should be handled according to the boundary layer's contract. An input format error differs from a valid ID for which no data is found.

Do not widen the repository type just to avoid conversion at the boundary.

### 5.1. The UUID Case

Suppose a `Note` entity has a Java identifier of type `java.util.UUID`:

```java
// ID mapping inside the Note entity.
@jakarta.persistence.Id
private java.util.UUID id;
```

The repository chooses:

```java
import java.util.UUID;
import org.springframework.data.repository.CrudRepository;

public interface NoteRepository extends CrudRepository<Note, UUID> {
}
```

At the application boundary:

```java
java.util.UUID noteId = java.util.UUID.fromString(rawNoteId);
java.util.Optional<Note> note = notes.findById(noteId);
```

The mapping snippet above only illustrates the ID type. Whether the UUID is assigned by the application or generated by the provider is a separate decision; configure it appropriately for the platform in use.

The fact that a UUID can be formatted as a string does not make `CrudRepository<Note, String>` an equivalent contract.

### 5.2. Distinguishing IDs of Different Entity Types

If both `Customer` and `Order` use `Long`, Java still allows passing a `Long` value obtained from an order into `CustomerRepository.findById`. Generics distinguish Java types, not the business origin of every value.

An application can use a value object in the service API:

```java
import java.util.Objects;

public record CustomerId(Long value) {

    public CustomerId {
        Objects.requireNonNull(value, "value");
    }
}
```

A service accepts `CustomerId` and passes `id.value()` to the repository with a `Long` ID. This adds distinction at the business layer while keeping the repository contract aligned with the existing mapping.

To have the repository accept `CustomerId` directly, you must have an identifier mapping that supports that type. Changing the generic alone does not automatically create a converter or embedded mapping; in particular, do not assume every JPA provider accepts an arbitrary value object as `@Id`.

## 6. Composite IDs: Choosing a Type Representing the Entire Key

Suppose each order line is identified by two values:

- `orderId`: the order identifier.
- `lineNumber`: the line sequence number within the order.

A single `Long` does not sufficiently represent this identifier. With JPA, you can use `@EmbeddedId` or `@IdClass` depending on the chosen mapping.

### 6.1. Example Using `@EmbeddedId`

Key class:

```java
import java.io.Serializable;
import java.util.Objects;

import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;

@Embeddable
public class OrderLineId implements Serializable {

    private static final long serialVersionUID = 1L;

    @Column(name = "order_id")
    private Long orderId;

    @Column(name = "line_no")
    private Integer lineNumber;

    public OrderLineId() {
    }

    public OrderLineId(Long orderId, Integer lineNumber) {
        this.orderId = Objects.requireNonNull(orderId, "orderId");
        this.lineNumber =
                Objects.requireNonNull(lineNumber, "lineNumber");
    }

    public Long getOrderId() {
        return orderId;
    }

    public Integer getLineNumber() {
        return lineNumber;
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
```

Entity containing the entire key:

```java
import jakarta.persistence.EmbeddedId;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;

@Entity
@Table(name = "order_lines")
public class OrderLine {

    @EmbeddedId
    private OrderLineId id;

    private String sku;

    protected OrderLine() {
    }

    public OrderLine(OrderLineId id, String sku) {
        this.id = id;
        this.sku = sku;
    }

    public OrderLineId getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }
}
```

Repository:

```java
import org.springframework.data.repository.CrudRepository;

public interface OrderLineRepository
        extends CrudRepository<OrderLine, OrderLineId> {
}
```

Looking up by the full key:

```java
OrderLineId key = new OrderLineId(1001L, 2);
java.util.Optional<OrderLine> line = orderLines.findById(key);
```

Do not use `CrudRepository<OrderLine, Long>` just because the first component of the key is `Long`. Nor should you use a concatenated string like `"1001:2"` as `ID` if the mapping declares `OrderLineId`.

Two instances of `new OrderLineId(1001L, 2)` must share the same value semantics. `equals` and `hashCode` must account for all key components.

The key class example uses declarations compatible with Jakarta Persistence 3.1 requirements: a public class, a public no-arg constructor, `Serializable`, and value-based equality/hash code on the key components. Do not mutate the key of an entity that has already been assigned identity in a persistence context. [Jakarta Persistence 3.1 — Primary Keys and Entity Identity](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1.html)

### 6.2. If Using `@IdClass`

With `@IdClass(OrderLineKey.class)` and the corresponding key properties on the entity, the ID generic is `OrderLineKey`. It still represents the entire key, even though the entity does not have a single field of type `OrderLineKey`.

For ordinary scalar key components, their names and types in the ID class must match the mapping on the entity. Relationships and derived identities have their own rules; do not apply a simple field-copying rule to every model.

Choosing `@EmbeddedId` or `@IdClass` belongs to JPA mapping. The repository contract must follow the chosen mapping.

## 7. Inherited IDs and Base Repositories

### 7.1. An ID Can Be Declared on a Superclass

An entity can inherit its identifier property from a `@MappedSuperclass` or a properly mapped entity hierarchy.

When reading a domain type, do not conclude "there is no `@Id` in the subclass file, so this class has no ID." Check the actual metadata, including superclasses and field/property access modes.

If `Invoice` inherits a `Long` identifier, the repository still needs the matching contract:

```java
public interface InvoiceRepository
        extends org.springframework.data.repository.CrudRepository
                <Invoice, Long> {
}
```

The repository does not automatically change the domain type to the superclass just because the superclass holds the ID property.

### 7.2. Do Not Fix `Long` for Every Repository

A reusable base interface should keep both type parameters when domains may use multiple kinds of IDs:

```java
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.NoRepositoryBean;

@NoRepositoryBean
public interface BaseRepository<T, ID>
        extends CrudRepository<T, ID> {
}
```

Concrete repositories fix the types:

```java
public interface CustomerRepository
        extends BaseRepository<Customer, Long> {
}
```

```java
public interface NoteRepository
        extends BaseRepository<Note, java.util.UUID> {
}
```

These are alternative declarations for the corresponding repositories in earlier sections; do not create two interfaces with the same name in the same package.

`@NoRepositoryBean` marks an intermediate interface for which the infrastructure should not directly create a bean. Concrete repositories must resolve the domain type and ID type through the inheritance hierarchy. [Spring Data Commons — Defining Repository Interfaces](https://docs.spring.io/spring-data/commons/reference/repositories/definition.html)

If a system deliberately mandates that every entity uses `Long`, a fixed-ID base repository can express that convention. When a domain appears that uses `UUID` or a composite key, change the design rather than forcing the value into `Long`.

## 8. ID Type and New-Entity Detection Strategy Are Two Separate Concerns

After choosing `ID`, you still need to know when that value is created and how the module decides save behavior.

| Question | Example answers |
| --- | --- |
| What type is the ID? | `Long`, `UUID`, `String`, or a key class |
| Who assigns the value? | Database, provider, or application |
| When is it assigned? | Before the save call or during saving |
| How is the entity considered new? | According to module metadata and strategy |
| How is saving performed? | According to the data store's implementation |

With JPA, the default new-entity check examines an appropriate version property first, and then the ID when no such version exists. If an entity implements `Persistable`, Spring Data JPA can delegate the decision to `isNew()`. [Spring Data JPA — Persisting Entities](https://docs.spring.io/spring-data/jpa/reference/jpa/entity-persistence.html)

For example, an entity with an application-assigned UUID before saving will have a non-`null` ID from the start. That does not prove the entity already exists in the database. Design an appropriate new-entity detection strategy rather than changing the ID generic to another type.

Similarly, a composite key is usually fully assigned before calling `save`. Do not use "having a complete key" as sole evidence that a record already exists.

When working with `Persistable<ID>`, the ID type returned from `getId()` must remain consistent with the domain and repository. This interface does not change your primary key type or auto-generate values for you.

Do not apply JPA's `persist`, `merge`, or persistence context semantics verbatim to every module just because they all use `CrudRepository`.

## 9. Differences Between JPA and MongoDB When Identifying IDs

### 9.1. Pay Attention to Annotation Imports

Two annotations share the same short name but belong to different mapping systems:

| Example context | Identifier annotation |
| --- | --- |
| JPA entity | `jakarta.persistence.Id` |
| Spring Data MongoDB document | `org.springframework.data.annotation.Id` or the corresponding MongoDB configuration |

Do not choose an annotation merely because the IDE places it at the top of the autocomplete list. The module in use must recognize the metadata properly.

### 9.2. The Java Type Can Differ from the BSON Representation

Suppose a MongoDB domain model has:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;

@Document("tickets")
public class Ticket {

    @Id
    private String id;

    private String title;

    public Ticket() {
    }

    public Ticket(String id, String title) {
        this.id = id;
        this.title = title;
    }

    public String getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }
}
```

The repository matching that Java model:

```java
import org.springframework.data.repository.CrudRepository;

public interface TicketRepository
        extends CrudRepository<Ticket, String> {
}
```

Under suitable default mapping rules, a `String` used as an ID can be converted to a BSON `ObjectId` when the value is convertible; options such as `@MongoId` further control conversion. Therefore, read both the Java type and the mapping configuration, rather than looking at MongoDB data and arbitrarily changing the generic to `ObjectId`. [Spring Data MongoDB — Object Mapping](https://docs.spring.io/spring-data/mongodb/reference/mongodb/mapping/mapping.html#mapping-usage.id-handling)

If the domain's ID property actually has type `org.bson.types.ObjectId`, the repository chooses `ObjectId` accordingly. A Java `String` ID and a Java `ObjectId` ID are two different contracts, even though a converter may relate them.

When data is written by multiple applications, also examine the actual stored representation. Values sharing the same display string do not guarantee they share the same BSON type or query semantics.

## 10. Ways Type Safety Is Lost

### 10.1. Using Raw Types

```java
// Example to avoid:
org.springframework.data.repository.CrudRepository raw = customers;
raw.findById("not-a-long");
```

Raw types lose the `Customer` and `Long` information at the call site. The compiler may only emit a warning, pushing the problem to runtime.

Keep concrete types:

```java
CustomerRepository typed = customers;
typed.findById(42L);
```

Do not use raw types to "support any ID type" in a generic service.

### 10.2. Using `Object` or `Serializable` as a Universal ID

`Object` accepts many values but does not express the real ID contract. `Serializable` likewise only describes one capability of an object, not that it is a valid identifier for `Customer`.

A truly generic service should propagate the `ID` type parameter in its design, or use an adapter with explicit conversion and validation. Do not discard type information just to make method signatures shorter.

### 10.3. Incorrect Declarations That Still Compile

The following example can pass Java compilation:

```java
// Customer still has a Long ID mapping.
public interface WrongCustomerRepository
        extends org.springframework.data.repository.CrudRepository
                <Customer, String> {
}
```

Java does not inspect JPA annotations to prove that a `String` generic conflicts with a `Long` field. The repository infrastructure and storage module process metadata in separate steps.

Errors may appear during repository creation, parameter conversion, or operation execution, depending on the module and configuration. Do not treat a single successful startup as proof that every generic pair is correct.

### 10.4. Casting Instead of Fixing the Contract

Casting a `String` to `Object` and passing it through a raw repository does not turn it into a true `Long`. If the input has a different representation, convert it deliberately before calling the repository.

Similarly, casting a repository's generics does not change the domain type the factory used to create the bean. Fix the declaration and mapping to match the intended design.

## 11. Process for Confirming a `<T, ID>` Pair

Before adding many query methods, answer these in order:

1. **What is the domain type?** Identify the object genuinely managed by the module, along with aggregate boundaries if applicable.
2. **Which module receives the mapping?** JPA, MongoDB, or another module; verify the proper annotations and configuration.
3. **Where does the identifier live?** Field, getter, superclass, embedded ID, or ID class.
4. **What is the exact Java type?** Distinguish `Long` from `Integer`, `UUID` from `String`, and a key class from a single key component.
5. **What types does the generic inheritance hierarchy resolve to?** Check base repositories as well.
6. **How is external input converted?** Identify the parsing point or adapter before calling the repository.
7. **How is the ID generated and how is a new entity detected?** Check the module's strategy.
8. **Can you save and then read back using the exact ID?** Verify in a hands-on project with the proper infrastructure in place.

Quick reference table:

| Mapped model | Repository type pair |
| --- | --- |
| `Customer` with `@Id Long customerId` | `<Customer, Long>` |
| `Note` with `@Id UUID id` | `<Note, UUID>` |
| `Ticket` with Java `String` ID | `<Ticket, String>` |
| `Ticket` with Java `ObjectId` ID | `<Ticket, ObjectId>` |
| `OrderLine` with `@EmbeddedId OrderLineId id` | `<OrderLine, OrderLineId>` |
| `OrderLine` using `@IdClass(OrderLineKey.class)` | `<OrderLine, OrderLineKey>` |

In practice exercises, verify a save followed by a read using the actual ID returned or assigned after saving. Do not hardcode that an auto-generated ID must equal `1`, and do not check the domain type using proxy class names.

For composite keys, also verify equality and hash code between two keys with the same values. For UUID or numeric inputs, separate input parsing errors from not-found results.

## 12. Practice Scenarios

### Scenario A: The URL Is a String, the Entity Uses `Long`

`Customer` has a `Long` identifier, and an endpoint receives `/customers/123`. A developer proposes changing the repository to `String` to pass the URL segment directly.

**Appropriate choice:** keep `<Customer, Long>` and convert the input to `Long` at the application boundary. The HTTP representation does not dictate the repository generic.

### Scenario B: Unique Email

`Customer` has primary key `Long customerId` and a unique email. The login screen looks up by email.

**Appropriate choice:** keep the `Long` ID and add a query method by email. Do not change the identifier merely because one use case uses a different lookup key.

### Scenario C: Projection with Fewer Fields

A query returns `CustomerSummary` containing only `email`. The development team wants to change the repository to `CrudRepository<CustomerSummary, Long>`.

**Appropriate choice:** the domain type remains `Customer`; the projection belongs on the query method signature. Only choose `CustomerSummary` as the domain type if it is itself actually mapped and managed under a different design.

### Scenario D: Key with Two Components

`OrderLine` uses `OrderLineId(orderId, lineNumber)`, but the repository currently takes `Long`.

**Appropriate choice:** use `OrderLineId` as the ID and pass the complete key for identifier-based operations. Finding all lines of an order is a different query from looking up one line by its full key.

### Scenario E: UUID Already Has a Value Before Saving

A new entity is assigned a UUID in the application. The team infers it must be treated as an existing entity because the ID is non-`null`.

**Appropriate choice:** separate the ID type from the new-entity detection strategy. Check version properties, `Persistable`, or module-supported mechanisms rather than changing the generic type.

An accurate `<Domain, ID>` pair connects the Java contract with storage metadata. When this pair is consistent, CRUD operations and subsequent Commons abstractions have a clear foundation to work according to each data store's capabilities.
