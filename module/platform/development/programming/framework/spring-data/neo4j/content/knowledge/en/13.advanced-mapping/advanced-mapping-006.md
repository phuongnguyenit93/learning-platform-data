# Evaluating Interface Support Scope Across SDN Versions

In Spring Data Neo4j (SDN), the term **interface** can refer to several distinct roles: repository interfaces, projection interfaces, or interfaces used as types in a domain hierarchy. Each of these three roles has its own support scope and limitations. Declaring a repository as an interface does not mean SDN allows using that interface itself as a node entity type.

When evaluating interface support, you must check the exact SDN version in use and identify the intended purpose. SDN 5.x was built on Neo4j-OGM with the `@NodeEntity` model; starting with SDN 6.x, mapping is built directly on the Neo4j Java Driver with the `@Node` annotation. SDN 6.0.x documentation introduced support for interfaces in certain domain-class hierarchies, yet an interface is not a valid repository entity type because it cannot declare an identifier field. Interface projections remain a separate capability and are supported across all of these version lines.

## 1. Three Different Meanings of Interface

| Role | Example | Meaning |
| --- | --- | --- |
| Repository interface | `PersonRepository extends Neo4jRepository<Person, String>` | Declares the data access API; Spring generates the implementation at runtime |
| Projection interface | `PersonSummary` with `getName()` and `getEmail()` | Describes a read-only view comprising a subset of entity properties |
| Domain interface | `PaymentMethod` implemented by `CardPayment` and `BankTransfer` | Allows a relationship property or reference to use a shared contract type for multiple concrete entities |

These are independent mechanisms. Repository interfaces belong to the Spring Data Repository abstraction. Projection interfaces are return types of query methods. Domain interfaces are part of the object model mapped by SDN into the graph. Do not use documentation about one role to infer that the remaining roles are supported in the same way.

## 2. Scope Across Version Lines

The table below summarizes what the official documentation for each version line confirms. This is a reference-documentation assessment and does not replace verifying the actual patch version and resolved dependencies in your project.

| SDN Line | Mapping Technology and Annotations | Interfaces in Domain Hierarchy | Interface Projections |
| --- | --- | --- | --- |
| 5.3.x | Neo4j-OGM; uses `@NodeEntity`, `@RelationshipEntity`, and OGM APIs | OGM had `@NodeEntity` inheritance rules across supertypes/interfaces. This is a legacy model, not identical to SDN 6+ domain-interface mapping | Supports projection interfaces. 5.3.x docs note closed projections do not optimize field limiting; performance-sensitive queries may need custom queries or `@QueryResult` |
| 6.0.x | Native mapping built on Neo4j Java Driver; uses `@Node`, `@Relationship`, and `@RelationshipProperties` | Supported in certain scenarios. Interfaces can be reference types in a hierarchy, but are not valid domain types for repositories | Supports proxy projections, closed/open projections, nested and dynamic projections; SDN uses projections to limit transferred data |
| 6.1.x–7.x | Continues native mapping model | Documentation continues describing interface hierarchies and the limitation that interfaces lack IDs | Interface projections and DTO projections continue to be supported |
| 8.x | Current native mapping model | 8.1/8.2 docs continue confirming limited support in domain hierarchies; interfaces are not repository entity types | Continues supporting proxy projections, multi-level projections, and dynamic projections |

The verifiable milestone from the documentation is that interfaces in domain-class hierarchies were explicitly documented in SDN 6.0.x, and current SDN 8.2.0 documentation maintains this scoped support. Do not interpret this as “every interface is an entity” or “you can create a repository for an interface”.

## 3. Repository Interfaces: The Interface Is the API, the Entity Remains a Class with an Identifier

A Spring Data repository is declared as an interface. The first generic type parameter is the domain type managed by the repository; the second generic type parameter is the ID type of that domain type.

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository extends Neo4jRepository<Person, String> {
}
```

`PersonRepository` is an interface for which Spring generates a proxy implementation. `Person` is the domain entity mapped to a node and carrying an identifier. For example:

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    private String personId;

    private String name;

    private boolean active;
}
```

A domain interface such as `PersonView` or `PaymentMethod` cannot replace `Person` in a `Neo4jRepository<PaymentMethod, ...>` declaration. SDN explicitly states that an interface cannot define an identifier field; therefore, an interface is not a valid entity type for a repository. Use a concrete class annotated with `@Node` and `@Id`, or a properly mapped abstract base class.

Interfaces used to extend a repository are also a distinct case. For instance, a custom repository fragment can declare its API via an interface and be implemented by a Spring bean:

```java
import java.util.List;

import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonSearch {
    List<Person> findPeopleBySkill(String skill);
}

public interface PersonRepository
        extends Neo4jRepository<Person, String>, PersonSearch {
}
```

In this case, `PersonSearch` is part of the repository API, not a domain entity. The custom fragment implementation provides the execution logic. If you create a base interface purely for reuse and do not want Spring to instantiate a repository bean for it directly, use `@NoRepositoryBean` following Spring Data rules.

## 4. Interface Projections: Retrieving a Subset of Entity Data

