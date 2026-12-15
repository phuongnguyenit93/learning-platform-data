# Limitations of Records with Inheritance Proxies and Mutable-Lifecycle Entity Models

> **Module:** `JAVA_VERSION_JAVA16` · **Chapter:** Record Applications. Records were standardized in Java 16 and remain well-suited for representing DTOs, value objects, snapshots, and data transferred across application layers. However, records have intentional constraints: a record is always `final`, cannot extend another business class, and cannot be proxied by generating a subclass. These traits matter when working with AOP, lazy loading, and ORMs. This lesson focuses on choosing the right roles among records, interfaces, proxies, and mutable-lifecycle entities in modern Java.

## Objectives

After this lesson, you will be able to:

- Explain why a record cannot serve as a superclass or be subclassed.
- Distinguish inheritance-based proxies from interface-based proxies.
- Recognize CGLIB limitations and how Spring AOP selects proxies.
- Understand why records are unsuitable as JPA entities with managed identity and lifecycle.
- Use records in their proper roles as DTOs, value objects, snapshots, embeddables, or composite keys.
- Design entity classes compatible with persistence contexts, dirty checking, and lazy loading.
- Choose composition, interfaces, or adapters instead of inheritance when integrating records with other systems.

## 1. Records Have Inheritance Constraints by Design

A record is a specialized class intended to represent a set of values. According to the Java Language Specification, a record class is implicitly `final`. Its direct superclass is `java.lang.Record`, and record declarations have no `extends` clause.

Example:

```java
public record CustomerId(String value) {}
```

Another class cannot inherit from this record. The following declarations are invalid:

```java
// Invalid: a record cannot be extended.
class PremiumCustomerId extends CustomerId {}

// Invalid: records cannot have an extends clause.
public record CustomerId(String value) extends SomeBaseClass {}
```

This rule works in both directions:

- A normal class cannot extend a record.
- A record cannot extend an application-defined business class.

A record can still implement one or more interfaces. This is the appropriate mechanism for extending behavior and type contracts with records.

```java
interface Identified {
    String id();
}

record CustomerId(String value) implements Identified {
    @Override
    public String id() {
        return value;
    }
}
```

In this example, `CustomerId` does not extend a base class. It fulfills the `Identified` contract by implementing `id()`.

### 1.1. Why Cannot Records Be Extended?

Records target a value-based data model:

- Component lists are fixed in the header.
- Components are stored in final fields.
- The canonical constructor establishes initial instance state.
- Default `equals()` and `hashCode()` depend on components.
- Record classes are `final`, so no subclass can add extra state or alter equality via inheritance.

If records could be arbitrarily extended, subclasses could add new state or change equality semantics, making value-based contracts unpredictable. Being `final` keeps record data layout and semantics stable.

### 1.2. Use Interfaces When Multiple Implementations Are Needed

If multiple data types must share a contract, define an interface:

```java
interface PaymentReference {
    String reference();
}

record CardPaymentReference(String reference)
        implements PaymentReference {}

record BankTransferReference(String reference)
        implements PaymentReference {}
```

Callers can work with `PaymentReference` without knowing the concrete record type:

```java
final class PaymentPrinter {
    public static void printReference(PaymentReference payment) {
        System.out.println(payment.reference());
    }
}
```

This keeps records small and focused while allowing different classes or records to implement the same contract. Interfaces do not provide shared state like abstract classes, yet can declare methods and default methods when shared behavior is needed.

## 2. Inheritance-Based Proxies Cannot Subclass Records

Some frameworks create proxies by generating a new subclass extending the target class. The proxy overrides methods to add logging, transactions, security, retries, or lazy loading, then delegates calls to the real object.

That model requires the target class to be subclassable and intercepted methods to be overridable. Final records do not satisfy these conditions.

### 2.1. How Does a Subclass Proxy Work?

Conceptually, a subclass-based proxy has this structure:

```text
Client
  |
  v
GeneratedSubclass extends TargetClass
  |
  +-- intercept method
  |
  +-- delegate to target behavior
```

If `TargetClass` is `final`, `extends TargetClass` is illegal. Because records are always `final`, proxy tools cannot generate a subclass of a record in this way.

No CGLIB configuration can make a `final` class subclassable. If a framework forces class-based proxying, a record cannot serve as the target class for that mechanism.

### 2.2. Spring AOP and CGLIB

Spring AOP uses two common proxying mechanisms:

