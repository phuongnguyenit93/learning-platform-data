# Limitations Related to final, Inheritance, and Overridden Methods in Hibernate

Hibernate ORM supports lazy loading through **proxies** and **bytecode enhancement**. These two mechanisms help defer loading an entity or attribute until the application genuinely needs the data. However, they must work alongside Java's rules for inheritance, virtual dispatch, and method overriding. Consequently, the `final` modifier, private/static methods, and entity hierarchy design can directly affect lazy loading capability.

Common symptoms include:

- Entities save normally, yet `LAZY` associations load eagerly.
- A final method reads fields on an uninitialized proxy and sees incomplete state.
- `getClass()` returns a generated proxy class instead of the entity class.
- Subtype checks or casting in an inheritance hierarchy do not behave as expected.
- `equals()`, `hashCode()`, or `toString()` trigger lazy loading unintentionally.
- Methods overridden in subclasses alter dispatch or introduce side effects when ORM accesses persistent state.
- Enhancement helps certain final cases, yet the build pipeline or mapping is misconfigured.

You need to distinguish **subclass proxies**, **method interception**, **entity inheritance**, and **bytecode enhancement**. At the same time, separate Jakarta Persistence portability requirements from Hibernate-specific capabilities of a particular version.

## 1. Why Does Hibernate Need Proxies?

Suppose an order references a customer:

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "customer_id")
    private Customer customer;

    protected PurchaseOrder() {}

    public Customer getCustomer() {
        return customer;
    }
}
```

When the application loads the order:

```java
PurchaseOrder order = entityManager.find(
    PurchaseOrder.class,
    orderId
);
```

Hibernate may not load the entire Customer yet. Instead, it assigns a placeholder object holding an identifier to the `customer` field. When the application accesses a method needing unloaded state, the proxy asks Hibernate to initialize the entity.

```java
Customer customer = order.getCustomer();

// Hibernate can usually obtain the ID from the proxy without loading the whole entity.
Long customerId = customer.getId();

// Accessing real data can trigger a SELECT.
String name = customer.getName();
```

ID getter details depend on access strategy and provider, yet Hibernate can usually retrieve the identifier directly from the proxy.

Proxies help defer SELECTs, reduce loaded data volume, and represent associations via entity references. In return, a proxy is a Java object and must obey Java inheritance constraints.

## 2. How Do Subclass Proxies Work?

Suppose an entity:

```java
public class Customer {

    private Long id;
    private String name;

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
```

Hibernate can generate a runtime class extending Customer and overriding interceptable methods. Pseudocode:

```java
// Conceptual illustration, not actual Hibernate proxy code.
class CustomerHibernateProxy extends Customer {

    private LazyInitializer initializer;

    @Override
    public Long getId() {
        return initializer.getIdentifier();
    }

    @Override
    public String getName() {
        Customer target = initializer.initialize();
        return target.getName();
    }
}
```

When a method is called, the interceptor can return the identifier without loading, or initialize the entity and forward the call to the implementation. Actual proxy structure and internal dispatch mechanics depend on the Hibernate version.

If the entity class is `final`, Java forbids creating a subclass. If a method is `final`, a subclass cannot override that method. Thus, **a subclass proxy can only intercept points where Java permits override/dispatch**.

## 3. Jakarta Persistence Portability Requirements

Per Jakarta Persistence portability requirements, an entity class must have a public/protected no-argument constructor, must not be declared `final`, and must not have `final` persistent methods or persistent instance variables as specified. The entity must also have structure and visibility suitable for the provider to instantiate, access state, and persist it.

Portable entity example:

```java
@Entity
public class Customer {

    @Id
    private Long id;

    protected Customer() {
        // Constructor for the persistence provider.
    }

    public Long getId() {
        return id;
    }
}
```

Example not meeting the portability contract:

```java
@Entity
public final class Customer {

    @Id
    private final Long id;

    protected Customer() {
        this.id = null;
    }

    public final Long getId() {
        return id;
    }
}
```

Hibernate may support certain constructs outside portable limits in specific cases. When doing so, the application becomes tied to Hibernate/version and may not be portable to another JPA provider.

**Being able to persist a class does not mean that class complies with all Jakarta Persistence portability requirements.**

## 4. Final Entities and Lazy Proxy Limitations

Consider:

```java
@Entity
public final class Customer {

    @Id
    private Long id;

    private String name;

    protected Customer() {}