Interface projections are appropriate when an API needs only a subset of an aggregate's attributes. SDN creates a runtime proxy for the interface and delegates getter calls to properties of the corresponding domain object.

```java
import java.util.Optional;

public interface PersonSummary {

    String getName();

    Optional<String> getEmail();
}
```

A repository can return this projection:

```java
import java.util.List;

import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    List<PersonSummary> findByActiveTrue();
}
```

Getter names must match properties of the domain type: `getName()` maps to `name`, `getEmail()` maps to `email`. A projection does not need to declare every field of the entity. Nor does it need to extend the entity or implement an interface of the domain type.

A projection interface is a proxy that reads data from the target object. It is not an independent entity with its own ID and persistence lifecycle. If you need to modify data, update the real entity or use `Neo4jTemplate`'s deliberate projection-saving mechanism; do not treat setters on a projection interface as an automatic entity update mechanism.

### Closed and Open Projections

A closed projection declares only accessors corresponding to known properties of the domain type:

```java
public interface PersonName {
    String getName();
}
```

Because SDN knows the required set of properties in advance, closed projections can help restrict which properties and relationships are fetched from the database. This is a performance difference to keep in mind when comparing SDN 5.3 documentation with 6.x onward: 5.3 docs explicitly noted that closed-projection field optimization had not yet been implemented at that time.

An open projection can compute new values using `@Value` and SpEL:

```java
import org.springframework.beans.factory.annotation.Value;

public interface PersonLabel {

    String getName();

    @Value("#{target.name + ' (' + target.email + ')'}")
    String getDisplayLabel();
}
```

Because SpEL can access arbitrary properties on `target`, SDN cannot accurately deduce in advance which fields must be read to compute the result. Consequently, open projections do not provide the same query optimization benefits as closed projections. For complex calculation logic, move the processing into a dedicated service or bean instead of placing long expressions inside annotations.

### Nested and Dynamic Projections

Projections can be nested to restrict data across multiple levels:

```java
public interface PersonProfile {

    String getName();

    AddressSummary getAddress();

    interface AddressSummary {
        String getCity();
        String getCountry();
    }
}
```

Dynamic projections let you select the result type at call time:

```java
import java.util.Collection;

import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    <T> Collection<T> findByNameContaining(String fragment, Class<T> projectionType);
}
```

```java
Collection<Person> fullEntities =
    repository.findByNameContaining("An", Person.class);

Collection<PersonSummary> summaries =
    repository.findByNameContaining("An", PersonSummary.class);
```

The same query method can return full entities or a chosen projection. Check the dynamic projection rules and `Class<T>` parameter handling in your Spring Data version if the method itself also needs to pass a `Class` value as a regular query parameter.

## 5. Interfaces in Domain-Class Hierarchies

Since SDN 6.0.x, interfaces can participate in domain-class hierarchies in certain scenarios. The goal is to let a property or relationship reference a common contract, while the actual object is instantiated as one of the concrete classes.

Crucially, an interface does not become an independent entity on its own. Concrete implementing classes must still be the types mapped by SDN and carrying identifiers.

### Single Implementation

When there is only a single implementation, you can use the interface as the reference type and place `@Node` on the implementing class with the appropriate primary label:

```java
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

public interface PaymentMethod {
    String getDisplayName();
}

@Node("PaymentMethod")
public class CardPayment implements PaymentMethod {

    @Id
    @GeneratedValue
    private Long id;

    private String displayName;

    @Override
    public String getDisplayName() {
        return displayName;
    }
}
```

Another entity can reference the interface:

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node("PurchaseOrder")
public class PurchaseOrder {

    @Id
    private String orderNumber;

    @Relationship(type = "PAID_WITH")
    private PaymentMethod paymentMethod;
}
```

When SDN reads the `PAID_WITH` relationship, it can instantiate the concrete implementation matching the label and mapping metadata. In the single-implementation pattern, SDN documentation illustrates aligning the implementation's primary label with the interface name; if you need to decouple the Java name from graph labels, you can declare explicit labels according to the `@Node` mechanism supported by that version's documentation.

### Multiple Implementations and Polymorphism

If the same interface has multiple implementing classes, SDN needs enough labels to identify both the interface group and the concrete type. SDN documentation requires at least two labels: one label identifying the interface and one label identifying the implementation.

```java
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("PaymentMethod")
public interface PaymentMethod {
    String getDisplayName();
}

@Node("CardPayment")
public class CardPayment implements PaymentMethod {

    @Id
    @GeneratedValue
    private Long id;

    private String displayName;

    @Override
    public String getDisplayName() {
        return displayName;
    }
}

@Node("BankTransfer")
public class BankTransfer implements PaymentMethod {

    @Id
    @GeneratedValue
    private Long id;

    private String displayName;