- **JDK dynamic proxy:** generates an object implementing specified interfaces and forwards calls through an `InvocationHandler`.
- **CGLIB proxy:** generates a subclass of the target class at runtime and overrides overridable methods.

CGLIB cannot proxy a `final` class because it cannot subclass it. Final methods also cannot be overridden to attach advice. Spring lets you configure proxy modes, so inspect the actual proxy strategy in your application rather than relying solely on annotations.

If a record implements an interface and Spring uses a JDK dynamic proxy, the proxy can wrap the record target through that interface. If configuration forces CGLIB, the record target still cannot be subclassed.

### 2.3. JDK Dynamic Proxies Can Wrap a Record via an Interface

A JDK dynamic proxy does not subclass the record. It creates a separate proxy class implementing the interface, then delegates calls to the target.

Example:

```java
import java.lang.reflect.Proxy;
import java.math.BigDecimal;

public final class PriceProxyDemo {
    public interface PriceSource {
        BigDecimal price();
    }

    public record FixedPrice(BigDecimal price) implements PriceSource {}

    public static void main(String[] args) {
        PriceSource target = new FixedPrice(new BigDecimal("125000"));

        PriceSource proxy = (PriceSource) Proxy.newProxyInstance(
                PriceSource.class.getClassLoader(),
                new Class<?>[] { PriceSource.class },
                (proxyObject, method, arguments) -> {
                    System.out.println("Calling " + method.getName());
                    return method.invoke(target, arguments);
                }
        );

        System.out.println(proxy.price());
        System.out.println(proxy instanceof PriceSource); // true
        System.out.println(proxy instanceof FixedPrice);  // false
    }
}
```
The call `proxy.price()` is routed to the invocation handler, which then invokes the method on the `FixedPrice` target. The proxy object implements `PriceSource`, yet is not an instance of `FixedPrice`.

This is a key point: an interface-based proxy wraps a record without altering the record's `final` nature. Callers must reference it through the interface. If code attempts to cast the proxy to the concrete record type, it will fail.

### 2.4. When Is an Interface Proxy Not Enough?

An interface proxy only exposes methods declared in the interface. If a record has methods not present on the interface, callers cannot invoke those methods through the proxy.

If an API requires passing objects by concrete record type, checks `instanceof FixedPrice` directly, or calls non-interface methods, an interface proxy is no longer transparent to callers.

When service interception is needed, put interfaces at service boundaries and keep records as input/output data. Avoid turning every record into a service merely to apply AOP.

## 3. Distinguishing the Proxy Object from the Target Object

The proxy and the target are two objects with different roles:

| Characteristic | Target record | Interface proxy |
|---|---|---|
| Runtime type | Record class | JDK-generated proxy class |
| Subclassing the record | Cannot be subclassed | Does not subclass the record |
| Interface implementation | Possible | Implements specified interfaces |
| Calling accessors | Directly on the record | Through invocation handler then delegated |
| `instanceof RecordType` | `true` | Typically `false` |
| Usable as value object | Yes | Should not replace target in equality/value semantics |

Do not pass a proxy where a genuine value object is expected, such as a `Map` key relying on record type or when serializing a specific record class. Proxies may not preserve the same class, identity, annotations, or metadata as the target.

If logging, timing, or authorization checks are needed on service calls, place the proxy at the service interface boundary. Record data flows through the service as arguments or return values.

## 4. Records and Mutable-Lifecycle Entity Models

Records typically model values. ORM entities typically model objects with identity managed by a persistence context across multiple states.

An entity may be:

- Newly created and not yet managed.
- Attached to a persistence context.
- Mutated inside a transaction.
- Synchronized to the database on flush.
- Detached when the persistence context closes or the entity is detached.
- Marked for removal and deleted when the transaction syncs.

In JPA/Hibernate, the framework must track entities, map identities, manage associations, and potentially create proxies for lazy loading. This model contrasts with records, which are data snapshots fully constructed via canonical constructors.

### 4.1. Entities Typically Need Framework-Manageable Capabilities

Jakarta Persistence specifies several requirements for entity classes:

- An entity must not be a record.
- An entity must be a non-`final` class.
- An entity needs a `public` or `protected` no-argument constructor.
- Entity methods and persistent instance variables must not be `final` per specification portability requirements.

These rules enable persistence providers to instantiate and manage entities as well as generate proxies when needed. Java generates a canonical constructor for records rather than a no-arg entity constructor. Even if an overloaded constructor is written manually, records remain `final`, and Jakarta Persistence 3.2 prohibits designating records as entities.