    public String getName() {
        return name;
    }
}
```

If lazy loading needs a subclass proxy of Customer, the `final` modifier prevents Hibernate from creating a subclass. The provider may have to load the association differently, often earlier, or fail to satisfy certain specific proxy requirements. The outcome also depends on enhancement, mapping, queries, and Hibernate version.

Do not claim every association to a `final` entity is always eager in every configuration. What is certain is that **a subclass proxy cannot extend a final class**.

`final` remains very useful for value objects not managed as entities:

```java
public final class Money {

    private final BigDecimal amount;
    private final Currency currency;

    public Money(BigDecimal amount, Currency currency) {
        this.amount = Objects.requireNonNull(amount);
        this.currency = Objects.requireNonNull(currency);
    }

    public BigDecimal amount() {
        return amount;
    }

    public Currency currency() {
        return currency;
    }
}
```

Money can be mapped with `@Embeddable` or a converter under an appropriate design, though a persistent embeddable must still satisfy corresponding mapping requirements. Do not infer that every `final` class is automatically suitable as an embeddable.

## 5. How Can Final Methods Break Interception?

```java
@Entity
public class Customer {

    @Id
    private Long id;

    private String name;

    public final String getName() {
        return name;
    }
}
```

If Hibernate uses a subclass proxy, the proxy cannot override `getName()`. Calls to a `final` method do not pass through the override interceptor generated for the proxy.

If the proxy lacks full persistent state yet, a `final` method reading the field directly can see uninitialized state on the proxy object, depending on how the proxy was built and the execution path.

```text
Real entity:
  id = 42
  name = "Nguyễn An"

Uninitialized proxy:
  identifier = 42
  persistent state not loaded

Interceptable method:
  proxy → initialize → returns "Nguyễn An"

Final method:
  cannot be overridden via subclass proxy
  → no corresponding interception path
```

Do not use `final` on getters or business methods reading persistent state if the application relies on subclass proxies.

### Final Methods Inherited from a Superclass

```java
@MappedSuperclass
public abstract class BaseEntity {

    @Id
    protected Long id;

    public final Long getId() {
        return id;
    }
}

@Entity
public class Customer extends BaseEntity {
    private String name;
}
```

Customer does not declare a `final` getter itself, yet still inherits the `final` method from BaseEntity. Customer's proxy subclass cannot override that method. Therefore, inspect the entire hierarchy, not only files annotated with `@Entity`.

Another `final` method can be more dangerous than a getter:

```java
public final boolean canPlaceOrder() {
    return status == Status.ACTIVE
        && creditLimit.compareTo(balance) > 0;
}
```

If this method executes on an uninitialized proxy without interception, it can read incomplete state.

## 6. Private, Static, and Method Visibility

Subclass proxies rely on inheritance and virtual dispatch:

- **Private methods:** cannot be overridden by subclasses.
- **Static methods:** belong to the class, not overridden by polymorphic dispatch; static hiding is not interception.
- **Final methods:** cannot be overridden.
- **Methods restricted by visibility/package/module:** may not be handled by proxy generation as expected.
- **Public/protected non-final instance methods:** usually the safer choice for subclass proxies.

Example:

```java
public class Customer {

    private String internalName() {
        return name;
    }

    public static String entityKind() {
        return "CUSTOMER";
    }

    public final String displayName() {
        return name;
    }

    protected String getNameForDomain() {
        return name;
    }
}
```

Private, static, and final methods are not extension points for subclass proxies. They can still be used for encapsulation or utility logic, yet do not expect Hibernate to intercept calls that do not go through virtual overrides.

## 7. Overridden Methods in Entity Hierarchies

Java allows subclasses to override superclass methods:

```java
@Entity
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
@DiscriminatorColumn(name = "payment_type")
public abstract class Payment {

    @Id
    private Long id;

    public String description() {
        return "Payment";
    }
}

@Entity
@DiscriminatorValue("CARD")
public class CardPayment extends Payment {

    @Override
    public String description() {
        return "Card payment";
    }
}
```

When Hibernate loads a concrete CardPayment entity, virtual dispatch invokes the subclass implementation. However, a proxy created for a mapped base type may not yet know the concrete subtype until data initialization is needed.

An overridden method can change behavior if it reads other fields, invokes lazy associations, or causes side effects. Avoid complex logic inside persistent getters/setters. The provider may invoke accessors during hydration, snapshotting, or dirty checking depending on access strategy.

### Superclass Calling an Overridden Method

```java
public abstract class Payment {