    @Override
    public String getDisplayName() {
        return displayName;
    }
}
```

Concrete nodes must carry both the interface label and the implementation label, for example:

```cypher
(:PaymentMethod:CardPayment {displayName: "Visa ending 1234"})
(:PaymentMethod:BankTransfer {displayName: "Bank account"})
```

The parent entity can declare a field of type `PaymentMethod` without knowing the concrete implementation. On read, SDN uses the labels to determine whether it is `CardPayment` or `BankTransfer`.

Do not place only a single shared `PaymentMethod` label on all implementations expecting SDN to guess the concrete class from properties. Distinct labels are required for each implementation per the documented polymorphic model. If two implementations lack distinguishing labels, SDN lacks the information needed to choose the target type.

### Abstract Base Classes as an Alternative

If implementations share an ID and common state, an abstract class may be more suitable than an interface:

```java
import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("PaymentMethod")
public abstract class PaymentMethodBase {

    @Id
    @GeneratedValue
    private Long id;

    private String displayName;
}

@Node("CardPayment")
public class CardPayment extends PaymentMethodBase {
    private String lastFourDigits;
}
```

SDN supports polymorphic mapping via an abstract base class annotated with `@Node`. The base class label serves as an additional label alongside the concrete implementation's label. `@Node` is not automatically inherited from a superclass or interface, so declare the annotation on domain class levels according to your model and version.

## 6. Limitations to Remember

| Scenario | Support Scope and Notes |
| --- | --- |
| Repository typed `Neo4jRepository<SomeInterface, ID>` | Not supported as an entity repository domain type; interfaces cannot define an ID field |
| Repository interface managing an entity class | Supported and is the standard way to declare a repository |
| Interface projection returning a subset of fields | Supported; getters must match domain type properties |
| Interface projection with SpEL `@Value` | Supported as an open projection, but lacks the same field-limiting optimization |
| Interface used as a relationship/property type in a domain hierarchy | Supported in scenarios documented in SDN 6+; concrete implementations must have proper mappings and labels |
| Interface declaring its own ID and saved as a standalone entity | Not supported; use a concrete class or an abstract base class |
| Multiple implementations sharing only one common label | Insufficient information to distinguish concrete types; requires both interface and implementation labels |

Other limitations also depend on the projection type. An interface projection is a proxy backed by the target entity; a DTO projection uses constructor or property mapping; a projection interface does not provide entity lifecycle semantics on its own. With custom queries, the result shape must match the projection/DTO type. If a query returns scalars, do not expect SDN to assemble a full entity graph from incomplete data.

## 7. How to Determine Exact Support in a Project

You cannot conclude the version solely from a Spring Boot name or an outdated article. Check the actual `org.springframework.data:spring-data-neo4j` dependency resolved in your build. If using Spring Boot dependency management, the SDN version may be managed transitively via a BOM. Then open the reference documentation for that exact version line and inspect the *Metadata-based Mapping*, *Class hierarchies*, and *Projections* sections.

When upgrading across the SDN 5.x to 6.x boundary, treat it as a major mapping model change: SDN 5.x is based on Neo4j-OGM using `@NodeEntity`; SDN 6.x uses native mapping with `@Node` and the Neo4j Java Driver. OGM interface hierarchies and native mapping interface hierarchies should not be assumed to share the exact same contract. Re-verify annotations, labels, IDs, repository domain types, queries, and graph data after migration.

Practical evaluation workflow:

1. Identify the exact SDN and Neo4j Java Driver versions being resolved.
2. Determine whether the interface is intended as a repository API, a projection, or a domain hierarchy type.
3. If it is a repository, ensure the generic domain type is an entity with an ID.
4. If it is a projection, check getters, nested properties, closed/open projection behavior, and result shape.
5. If it is a domain hierarchy, define concrete implementations, `@Node` annotations, and distinguishing labels for each type.
6. Write mapping tests for each implementation and for relationships referencing the interface.
7. When upgrading, cross-check the documentation for the exact target version and verify behavior with integration tests against a compatible Neo4j instance.

## Conclusion

SDN supports interfaces in multiple ways, but that does not mean every interface is an entity. A repository interface is a data access API; an interface projection is a proxy providing a partial view; a domain interface in SDN 6.x onward can participate in certain hierarchies to enable polymorphism, yet an interface cannot act as a repository domain type because it has no ID field. SDN 5.x uses the Neo4j-OGM model and has its own inheritance and projection rules. Verify the exact version and role of an interface before choosing a design, then validate with mapping tests rather than guessing from annotation names.

## References

- [Spring Data Neo4j 5.3.x Reference — Projections and Neo4j-OGM](https://docs.spring.io/spring-data/neo4j/docs/5.3.x/reference/html/)
- [Spring Data Neo4j 6.0.x Reference — Interfaces in Domain Hierarchies and Projections](https://docs.spring.io/spring-data/neo4j/docs/6.0.x/reference/html/)
- [Spring Data Neo4j 6.1.3 Reference](https://www.springframework.org/spring-data/neo4j/docs/6.1.3/reference/html/)
- [Spring Data Neo4j 7.0.0 Reference](https://docs.spring.io/spring-data/neo4j/docs/7.0.0/reference/html/)
- [Spring Data Neo4j 8.2.0 — Metadata-based Mapping](https://docs.spring.io/spring-data/neo4j/reference/object-mapping/metadata-based-mapping.html)
- [Spring Data Neo4j 8.2.0 — Projections](https://docs.spring.io/spring-data/neo4j/reference/projections/sdn-projections.html)