### 4.2. Example Entity Class with Identity and State

A simple entity can be declared as:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Version;
import java.util.Objects;

@Entity
public class CustomerEntity {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    private long version;

    private String name;

    protected CustomerEntity() {
        // For the persistence provider.
    }

    public CustomerEntity(String name) {
        rename(name);
    }

    public Long id() {
        return id;
    }

    public String name() {
        return name;
    }

    public void rename(String newName) {
        Objects.requireNonNull(newName, "newName");
        String normalized = newName.strip();

        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("name must not be blank");
        }

        this.name = normalized;
    }
}
```

This class is non-`final` and has a `protected` no-args constructor. `rename` mutates entity state in a controlled manner. `@Version` supports optimistic locking to detect conflicting updates according to the persistence provider's mechanism.

The example uses field access because `@Id` is placed on the field. In real applications, pick property access or field access consistently according to your mapping conventions.

### 4.3. Managed Entities Differ from Record Copies

Example inside a transaction:

```java
CustomerEntity customer = entityManager.find(CustomerEntity.class, customerId);

customer.rename("Nguyen An");

// No need to construct a new CustomerEntity and call update.
// The persistence context tracks the managed entity.
entityManager.flush();
```

While an entity is managed, state changes are detected and synchronized by the persistence provider via dirty checking. Exact timing of SQL emission depends on flush mode, transaction, and provider.

With records, updates normally create a new instance and pass it through application layers. Records have neither persistence identity nor automatic persistence-context tracking like entities.

### 4.4. Entities Do Not Mean Every Field Needs a Public Setter

An entity can keep fields `private` and expose only business methods to change state. For instance, `rename` validates the name before assignment. There is no need to expose setters for every field when business rules disallow arbitrary updates.

Entity mutability can be controlled through business methods, transactions, and the persistence context. The distinction is that the object has identity and state spanning a persistence lifecycle, not that arbitrary code is free to mutate it directly.

## 5. Why Are Records Not Portable JPA Entities?

Jakarta Persistence 3.2 explicitly states that enums, records, and interfaces must not be designated as entities. Entity classes must be non-`final` and have a `public` or `protected` no-arg constructor.

Therefore, the following declaration is not a portable entity under Jakarta Persistence:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;

@Entity
public record CustomerEntity(Long id, String name) {}
```

Do not conclude that because a provider can inspect a record via reflection or constructor, the record becomes a valid entity under the specification. Mapping may rely on provider-specific extensions, versions, and proxy/lifecycle limitations; portable applications must follow the standard contract.

Hibernate documents persisting certain `final` classes in provider-specific modes, yet `final` classes restrict proxy-based lazy loading. That does not alter Jakarta Persistence's portable rule prohibiting records from being designated as entities. Distinguish provider-specific capabilities from standard contracts when designing applications that may move across persistence providers.

### 5.1. Records Still Have a Place in Jakarta Persistence

Not using records as entities does not mean records cannot participate in the persistence model.

Jakarta Persistence 3.2 allows records as:

- **Embeddable values:** a value embedded in an entity, with no separate persistent identity.
- **Composite primary key classes:** types representing multi-component primary keys.

Embeddable example:

```java
import jakarta.persistence.Embeddable;
import java.util.Objects;

@Embeddable
public record Address(
        String street,
        String city,
        String postalCode
) {
    public Address {
        Objects.requireNonNull(street, "street");
        Objects.requireNonNull(city, "city");
        Objects.requireNonNull(postalCode, "postalCode");

        street = street.strip();
        city = city.strip();
        postalCode = postalCode.strip();

        if (street.isEmpty() || city.isEmpty() || postalCode.isEmpty()) {
            throw new IllegalArgumentException("Address fields are required");
        }
    }
}
```

An entity can hold `Address` as a value:

```java
import jakarta.persistence.Embedded;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;

@Entity
public class SupplierEntity {
    @Id
    @GeneratedValue
    private Long id;

    @Embedded
    private Address address;

    protected SupplierEntity() {}

    public SupplierEntity(Address address) {
        this.address = address;
    }

    public Long id() {
        return id;
    }

    public Address address() {
        return address;
    }

    public void changeAddress(Address newAddress) {
        this.address = newAddress;
    }
}
```