    public String summary() {
        return "Payment: " + detail();
    }

    protected abstract String detail();
}

@Entity
public class CardPayment extends Payment {

    @Override
    protected String detail() {
        return "card";
    }
}
```

`summary()` calls `detail()` via virtual dispatch. If called through a proxy and the entity is uninitialized, Hibernate must handle initialization before state-dependent logic runs. Final/private methods or enhancement not covering the access path can yield unexpected results.

## 8. Inheritance Strategy and Proxies Are Two Different Concerns

JPA supports inheritance strategies:

| Strategy | Storage layout | Notable impact |
|---|---|---|
| `SINGLE_TABLE` | Root and subtypes share one table, distinguished by discriminator | Root queries can return multiple subtypes |
| `JOINED` | Root table and separate tables per subclass | Loading concrete subtypes can require JOINs |
| `TABLE_PER_CLASS` | Each concrete class has its own table | Polymorphic queries may UNION multiple tables |

A proxy is a Java object representing an entity reference; an inheritance strategy is how the database stores the hierarchy. Java inheritance still obeys the same `final`/override rules regardless of whether data lives in one table or several.

## 9. Base-Type Proxies and Subtype Checks

Suppose:

```java
@Entity
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
public abstract class Payment {
    @Id
    private Long id;
}

@Entity
public class CardPayment extends Payment {
    private String lastFour;
}

@Entity
public class BankTransferPayment extends Payment {
    private String bankReference;
}
```

An association declared with the base type:

```java
@ManyToOne(fetch = FetchType.LAZY)
private Payment payment;
```

Hibernate can return a proxy representing Payment without having loaded the concrete subtype yet.

```java
Payment payment = invoice.getPayment();

boolean isPayment = payment instanceof Payment; // usually true
boolean isCard = payment instanceof CardPayment;
```

`instanceof Payment` is usually true because the proxy is a runtime subtype of Payment. Yet `instanceof CardPayment` may not reflect the true subtype before the proxy is initialized, depending on proxy strategy and mapping.

A proxy created for the base class is not necessarily an instance of a specific concrete subclass. Casting:

```java
CardPayment card = (CardPayment) payment;
```

can throw `ClassCastException` even when the real database row is CardPayment, if the runtime proxy is not of that subtype. The safe approach is resolving/initializing the type via appropriate Hibernate APIs or querying the concrete type explicitly.

## 10. `getClass()` and `instanceof` Answer Different Questions

`getClass()` returns the exact runtime class; `instanceof` checks assignability across class/interface relationships.

With subclass proxies:

```java
Customer customer = session.getReference(Customer.class, 42L);

System.out.println(customer instanceof Customer); // true
System.out.println(customer.getClass() == Customer.class); // usually false
```

The runtime class can be a class generated by Hibernate. Proxy class names are not an API contract and can change.

Therefore, code like this is error-prone:

```java
if (customer.getClass() == Customer.class) {
    // Handle Customer.
}
```

A proxy representing Customer can skip this branch even though it represents the same entity mapping.

### Retrieving the Proxy's Persistent Class

Hibernate has APIs for working with proxies:

```java
import org.hibernate.proxy.HibernateProxy;

static Class<?> proxyPersistentClass(Object entity) {
    if (entity instanceof HibernateProxy proxy) {
        return proxy.getHibernateLazyInitializer()
            .getPersistentClass();
    }
    return entity.getClass();
}
```

This is a Hibernate-specific API for subclass proxies. It returns the mapped class for which the proxy was created, yet **does not guarantee always knowing the real concrete subtype** if the proxy was created for a root type and remains uninitialized.

Hibernate also provides the `Hibernate.getClass(entity)` utility. In some APIs/versions, obtaining the real class can initialize the proxy and trigger a SELECT. Some versions offer a lazy class resolution API such as `Hibernate.getClassLazy`; check Javadocs for your exact version and avoid calling side-effecting class resolution on the hot path of `equals/hashCode`.

## 11. Field Access and Property Access

JPA can use field access or property access.

### Field Access

```java
@Entity
@Access(AccessType.FIELD)
public class Customer {

    @Id
    private Long id;

    private String name;

    public final String getName() {
        return name;
    }
}
```

Hibernate/JPA reads persistent state via fields per the mapping. A `final` getter still cannot be intercepted by a proxy, though field access and proxy behavior are two separate mechanisms.

### Property Access

```java
@Entity
@Access(AccessType.PROPERTY)
public class Customer {