`Address` is an immutable value object compared by value; `SupplierEntity` remains an entity with identity and a lifecycle managed by the persistence context. When the address changes, the entity replaces its `Address` component with a new value.

Note: support for records as embeddables was added in Jakarta Persistence 3.2. Verify your application's API version and persistence provider before using it; do not assume older versions offer the same support.

### 5.2. Records as Composite Primary Keys

Records also suit composite keys because components are named and equality is generated by value:

```java
import java.io.Serializable;

public record OrderId(String tenantCode, long orderNumber)
        implements Serializable {}
```

In Jakarta Persistence 3.2, records can be used as primary key classes. This example illustrates the key type; exact mapping with `@EmbeddedId` or `@IdClass` must follow the rules of your persistence version and provider.

Do not confuse a composite key record with an entity record. The key is a value object identifying an entity; the entity itself remains a class meeting persistence requirements.

## 6. Records Fit Value Objects, DTOs, and Snapshots

Records fit well when data:

- Is completely constructed at initialization time.
- Is compared by component values.
- Does not require subclassing to extend state.
- Does not require ORM-managed identity and direct lifecycle tracking.
- Is passed between layers or stored as a snapshot.

Example response DTO:

```java
public record SupplierView(Long id, Address address) {}
```

Converting entity to DTO at the boundary:

```java
public final class SupplierMapper {
    private SupplierMapper() {}

    public static SupplierView toView(SupplierEntity supplier) {
        return new SupplierView(supplier.id(), supplier.address());
    }
}
```

This mapper illustrates converting an entity into a snapshot. The DTO does not retain a persistence proxy or persistence context; it carries only the data needed for the response.

Records can also represent query results, message/event payloads, validated configurations, or domain values like `Money`, `Address`, and `DateRange`.

## 7. Choosing Data Types by Role

| Need | Suitable choice | Reason |
|---|---|---|
| Request/response data | Record DTO | Clear structure, constructor validation, value equality |
| Domain value without separate identity | Record value object | Component-based equality, easy snapshots |
| JPA-managed entity | Non-final entity class | Satisfies lifecycle, identity, proxy, and persistence rules |
| Value embedded in an entity | Record embeddable if Jakarta Persistence 3.2/provider supports it | Value without separate identity |
| Composite primary key | Record key class per supported persistence version | Named components and value equality |
| Service needing AOP | Service class implementing an interface | Can use JDK dynamic proxies |
| Multi-implementation contract | Interface | Lets both records and classes implement it |
| Shared behavior with state | Composition or appropriate base class | Records cannot extend business classes |

Do not pick a record simply because it is shorter than a class. Choose by semantics: value vs. identity, snapshot vs. lifecycle, complete construction vs. framework-managed object.

## 8. Alternatives to Inheritance and Class Proxies

When a system requires inheritance or subclass proxies, several design alternatives are available.

### 8.1. Use Interfaces for Contracts

If multiple implementations or interface proxies are needed:

```java
public interface SupplierReader {
    SupplierView findById(long id);
}
```

A service implementation can read `SupplierEntity` and convert it into `SupplierView`. The framework can create a JDK dynamic proxy implementing `SupplierReader`. The DTO record is the return value and needs neither proxying nor subclassing.

### 8.2. Use Composition Instead of a Base Class

If a record must carry common fields shared with another type, include that type as a component:

```java
import java.time.Instant;

record AuditInfo(String createdBy, Instant createdAt) {}

public record DocumentSnapshot(
        String documentId,
        String title,
        AuditInfo audit
) {}
```

Composition makes explicit which data belongs to the snapshot. It avoids trying to force records into class hierarchies they cannot join.

### 8.3. Use Decorators at the Interface Boundary

To add logging or metrics around a service, create a decorator implementing the same interface:

```java
import java.util.Objects;

public final class LoggingSupplierReader implements SupplierReader {
    private final SupplierReader delegate;

    public LoggingSupplierReader(SupplierReader delegate) {
        this.delegate = Objects.requireNonNull(delegate, "delegate");
    }

    @Override
    public SupplierView findById(long id) {
        System.out.println("Find supplier " + id);
        return delegate.findById(id);
    }
}
```

A decorator does not need to extend the target class. It holds a reference to a delegate and adds behavior at the interface boundary. This is a clean approach when an AOP framework is unnecessary.

## 9. Common Misconceptions

| Misconception | Reality | Fix |
|---|---|---|
| Records can extend abstract classes | Records are always `final` and have no `extends` clause | Use interfaces or composition |
| Records cannot implement interfaces | Records can implement multiple interfaces | Declare contracts via interfaces |
| Every proxy requires subclassing | JDK dynamic proxies implement interfaces | Use interface proxies when the contract fits |
| CGLIB can proxy records with special config | CGLIB needs subclassing; records are `final` | Choose interface proxies or decorators |
| A JDK proxy is still an instance of the target record | The proxy is a separate object implementing the interface | Reference via the interface type at call sites |
| Records work as JPA entities because they have full constructors | Jakarta Persistence 3.2 forbids records as entities | Use entity classes, and records as DTOs/values |
| Records cannot be used with ORMs at all | JPA 3.2 allows records as embeddables and composite key classes | Check provider and version |
| Entities must have public setters for all fields | Can use private fields and business methods | Keep mutation controlled |
| Mutable entities and immutable records are directly interchangeable | Identity/lifecycle differs from value/snapshot | Convert at boundaries |

## 10. Checklist for Choosing Records, Proxies, and Entities

Before selecting a type, verify:

1. Does this type represent a value or an entity with identity?
2. Does it need to extend a business class?
3. Does the proxy framework use JDK interface proxies or subclass proxies?
4. Does anything need to cast a proxy to a concrete type?
5. If using an ORM, do the persistence specification and provider support the record's intended role?
6. Are lazy loading, dirty checking, or lifecycle callbacks required?
7. Are record components a complete, valid snapshot immediately on construction?
8. Can interfaces or composition express the contract?
9. Are DTOs holding proxies/entities instead of data detached from the persistence context?
10. Does your Jakarta Persistence/provider version support record embeddables or composite keys if used?

## 11. Practice Exercises

**Exercise 1 — Inheritance constraints:** Create `CustomerId` as a record and try writing a class that extends it. Observe the compiler error. Then define an `Identified` interface and have the record implement it.

**Exercise 2 — JDK dynamic proxy:** Create a `PriceSource` interface and a `FixedPrice` record. Use `Proxy.newProxyInstance` to wrap the target record. Test `instanceof PriceSource` and `instanceof FixedPrice`, and explain the results.

**Exercise 3 — Spring AOP:** Create a service interface and an implementation. Compare interface-based proxies with class-based proxies. Explain why a record cannot serve as a target for CGLIB subclass proxies.

**Exercise 4 — Entities and value objects:** Create `SupplierEntity` with an ID and a method to change its address. Create a `SupplierView` record to return data from an API. Write a mapper and explain the lifecycles of both objects.

**Exercise 5 — Persistence records:** Based on Jakarta Persistence 3.2, create an `Address` record as an embeddable or a composite key record. Contrast that type with an entity class having identity and a persistence lifecycle.

---

## References

- [Java Language Specification, Java SE 16 — Record Classes](https://docs.oracle.com/javase/specs/jls/se16/html/jls-8.html): record classes are `final` and have `java.lang.Record` as their direct superclass.
- [Java SE API — java.lang.reflect.Proxy](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/reflect/Proxy.html): dynamic proxies implement specified interfaces.
- [Jakarta Persistence 3.2 Specification](https://jakarta.ee/specifications/persistence/3.2/jakarta-persistence-spec-3.2.html): records must not be designated as entities; entity classes require non-`final` and no-args constructor, while records can be embeddables.
- [Jakarta Persistence 3.2 Specification — Embeddable Classes](https://jakarta.ee/specifications/persistence/3.2/jakarta-persistence-spec-3.2.html#embeddable-classes): records can serve as embeddables.
- [Spring Framework Reference — Proxying Mechanisms](https://docs.spring.io/spring-framework/reference/6.2/core/aop/proxying.html): Spring AOP uses JDK dynamic proxies or CGLIB; CGLIB cannot proxy `final` classes.
- [Hibernate ORM User Guide — Prefer non-final classes](https://docs.hibernate.org/stable/orm/userguide/html_single/): `final` classes restrict proxies for lazy loading; guidance on entities and embeddables.

---

**Remember:** Records are value-oriented and `final`; ORM entities typically require identity, a persistence lifecycle, and provider manageability. Subclass proxies cannot extend records, though interface proxies can wrap record targets if the record implements an interface. Use records for DTOs, value objects, snapshots, embeddables, or composite keys as supported by your persistence version; use dedicated entity classes for objects with ORM-managed lifecycles.