    private Long id;
    private String name;

    @Id
    public Long getId() {
        return id;
    }

    public final String getName() {
        return name;
    }
}
```

With property access, getters/setters are persistent accessors per the mapping. `final` getters restrict proxy overriding/interception and violate JPA portability requirements for persistent methods.

Do not use `final` on persistent accessors as a guard around entities. If invariants need protection, use encapsulation and clear domain methods.

## 12. Overriding Getters Can Alter ORM Behavior

```java
@MappedSuperclass
public abstract class Person {

    protected String name;

    public String getName() {
        return name;
    }
}

@Entity
public class Customer extends Person {

    private String preferredName;

    @Override
    public String getName() {
        return preferredName != null
            ? preferredName
            : super.getName();
    }
}
```

If the mapping uses property access, overriding an accessor can affect metadata, how the provider reads state, and proxy dispatch. If an overridden method reads other fields or has side effects, Hibernate calling getters/setters during persistence can produce unpredictable behavior.

Do not place network calls, repository queries, lazy association traversals, or complex state-mutating logic inside persistent getters/setters. Accessors should have stable semantics. Derived properties should use separate business methods or appropriate mappings like `@Formula` if Hibernate-specific behavior is acceptable.

## 13. Overridden Methods Can Trigger Lazy Loading

```java
@Entity
public class Customer {

    @Id
    private Long id;

    @OneToMany(mappedBy = "customer", fetch = FetchType.LAZY)
    private List<PurchaseOrder> orders;

    public int getOrderCount() {
        return orders.size();
    }
}
```

`getOrderCount` accesses a lazy collection. When called:

- An uninitialized collection can emit a SELECT.
- A closed Session can lead to `LazyInitializationException`.
- If the method is `final` on a subclass proxy, interception may be bypassed and the method may run on incomplete proxy state.
- Enhancement may change the lazy interception path, yet still requires an appropriate Session.

If an API only needs the order count, a count/projection query is usually better than loading the collection.

## 14. equals/hashCode in Entities with Proxies

An entity may be compared in a `Set`, `Map`, or when matching objects across Sessions. Proxies complicate equality.

### The Mistake of Using getClass()

```java
@Override
public boolean equals(Object other) {
    if (other == null || getClass() != other.getClass()) {
        return false;
    }
    Customer that = (Customer) other;
    return id != null && id.equals(that.id);
}
```

If `other` is a proxy subclass, `getClass()` can differ from `Customer.class`. Two objects with the same persistent identity can be treated as unequal.

### The Mistake of Reading Associations

```java
@Override
public int hashCode() {
    return Objects.hash(id, name, orders);
}
```

`orders` may be lazy; calling `hashCode` can load the collection, causing N+1 or `LazyInitializationException`. Mutable collections can also change the hash code when relationships change.

### A Conditional Implementation Approach

For entities without complex inheritance and equality based on generated ID:

```java
@Override
public boolean equals(Object other) {
    if (this == other) {
        return true;
    }
    if (other == null) {
        return false;
    }
    if (!(other instanceof Customer that)) {
        return false;
    }
    return getId() != null
        && getId().equals(that.getId());
}

@Override
public int hashCode() {
    return Customer.class.hashCode();
}
```

This is not the right pattern for every entity. Ensure transient entities with null IDs are not treated as equal; hash codes remain stable before/after ID generation; ID getters are proxy-safe; identity semantics fit inheritance and tenant scope; and no lazy associations or mutable fields enter hash codes.

If an entity has a hierarchy, `instanceof Customer` can treat different subtypes as equal when IDs match. Some domains should use separate reference/value objects rather than forcing every case into a single `equals`.

## 15. Hibernate Proxies and Lombok

Lombok `@Data` typically generates getters, setters, `equals`, `hashCode`, and `toString` per configuration:

```java
@Data
@Entity
public class Customer {

    @Id
    private Long id;

    private String name;

    @OneToMany(mappedBy = "customer")
    private List<PurchaseOrder> orders;
}
```

This can cause:

- `equals` using `getClass` or comparing fields in proxy-unsafe ways.
- `hashCode` accessing lazy collections.
- `toString` loading the entire graph.
- Infinite recursion between bidirectional Customer and PurchaseOrder.
- Hash code changes when IDs or mutable associations change.

Not every Lombok annotation automatically makes methods `final`; inspect the generated code and configuration. Do not put `@Data` reflexively on entities.

A clearer option:

```java
@Getter
@Setter
@Entity
public class Customer {
    // Design equals/hashCode/toString explicitly.
}
```

Exclude associations from generated methods or write dedicated methods explicitly.

## 16. Do Interface-Based Proxies Solve Everything?

Some proxy strategies can use an interface instead of subclassing the entity, if supported by provider/mapping:

```java
public interface CustomerView {
    Long getId();
    String getName();
}

@Entity
public class Customer implements CustomerView {

    @Id
    private Long id;

    private String name;

    protected Customer() {}

    @Override
    public Long getId() {
        return id;
    }

    @Override
    public String getName() {
        return name;
    }
}
```

However, JPA associations are normally declared with entity types; interface proxy configuration is provider-specific; callers casting to concrete Customer can fail; `final` methods on concrete classes may not be intercepted if callers invoke the concrete implementation directly; and inheritance still needs type resolution.

Interfaces can be part of a proxy strategy, yet **are not a general fix for final entities or complex hierarchies**. An interface at an API boundary also does not turn lazy data into loaded data. If the API needs persistence-context independence, return materialized DTOs.

## 17. Where Does Bytecode Enhancement Differ from Subclass Proxies?

Hibernate supports **bytecode enhancement**: class bytecode is transformed to add ORM-supporting capabilities, such as lazy attribute loading, inline dirty tracking, association management in certain mappings, and attribute-access-level interception.

Unlike subclass proxies, enhancement modifies the entity class itself (or produces an enhanced bytecode variant). Therefore, some constraints caused by needing to generate subclasses can be eased.

| Aspect | Subclass proxy | Bytecode enhancement |
|---|---|---|
| Mechanism | Generates a runtime class extending entity | Transforms entity bytecode |
| Method interception | Overrides virtual methods | Instrumented code/attribute access |
| Final entity class | Cannot create subclass proxy | Can support some lazy interception paths depending on version |
| Final method | Cannot override via proxy subclass | Can be instrumented if enhancement supports that path |
| Lazy entity reference | Typically a proxy representing entity | Can use enhanced entity/interception |
| Lazy basic attributes | Not primary target | Can support with enhancement |
| Dirty tracking | Usually snapshot/ORM mechanisms | Can track writes inline |
| Needs build enhancement | Not necessarily | Requires build/runtime configuration |
| Portability | Hibernate proxy behavior | Hibernate-specific enhancement |

**Enhancement does not erase all Jakarta Persistence requirements.** A `final` class may be supported by Hibernate in certain enhancement configurations, yet still violate JPA portability requirements.

## 18. How Can Enhancement Help Final Entities?

With subclass proxies, a `final` class blocks subclass generation. Enhancement can inject interception logic into the entity's own bytecode for certain features.

```java
// Illustrative pseudocode, not actual enhancer-generated source.
public final class Customer
        implements PersistentAttributeInterceptable {

    private String name;

    public String getName() {
        // Enhanced bytecode can check the interceptor
        // before returning the attribute value.
        return name;
    }
}
```

This explains why enhancement can support lazy attribute loading without needing a subclass to override getters.

Still, note:

- The build pipeline must actually run enhancement on the right entity classes.
- Not every method/direct field access is intercepted in every mode.
- Entities still need an appropriate Session/transaction when lazy attributes are unloaded.
- Association types, inheritance, and custom access patterns still require testing.
- Final entities remain non-portable under JPA's entity class requirements.
- Enhanced lazy loading mechanisms and configuration APIs vary across Hibernate versions.

Do not turn on enhancement and rely merely on the application compiling. Verify bytecode is enhanced and lazy behavior works.

## 19. Lazy Attribute Loading and Inline Dirty Tracking

Lazy loading normally applies to associations:

```java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;
```

Yet an entity can also have large scalar attributes:

```java
@Basic(fetch = FetchType.LAZY)
@Lob
private String documentContent;
```

`FetchType.LAZY` for basic attributes is a hint per JPA; the provider may need enhancement to achieve lazy loading as desired.

```java
Document document = entityManager.find(Document.class, id);

// May not have loaded the LOB yet if enhancement/mapping supports it.
String title = document.getTitle();

// Accessing content can emit an additional SELECT.
String content = document.getDocumentContent();
```

Enhancement can also support inline dirty tracking, marking attributes dirty when code assigns values. Yet that does not mean every deep internal mutation is automatically detected:

```java
customer.getPreferences().put("theme", "dark");
```

If `preferences` is a mutable map and code only mutates the inner object without reassigning the field, tracking results depend on mutability plans, snapshots, and mappings. Enhancement does not turn every object graph into immutable values.

## 20. Final Fields and Constructors in Entities

Final persistent fields do not fit the provider model that needs to hydrate/update state under portability requirements:

```java
@Entity
public class Customer {

    @Id
    private final Long id;

    private final String name;

    protected Customer() {
        this.id = null;
        this.name = null;
    }
}
```

Hibernate may use reflection/bytecode mechanisms in some cases, yet you should not rely on them for portable entity design.

A clean design keeps the entity class and persistent fields non-final, while restricting mutation through domain APIs:

```java
@Entity
public class Customer {

    @Id
    @GeneratedValue
    private Long id;

    @Column(nullable = false, updatable = false)
    private String customerCode;

    private String name;

    protected Customer() {}

    public Customer(String customerCode, String name) {
        this.customerCode = Objects.requireNonNull(customerCode);
        this.name = Objects.requireNonNull(name);
    }

    public Long getId() { return id; }
    public String getCustomerCode() { return customerCode; }
    public String getName() { return name; }

    public void rename(String newName) {
        this.name = Objects.requireNonNull(newName);
    }
}
```

`updatable=false` expresses that Hibernate omits the field from UPDATEs; it does not guarantee absolute Java field immutability if other code modifies it via reflection.

Portable entities need a public/protected no-argument constructor. Constructors should not perform I/O, repository calls, or Session-dependent logic because providers can call constructors during hydration/proxying.

## 21. Kotlin Final-by-Default and the all-open Plugin

In Kotlin, classes and methods are `final` by default:

```kotlin
@Entity
class Customer(
    @Id
    val id: Long,
    var name: String
)
```

This can block subclass proxies. Kotlin is commonly configured with the `all-open` plugin for persistence annotations and `no-arg` for constructors.

Gradle configuration example:

```kotlin
plugins {
    kotlin("plugin.jpa") version "<kotlin-version>"
    kotlin("plugin.allopen") version "<kotlin-version>"
}

allOpen {
    annotation("jakarta.persistence.Entity")
    annotation("jakarta.persistence.MappedSuperclass")
    annotation("jakarta.persistence.Embeddable")
}
```

`plugin.jpa` can configure no-arg for JPA annotations; whether to use `all-open` separately or the combined plugin depends on Kotlin Gradle plugin/version. Check current Kotlin documentation and build output.

Kotlin `data class` generates `equals/hashCode/toString/copy` from primary constructor properties. On entities, IDs may not be generated yet, lazy associations may be accessed, hash codes can change, and `copy` can create another object carrying the same ID/associations. Entities should generally be hand-crafted classes; data classes fit DTOs/value objects better.

## 22. Java Records and Sealed Classes

Java records are implicitly `final` with `final` state components:

```java
public record CustomerRecord(Long id, String name) {}
```

Records work very well as DTO projections:

```java
public record CustomerSummary(Long id, String name) {}
```

Yet records should not be treated as drop-in replacements for entity classes needing lazy proxies, dirty checking, and lifecycle state.

Java `sealed` classes also restrict which classes are allowed to extend them:

```java
public sealed class Payment
    permits CardPayment, BankTransferPayment {
}
```

If Hibernate wants to generate a runtime proxy subclass, that class must be allowed to extend per sealed hierarchy rules. A proxy-generated subclass not in the `permits` list may not be permitted under normal subclassing rules.

Sealed entity hierarchies can conflict with subclass proxy generation. Provider/enhancement support depends on Hibernate/JDK version and how classes are compiled. Do not assume subclass proxies always work.

## 23. Module System and Proxy Generation

The Java Platform Module System (JPMS) can restrict reflective access or the ability to define generated classes in packages/modules. Hibernate proxies/enhancement need appropriate access to instantiate/intercept entities.

If entities reside in a named module whose packages are not opened to the ORM, the application may hit reflective access or proxy generation errors. `opens` directives may be required depending on Hibernate version:

```java
module com.example.application {
    requires jakarta.persistence;
    requires org.hibernate.orm.core;

    opens com.example.domain to org.hibernate.orm.core;
}
```

Actual module names depend on artifacts. Do not open packages reflexively; open only those packages needed per security/module design.

## 24. Logging, Serialization, and Fetch Plans

A logger:

```java
log.info("Customer: {}", customer);
```

can invoke `toString()`. If the implementation accesses lazy associations, logging can trigger SELECTs or errors after the Session closes.

JSON serializers can also call getters and traverse the graph:

```java
return ResponseEntity.ok(customer);
```

If serialization occurs outside a transaction, uninitialized proxies can throw exceptions. If the Session remains open, serialization can emit many unexpected queries.

If an API needs customer name and order count, use a projection:

```java
List<OrderSummary> summaries = entityManager.createQuery("""
    select new com.example.api.OrderSummary(
        o.id,
        c.name,
        count(l)
    )
    from PurchaseOrder o
    join o.customer c
    left join o.lines l
    where o.status = :status
    group by o.id, c.name
    """, OrderSummary.class)
    .setParameter("status", OrderStatus.OPEN)
    .getResultList();
```

Projections return needed data without leaking proxies outward. Fetch join/entity graph can also fit, though collection fetch joins can multiply rows and cause pagination issues. Choose fetch plans based on cardinality.

## 25. Testing Proxies and Enhancement

Hibernate provides APIs to check proxy initialization, such as `Hibernate.isInitialized`:

```java
import org.hibernate.Hibernate;

Customer customer = session.getReference(Customer.class, 42L);

assertFalse(Hibernate.isInitialized(customer));

customer.getName();

assertTrue(Hibernate.isInitialized(customer));
```

This is a Hibernate-specific utility. Results depend on mapping, enhancement, and how getters are invoked. Enhanced entities that are not subclass proxies may need different attribute-state checking APIs.

### Testing Final Methods

If a project has `final` classes/methods with Hibernate-specific support, test specifically:

- Does the entity persist/load?
- Are lazy associations genuinely lazy?
- What does calling a `final` getter on an uninitialized reference return?
- Is a SELECT emitted?
- Are warnings logged when creating proxies?
- When the Session closes, does the method throw an exception or read unloaded state?
- Does toggling enhancement change the outcome?

Test **uninitialized proxies**, not only fully loaded entities.

### Testing Inheritance

- Load base-type references for each subtype.
- Check `instanceof` before and after initialization.
- Attempt concrete subtype casts.
- Identify SQL needed to resolve discriminator/type.
- Check `equals`/`hashCode` between proxies and real entities.
- Check `final` methods in superclasses/mapped superclasses.

### Testing Enhancement

- Clean build with the enhancer.
- Load an entity and access only one lazy attribute.
- Capture SQL before/after.
- Mutate scalars and mutable components.
- Flush/reload to verify dirty tracking.
- Run tests using the exact artifact/build output used in production.

## 26. Common Mistakes and How to Handle Them

| Symptom | Cause | Resolution |
|---|---|---|
| Cannot create proxy for final entity | Subclass proxy cannot extend final class | Remove `final` if proxies/JPA portability needed; or evaluate enhancement |
| Final getter returns null/default | Method is not proxy-intercepted | Remove `final` from persistent accessors or test enhancement |
| `getClass() == Entity.class` returns false | Runtime class is a generated proxy | Use appropriate type-resolution APIs; understand initialization cost |
| Casting base proxy to subtype fails | Proxy does not yet represent concrete subtype | Initialize/resolve subtype or query concrete type |
| `equals/hashCode` emits SELECTs | Method reads lazy associations or triggers class resolution | Base equality on stable identity/key; avoid graph traversal |
| `toString` causes LazyInitializationException | Logger/serializer accesses lazy associations | Use DTOs / log IDs; exclude associations from `toString` |
| Kotlin entity cannot be proxied | Classes/methods are final by default | Configure `all-open`/`no-arg` properly |
| Enhancement enabled yet lazy attributes load eagerly | Enhancer did not run, entity unenhanced, or eager fetch plan | Check build tasks, bytecode, SQL, and version |
| Override causes side effects during hydration | Getter/setter contains complex logic | Keep accessors simple; separate business operations |
| Overlooked final method in superclass | Proxy inherits final method and cannot override | Audit the entire hierarchy |

## 27. Workflow for Choosing Proxies and Enhancement

```mermaid
flowchart TD
    A["Entity needs lazy loading?"] --> B{"Can subclass proxies be used?"}
    B -->|Yes| C["Keep class and persistent methods non-final"]
    B -->|No| D{"Accept Hibernate enhancement?"}
    D -->|Yes| E["Enable appropriate enhancement"]
    D -->|No| F["Design fetch plan/DTO"]
    C --> G["Test uninitialized proxies"]
    E --> H["Test enhanced bytecode/lazy access"]
    F --> I["Test query/projection"]
    G --> J["Test inheritance and equals/hashCode"]
    H --> J
    I --> K["Verify behavior on target provider"]
    J --> K
```

Implementation steps:

1. **Identify real lazy needs.** Which entity associations/basic attributes genuinely need deferred loading?
2. **Audit the entire hierarchy.** Entities, mapped superclasses, inherited methods, final classes, and overrides.
3. **Choose the mechanism.** Subclass proxy, bytecode enhancement, or fetch plan/DTO.
4. **Verify portability.** If JPA provider independence is required, follow entity class requirements.
5. **Check generated methods.** `equals`/`hashCode`/`toString` from Lombok or IDE.
6. **Observe SQL.** Determine when proxies/attributes initialize.
7. **Test after Session close.** Distinguish loaded data from unloaded lazy state.
8. **Test inheritance.** Base proxies, concrete subtypes, class checks, and casting.
9. **Check the build pipeline.** Enhancement must run for CI/production artifacts too.
10. **Record versions.** Hibernate, JDK, Kotlin plugin, build enhancer, and DB dialect.

## 28. Pragmatic Design Principles

For entities that work reliably with Hibernate:

- Keep entity classes non-final if subclass proxies and JPA portability are needed.
- Keep persistent accessors/methods needing proxy interception non-final.
- Check `final` methods inherited from mapped superclasses.
- Do not use private/static/final methods as interception boundaries.
- Avoid persistent getters/setters with side effects or network calls.
- Avoid Lombok `@Data` on entities unless equality/`toString` are explicitly controlled.
- Design `equals`/`hashCode` accounting for proxies, inheritance, and generated IDs.
- Do not rely on runtime proxy class names for domain logic.
- Use DTOs/projections at API boundaries instead of returning proxies outward.
- Enable bytecode enhancement only when the build pipeline and tests prove proper behavior.
- Use final entities/records for models where they fit; do not force them into the entity proxy model.
- Run integration tests against real Hibernate/JDK/build configurations.

Not every method on an entity has to be public, nor does every field need a getter. What matters is that **the persistent-state access paths the ORM needs to hydrate, intercept, or dirty-track are compatible with the mapping/provider mechanism in use**.

## 29. Summary: final, Inheritance, and Overrides Directly Affect ORM Interception

With subclass proxies, Hibernate needs an extendable class and overridable instance methods to intercept calls. Therefore:

1. **Final entities** cannot be proxied by subclassing.
2. **Final methods** cannot be overridden by proxy subclasses; methods reading persistent state can bypass lazy initialization.
3. **Final methods inherited from superclasses** impose the same restriction, even when the entity class is not declared final.
4. **Private/static methods** lack virtual dispatch suitable for subclass interception.
5. **Overrides in hierarchies** can alter method dispatch and must be tested alongside mapping/inheritance strategies.
6. **Proxy runtime class differs from entity class**; `getClass()` is not a general way to identify persistent type.
7. **Base-type proxies may not yet know the concrete subtype**, so subtype casting and `instanceof` must be handled intentionally.
8. **`equals`/`hashCode`/`toString`** can trigger lazy loading or violate equality contracts if based on proxy classes/associations.
9. **Bytecode enhancement** can support lazy attribute loading and inline dirty tracking without relying entirely on subclass overrides, yet is Hibernate-specific and version/build-dependent.
10. **Enhancement does not automatically erase Jakarta Persistence portability rules** and does not make every `final` method safe.
11. **Kotlin final-by-default, Java records, and sealed hierarchies** require explicit consideration in the persistence model.
12. **Integration tests with uninitialized proxies and real entity hierarchies** are the reliable way to verify behavior.

Choose entity structure according to the ORM mechanism the application actually uses. If relying on subclass proxies, keep classes/methods overridable; if relying on enhancement, manage build pipelines and test bytecode; if lazy entity references are unnecessary at a boundary, use DTOs/projections. Once these mechanisms are clearly distinguished, the constraints of `final`, inheritance, and method overrides become predictable design choices rather than runtime lazy-loading bugs.
