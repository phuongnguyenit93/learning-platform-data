# Unproxying and Determining Types When Working with the Real Entity

Hibernate can return a **proxy** instead of a fully loaded entity. A proxy is a placeholder object representing an entity by identifier, allowing reading state from the database to be deferred until the application genuinely needs it. This mechanism supports lazy loading, yet also introduces a distinction between the **object's runtime Java type**, its **mapped entity type**, and the **real concrete entity class being represented**.

When calling APIs that depend on a concrete class, using reflection, checking types in an entity hierarchy, mapping to DTOs, or passing objects to libraries that do not understand Hibernate proxies, the application may need to determine the real persistent type or retrieve the implementation behind the proxy.

Hibernate provides several APIs for different purposes:

- `Hibernate.getClass(entity)`: obtains the entity type behind the proxy; this operation **may initialize the proxy**.
- `Hibernate.getClassLazy(entity)`: attempts to obtain the type **without initializing the proxy if possible**; in cases where the type cannot be determined without reading data, the proxy may still have to initialize.
- `Hibernate.unproxy(entity)`: retrieves the real implementation behind the proxy; if needed, Hibernate initializes the proxy first.
- `Hibernate.unproxy(entity, EntityType.class)`: type-checked variant returning the implementation of the expected type.
- `Hibernate.isInitialized()` and `Hibernate.initialize()`: checks or proactively initializes a proxy/collection.

These APIs are **Hibernate-specific**. They do not mean an unproxied object has loaded the entire object graph, nor do they replace designing fetch plans, transactions, or DTOs.

## 1. Three Type Concepts to Distinguish

Consider a `Department` entity:

```java
@Entity
public class Department {
    @Id
    private Long id;

    private String name;
}
```

When loaded directly:

```java
Department department = em.find(Department.class, 10L);
```

the returned object is typically an instance of the entity class or a representation enhanced by Hibernate.

However, with:

```java
Department reference = em.getReference(Department.class, 10L);
```

Hibernate can return a proxy subclass representing `Department#10`, without needing to read the entity's columns yet.

There are three distinct questions:

| Concept | Question | Example |
| --- | --- | --- |
| **Runtime Java class** | Which class does `object.getClass()` return? | May be `Department$HibernateProxy$...` |
| **Mapped/persistent class** | Which entity type does Hibernate map the object to? | `Department.class` |
| **Concrete entity type** | Which subtype in an inheritance hierarchy does the database row actually belong to? | `CardPayment.class` or `BankTransfer.class` |

Not every proxy makes the three answers differ. For an entity without inheritance, the mapped class and concrete entity type usually coincide. With proxy subclasses or polymorphic relationships, greater care is needed.

### 1.1. Why Can `getClass()` Be Surprising?

```java
Department reference = em.getReference(Department.class, 10L);

System.out.println(reference instanceof Department); // usually true
System.out.println(reference.getClass() == Department.class); // may be false
```

Hibernate can generate a proxy subclass to intercept method calls and initialize the entity when needed. Hence the runtime class may be a generated proxy class, even though the object represents a `Department`.

This does not mean the proxy is a new entity type in the data model. It is a technical representation of the mapped entity.

## 2. What Does a Proxy Exist For?

A proxy allows Hibernate to defer loading state:

```java
Department reference = em.getReference(Department.class, 10L);
```

If the entity is not yet in the persistence context, Hibernate can return a proxy object holding identity info and a link to the `Session` needed to load the entity on demand.

Simple model:

```text
Application
   |
   | em.getReference(Department.class, 10)
   v
Hibernate proxy
   ├─ mapped entity type
   ├─ identifier = 10
   ├─ initialized state? may be false
   └─ lazy initializer
             |
             | when real state is needed
             v
       Hibernate Session
             |
             v
       Database SELECT
             |
             v
       Entity implementation
```

Benefits:

- Assign a relationship to another entity solely by identifier without loading the entire entity.
- Defer reading unused data.
- Reduce loaded data volume in use cases needing only a reference.
- Support lazy associations such as `@ManyToOne(fetch = LAZY)`.

However, proxies also have limits: they depend on a persistence context/session to initialize, can emit unexpected SQL, and have a runtime class different from the entity class.

### 2.1. `getReference()` Does Not Verify Row Existence

```java
Department reference = em.getReference(Department.class, 999L);
```

The provider can return a proxy without executing a SELECT yet. Therefore, calling `getReference()` successfully **does not prove** `Department#999` exists in the database.

When the application accesses an attribute requiring proxy initialization, Hibernate can query and discover no row exists, leading to errors such as `EntityNotFoundException` per API/provider semantics.

If the goal is to check whether an entity exists, use `find()` or an appropriate existence query. Do not use `unproxy()` as a cheap existence check: unproxy can trigger data loading.

## 3. Entity and Lazy Relationship Example

```java
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.Id;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

@Entity
@Table(name = "departments")
public class Department {

    @Id
    private Long id;

    private String name;

    protected Department() {
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
```

```java
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

@Entity
@Table(name = "employees")
public class Employee {

    @Id
    private Long id;

    private String fullName;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "department_id")
    private Department department;

    protected Employee() {
    }

    public Long getId() {
        return id;
    }

    public String getFullName() {
        return fullName;
    }

    public Department getDepartment() {
        return department;
    }
}
```

When loading employee:

```java
Employee employee = em.find(Employee.class, 100L);
Department department = employee.getDepartment();
```

If the association is lazy and no managed `Department` is in the persistence context yet, `department` may be an uninitialized proxy.

Some observations:

```java
System.out.println(department instanceof Department);
System.out.println(department.getClass());
System.out.println(department.getId());
```

The ID getter call can usually be served from the identifier without initializing the proxy, depending on mapping/access strategy. Calling `getName()` requires entity state and therefore can emit a SELECT.

**Do not infer SQL count solely from the number of Java methods called.** Check whether the proxy is already initialized, whether the entity is in the L1 cache, and which Hibernate version/mapping is in use.

## 4. `Hibernate.unproxy()` Retrieves the Implementation Behind the Proxy

Import:

```java
import org.hibernate.Hibernate;
```

Usage:

```java
Department reference = em.getReference(Department.class, 10L);

Department actual = Hibernate.unproxy(reference);

System.out.println(actual.getClass());
System.out.println(actual.getName());
```

For an uninitialized proxy subclass, `Hibernate.unproxy()` asks Hibernate to retrieve the real implementation behind the proxy. That usually **initializes the proxy** and can emit SQL.

If `reference` is not a Hibernate proxy, the method returns the existing object; there is no proxy layer to strip.

You can use the typed overload:

```java
Department actual = Hibernate.unproxy(
    reference,
    Department.class
);
```

This overload is useful when code needs a specific result type and wants to verify/cast to that type. If the object is incompatible with the requested type, the operation can fail with a cast error.

### 4.1. Unproxy Does Not Copy the Entity

`Hibernate.unproxy()` does not create a DTO copy or clone the object graph. It returns the implementation represented by the proxy in the persistence context.

Thus:

```java
Department actual = Hibernate.unproxy(reference);

actual.rename("New name");
```

if `actual` is still managed, that change continues to be tracked by Hibernate just like a change on a normal managed entity. Unproxy does not detach the entity, commit the transaction, or immediately write SQL.

### 4.2. Unproxy Does Not Load All Relationships

Suppose `Department` has a lazy collection:

```java
@OneToMany(mappedBy = "department", fetch = FetchType.LAZY)
private List<Employee> employees;
```

After:

```java
Department actual = Hibernate.unproxy(reference);
```

Hibernate has retrieved the `Department` implementation, yet `employees` may still be an uninitialized lazy collection.

```java
System.out.println(Hibernate.isInitialized(actual.getEmployees()));
```

This may still be `false`.

Unproxy resolves **the proxy of the passed-in entity**; it does not automatically fetch every association, collection, or lazy basic attribute in the graph.

## 5. `Hibernate.getClass()` Determines the Entity Class Behind the Proxy

If you only need to know the class rather than retrieve the implementation, you can use:

```java
Class<?> entityClass = Hibernate.getClass(reference);
```

For a Hibernate proxy, this API returns the class of the represented entity rather than the runtime proxy subclass.

Example:

```java
Department reference = em.getReference(Department.class, 10L);

Class<?> runtimeType = reference.getClass();
Class<?> entityType = Hibernate.getClass(reference);

System.out.println(runtimeType.getName());
// May be an auto-generated Hibernate proxy class.

System.out.println(entityType.getName());
// Department.
```

**Note:** `Hibernate.getClass()` can initialize the proxy. If the goal is solely logging/checking type without wanting to emit SQL, do not assume calling this API is free.

### 5.1. When Only the Class Is Needed, No Need to Unproxy the Object

There is no need to retrieve the implementation if you only want to choose a processing branch:

```java
Class<?> type = Hibernate.getClass(entity);

if (type == Department.class) {
    // Handle per entity type.
}
```

However, because `getClass()` can initialize the proxy, consider `getClassLazy()` or other metadata APIs when avoiding initialization matters.

Do not use:

```java
entity.getClass() == Department.class
```

if `entity` can be a proxy subclass.

## 6. `Hibernate.getClassLazy()` When Wanting to Limit Proxy Initialization

Newer Hibernate versions provide:

```java
Class<?> entityClass = Hibernate.getClassLazy(entity);
```

The purpose of this API is to obtain the entity type **without initializing the proxy if Hibernate can determine the type**.

The "if possible" condition is important:

- For a proxy whose actual entity type is already clearly known, Hibernate can return the mapped type without reading the entire entity.
- For polymorphic associations, a proxy may only know the declared/root type. The true concrete subtype may require reading the database.
- If the exact type cannot be determined without initializing, Hibernate may initialize the proxy.

`getClassLazy()` exists in newer Hibernate versions; check the Javadoc of the **exact version** you are using before calling it. If the project runs an older Hibernate lacking this method, you cannot replace it with `Object.getClass()` and expect the same semantics.

### 6.1. `getClassLazy()` Is Not a "Never Emits SQL" Promise

Polymorphic relationship example:

```java
@Entity
@Inheritance(strategy = InheritanceType.JOINED)
public abstract class PaymentInstrument {
    @Id
    private Long id;
}
```

Subtypes:

```java
@Entity
public class CardPayment extends PaymentInstrument {
    private String lastFourDigits;
}

@Entity
public class BankTransfer extends PaymentInstrument {
    private String bankCode;
}
```

A proxy created from an association declared with type `PaymentInstrument`. If Hibernate does not yet know whether the specific row is a `CardPayment` or `BankTransfer`, returning the exact concrete class may require querying the appropriate discriminator/join data.

Therefore `getClassLazy()` is an option that **attempts to avoid initialization**, not a guarantee against database access across all inheritance models.

## 7. Comparing APIs for Determining Type and Retrieving Implementation

| API | Result | Can initialize proxy? | When to use |
| --- | --- | --- | --- |
| `object.getClass()` | Runtime Java class | Does not initialize just to get class | Debugging runtime objects; unsuitable for determining persistent class |
| `Hibernate.getClass(object)` | Class of entity behind proxy | Can | Need exact entity class and accept loading if needed |
| `Hibernate.getClassLazy(object)` | Tries to return entity class without initializing | Can if type cannot be determined | SQL-sensitive type checks on supported Hibernate versions |
| `Hibernate.unproxy(object)` | Entity implementation behind proxy | Yes, if proxy is uninitialized | Need to operate on the real object |
| `Hibernate.unproxy(object, Type.class)` | Implementation with expected type | Yes | Need typed result and type check |
| `Hibernate.initialize(object)` | `void`; initializes proxy/collection | Yes | Want explicit initialization without unwrapping |
| `Hibernate.isInitialized(object)` | `boolean` | Does not just to check | Observing lazy state |
| `PersistenceUnitUtil.getIdentifier(entity)` | Identifier per JPA | Do not rely on provider-specific assumptions if strictly avoiding loads | Getting ID via standard API |
| `PersistenceUnitUtil.isLoaded(entity)` | Load state per JPA | Not an unproxy request | Portable load-state check |

No API in the table simultaneously returns the concrete implementation, guarantees never emitting SQL, and loads the entire graph. Choose according to the actual question your code asks.

## 8. `unproxy()` Differs from `initialize()`

Two APIs are often confused:

```java
Hibernate.initialize(reference);
Department actual = Hibernate.unproxy(reference);
```

Differences:

- `initialize()` requests initializing the proxy or collection. It returns `void`; the `reference` variable still holds the existing Java reference.
- `unproxy()` returns the entity implementation behind the proxy. If the proxy is uninitialized, the operation can initialize it.
- Neither automatically initializes all associations of the entity.
- Both need an appropriate context if lazy data has not been loaded yet.

Example:

```java
Department reference = em.getReference(Department.class, 10L);

Hibernate.initialize(reference);

System.out.println(Hibernate.isInitialized(reference)); // true
```

If code only needs to read ordinary attributes, calling initialize/unproxy beforehand is usually unnecessary:

```java
String name = reference.getName();
```

Method calls can trigger lazy initialization on their own. Use explicit APIs when you want to **make data-loading boundaries explicit** or genuinely need the implementation/type.

## 9. Unproxy Requires an Appropriate Persistence Context

An uninitialized proxy usually depends on the `Session` in which it was created.

```java
Department reference;

try (EntityManager em = emf.createEntityManager()) {
    reference = em.getReference(Department.class, 10L);
}

// EntityManager is closed.
Department actual = Hibernate.unproxy(reference);
```

If the proxy is uninitialized and the session is closed, Hibernate no longer has a context to load state. The operation can throw `LazyInitializationException`.

### 9.1. Unproxy Before Closing the Session

```java
Department actual;

try (EntityManager em = emf.createEntityManager()) {
    Department reference = em.getReference(Department.class, 10L);

    actual = Hibernate.unproxy(reference);

    // Already-initialized scalar state can be read.
    System.out.println(actual.getName());
}
```

After `EntityManager` closes, `actual` becomes detached. Uninitialized lazy associations may still be inaccessible.

### 9.2. Unproxy Does Not Open a New Session

Calling:

```java
Hibernate.unproxy(detachedProxy);
```

does not automatically locate an `EntityManagerFactory`, open a connection, and load data. The API uses the lazy initializer/session attached to the proxy. If the context is no longer available, reload the entity in a new context by ID.

### 9.3. Should You Keep a Proxy After the Session Closes?

You can keep a detached proxy if you only use its existing identifier and do not access state requiring lazy initialization. However, passing proxies to web/serialization layers easily causes errors or inadvertently triggers lazy loads.

A cleaner workflow:

1. Open transaction/context.
2. Load data needed for the use case.
3. Unproxy if a library genuinely requires the implementation.
4. Map to a DTO inside the context.
5. Return the DTO outward.
6. Close the context.

Do not use unproxy as a general fix for `LazyInitializationException`; determine which data needs loading and in which layer.

## 10. Determining Types with Entity Inheritance

In an inheritance hierarchy, the declared entity type and concrete subtype can differ.

Example:

```java
@Entity
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
@DiscriminatorColumn(name = "payment_type")
public abstract class PaymentMethod {

    @Id
    private Long id;

    private BigDecimal amount;
}
```

```java
@Entity
@DiscriminatorValue("CARD")
public class CardPayment extends PaymentMethod {
    private String lastFourDigits;
}
```

```java
@Entity
@DiscriminatorValue("BANK")
public class BankPayment extends PaymentMethod {
    private String bankAccount;
}
```

An association may declare:

```java
@ManyToOne(fetch = FetchType.LAZY)
private PaymentMethod paymentMethod;
```

The application only knows the declared type `PaymentMethod`, while the real object may be `CardPayment` or `BankPayment`.

### 10.1. `instanceof` and Proxy Subclasses

If the proxy subclass is compatible with the base entity, checking:

```java
if (paymentMethod instanceof PaymentMethod) {
    // true for a proxy representing PaymentMethod.
}
```

usually still works.

For a subtype:

```java
if (paymentMethod instanceof CardPayment) {
    // May depend on the concrete subtype proxy Hibernate generated.
}
```

In polymorphic associations, the real subtype may not yet be determined if the proxy was created purely for the declared/root type. When business branches depend on the concrete subtype, use an appropriate type-resolution API and accept loading if needed.

### 10.2. `getClass()` Is Not a Safe Subtype Check

```java
if (paymentMethod.getClass() == CardPayment.class) {
    // May be false if the runtime class is a proxy subclass.
}
```

With Hibernate, if the concrete class is needed:

```java
Class<?> concreteType = Hibernate.getClass(paymentMethod);
```

or use `getClassLazy()` if the version supports it and can resolve without initializing.

### 10.3. Do Not Arbitrarily Replace Inheritance with `instanceof`

If business logic only needs shared behavior, declare the method on the base class/interface:

```java
abstract class PaymentMethod {
    public abstract PaymentSummary toSummary();
}
```

Instead of repeatedly checking subtypes and casting:

```java
if (payment instanceof CardPayment) {
    ...
} else if (payment instanceof BankPayment) {
    ...
}
```

Proxy subclasses typically delegate methods to the implementation. Designing domain polymorphism makes code less coupled to runtime proxy details.

## 11. When Is Unproxying Genuinely Needed?

Valid scenarios can include:

### 11.1. External Library Requires the Exact Class

An older reflection/serialization library checks strictly:

```java
object.getClass() == Department.class
```

and does not support proxy subclasses. Unproxying inside the persistence context can then help pass the implementation.

However, if the library only needs data, a DTO is usually a more stable boundary than an entity/proxy.

### 11.2. Reflection or Annotation Lookup on the Concrete Class

An internal framework may read annotations on the entity class:

```java
Class<?> type = Hibernate.getClass(entity);
SomeAnnotation annotation =
    type.getAnnotation(SomeAnnotation.class);
```

If annotation/metadata lookup does not need the object implementation, only the class is needed. Avoid unproxying the whole object when `getClassLazy()` or mapping metadata suffices.

### 11.3. Calling a Method Present Only on a Subtype

If code holds a base reference but needs a specific API:

```java
Object actual = Hibernate.unproxy(paymentMethod);

if (actual instanceof CardPayment cardPayment) {
    cardPayment.authorizeWithToken(token);
}
```

Ensure the proxy is initialized in a valid context. Yet if this is frequent domain logic, revisit polymorphic methods or service dispatch so you do not have to unproxy at every call site.

### 11.4. Adapter for Legacy Code

An adapter can unwrap entities at the boundary with a legacy library, preventing proxies/entities from leaking into other layers. This isolates Hibernate-specific APIs to a single controllable location.

## 12. When Should You Not Unproxy?

No need to unproxy just to read a scalar property:

```java
String name = department.getName();
```

Hibernate can initialize the proxy itself when needed.

No need to unproxy to get the identifier when standard APIs or proxy metadata suffice:

```java
Long id = department.getId();
```

Do not unproxy just to call `toString()`, log, or serialize entities. Those methods can traverse lazy associations, causing N+1 or errors when the session closes.

Do not unproxy every association inside a loop:

```java
for (Employee employee : employees) {
    Department department =
        Hibernate.unproxy(employee.getDepartment());

    System.out.println(department.getName());
}
```

If each proxy is loaded individually, this can still be N+1. `@BatchSize`, fetch join, entity graph, or DTO queries may be better suited.

Do not unproxy just to compare two entities. Design proxy-aware `equals()`/`hashCode()`; do not load entire entities just to compare IDs.

## 13. Getting the Identifier Without Unproxying

In Jakarta Persistence, there is a standard API:

```java
import jakarta.persistence.PersistenceUnitUtil;

PersistenceUnitUtil util =
    emf.getPersistenceUnitUtil();

Object identifier = util.getIdentifier(entity);
```

This API is useful when code needs the identifier without depending directly on Hibernate.

With a Hibernate proxy, the identifier is usually already present in the lazy initializer. It can be accessed via the Hibernate SPI:

```java
import org.hibernate.proxy.HibernateProxy;

if (entity instanceof HibernateProxy proxy) {
    Object id = proxy.getHibernateLazyInitializer().getIdentifier();
}
```

This is a Hibernate-specific/low-level API. Use it only with clear justification and verify against your version.

Do not access ID fields by reflection or cast proxy subclasses to obtain IDs. Dedicated identifier accessors/APIs keep code clear and less coupled to generated proxy details.

### 13.1. An Identifier Is Not the Concrete Class

Knowing ID `10` does not tell you whether the entity is `CardPayment` or `BankPayment`. If you need the type, use an appropriate metadata/type API or load the entity when the concrete type is unknown.

### 13.2. Do Not Confuse Identifiers with Existence Checks

A proxy can hold an identifier even if the database row does not exist. Successfully reading the ID does not prove the entity has a valid row. To check existence, use `find()` or an appropriate query/constraint.

## 14. `PersistenceUnitUtil.isLoaded()` and `Hibernate.isInitialized()`

Jakarta Persistence provides:

```java
boolean loaded =
    emf.getPersistenceUnitUtil().isLoaded(entity);
```

and:

```java
boolean departmentLoaded =
    emf.getPersistenceUnitUtil().isLoaded(entity, "department");
```

Hibernate provides:

```java
boolean initialized = Hibernate.isInitialized(entity);
```

and:

```java
boolean employeesInitialized =
    Hibernate.isInitialized(department.getEmployees());
```

The two API groups have similar goals yet different scopes:

- `PersistenceUnitUtil.isLoaded()` is the standard API for checking load state by entity/attribute.
- `Hibernate.isInitialized()` is the Hibernate API applicable to proxies and persistent collections.
- `isLoaded()` does not unwrap the object.
- `isInitialized()` does not return the entity class.
- Checking load state does not load data itself.

Example:

```java
Department reference = em.getReference(Department.class, 10L);

System.out.println(Hibernate.isInitialized(reference));
// May be false.

System.out.println(Hibernate.isInitialized(
    reference.getEmployees()
));
// Obtaining the collection reference may not initialize the collection;
// accessing size/iterate may trigger loading.
```

Do not call getters with initialization side effects just to pass objects into `isLoaded()` if the goal is observing initial state. Hold the reference/attribute separately and check with the appropriate API.

## 15. Proxies and Bytecode Enhancement Are Not the Same

Hibernate can support lazy loading via **subclass proxies** or **bytecode enhancement**.

### 15.1. Subclass Proxy

A proxy is a generated Java class, typically extending the entity class and overriding interceptable methods:

```text
Department
    ↑
Department$HibernateProxy$...
```

Characteristics:

- `getClass()` can return the proxy subclass.
- `instanceof Department` usually remains true.
- The lazy initializer holds the identifier and session reference.
- Calling a method needing state can initialize the proxy.
- `final` classes/methods can restrict subclass proxying/interception.

### 15.2. Bytecode-Enhanced Entity

With bytecode enhancement, Hibernate can add interception directly into the entity class to support lazy attribute loading or lazy state:

```text
Department instance
  ├─ runtime class: Department
  └─ enhanced interception state
```

In this case, the runtime class may still be `Department.class`; there is not necessarily a subclass proxy to unproxy.

`Hibernate.unproxy(entity)` on an object that is not a Hibernate proxy returns that object. That **does not mean all lazy attributes inside are initialized**.

### 15.3. Do Not Use `getClass()` to Detect All Forms of Lazy Loading

```java
entity.getClass() == Department.class
```

does not prove the entity is fully loaded. A bytecode-enhanced entity can hold lazy attributes even when its runtime class is the entity class itself.

To know whether an attribute is loaded, use `PersistenceUnitUtil.isLoaded(entity, "attribute")` or the corresponding Hibernate API.

## 16. Impact of `final` and Method Interception

Subclass proxies need to generate a subclass of the entity. Therefore, a `final` entity class cannot be subclassed by the usual proxy mechanism; `final` methods cannot be overridden to intercept that way either.

This does not mean no `final` entity can ever lazy-load in any configuration. Bytecode enhancement uses a different mechanism and details depend on Hibernate version/build.

Principles:

- Do not mark entity classes `final` if a subclass proxy architecture requires inheritance.
- Avoid `final` on methods needing interception when using subclass proxies.
- If the project uses enhancement, check build plugin/agent configuration and test lazy attributes in practice.
- Do not add `final` just trying to make an entity "immutable" without understanding how the persistence provider needs to intercept.

## 17. `unproxy()` and equals/hashCode

A common bug is comparing:

```java
if (a.getClass() != b.getClass()) {
    return false;
}
```

If `a` is the real entity and `b` is a proxy subclass of the same entity, their two runtime classes can differ.

Do not unproxy both just to fix equality, because doing so can initialize entities and emit SQL inside `HashSet.contains()` or `Map.get()`—a place with very unpredictable cost.

With Hibernate, you can obtain the persistent class for a proxy via the lazy initializer:

```java
import org.hibernate.proxy.HibernateProxy;

static Class<?> persistentClass(Object entity) {
    if (entity instanceof HibernateProxy proxy) {
        return proxy.getHibernateLazyInitializer()
                    .getPersistentClass();
    }
    return entity.getClass();
}
```

This helper retrieves the **mapped class for which the proxy was created** without calling business data getters. In polymorphic inheritance hierarchies, this is not necessarily the final concrete subtype if the proxy does not yet know the subtype; distinguish the declared/mapped proxy type from the actual concrete type.

An ID-based `equals()` also needs to handle:

- Two transient entities with null IDs must not automatically be considered equal.
- The ID must remain stable after the entity is placed into a `HashSet`/`HashMap`.
- Entity types must be compared under a policy consistent with inheritance.
- Do not traverse lazy associations or mutable collections in equality.
- Both directions `entity.equals(proxy)` and `proxy.equals(entity)` must satisfy the Java contract.

If you only need to check the real subtype for a use case, do so at the service boundary inside a transaction; do not let `equals()` initialize proxies on its own.

## 18. Unproxy in DTO Mapping and Serialization

Entities/proxies are objects belonging to the persistence layer. Returning them directly to JSON can lead to:

- Serializers invoking lazy getters and emitting unexpected SQL.
- Bidirectional loops `Department.employees[*].department`.
- `LazyInitializationException` after the session closes.
- Runtime proxy classes or Hibernate metadata leaking into JSON.
- N+1 when the serializer accesses multiple associations.

Unproxy does not fully solve these problems:

```java
Department actual = Hibernate.unproxy(department);
return objectMapper.writeValueAsString(actual);
```

If `actual.getEmployees()` is uninitialized, the serializer can still trigger lazy loading or fail.

A cleaner approach is mapping to DTOs inside the transaction:

```java
public record DepartmentDto(
    Long id,
    String name,
    List<String> employeeNames
) {}

@Transactional(readOnly = true)
public DepartmentDto getDepartment(long id) {
    Department department = repository.findById(id)
        .orElseThrow();

    List<String> employeeNames = department.getEmployees()
        .stream()
        .map(Employee::getFullName)
        .toList();

    return new DepartmentDto(
        department.getId(),
        department.getName(),
        employeeNames
    );
}
```

This snippet intentionally accesses the collection inside the transaction; an appropriate fetch plan is needed if the list is large. DTOs decouple the API contract from proxies and Hibernate lifecycle.

## 19. Unproxy and N+1 SELECTs

Suppose there are 100 employees, each referencing a lazy department:

```java
for (Employee employee : employees) {
    Department department =
        Hibernate.unproxy(employee.getDepartment());

    System.out.println(department.getName());
}
```

If each department proxy is uninitialized and batch fetching is not configured, the loop can emit many SELECTs.

Unproxy is **not a batch operation**. It processes each passed object individually. To reduce N+1, consider:

```java
@BatchSize(size = 16)
@Entity
public class Department {
    // ...
}
```

or:

- `JOIN FETCH` when the use case always needs the association.
- Entity Graph for per-query fetch plans.
- DTO projection when only a few columns are needed.
- `FetchMode.SUBSELECT` for suitable collection roles.
- Batch fetching for groups of lazy proxies/collections.

Choose a strategy based on needed data and pagination; do not unproxy en masse assuming Hibernate automatically batches SQL.

## 20. Using Hibernate SPI `LazyInitializer` When Truly Needed

If low-level information about a proxy is needed, Hibernate provides:

```java
if (entity instanceof HibernateProxy proxy) {
    var initializer = proxy.getHibernateLazyInitializer();

    Class<?> mappedType = initializer.getPersistentClass();
    Object id = initializer.getIdentifier();
    boolean uninitialized = initializer.isUninitialized();
}
```

Exact methods may vary across Hibernate versions; this API is tied to the proxy SPI, not portable Jakarta Persistence.

`LazyInitializer` is useful for framework integration or diagnostic code needing to read the identifier/mapped class/proxy state without calling business getters.

Do not scatter `HibernateProxy` checks throughout the domain model. Encapsulate them inside a utility or adapter at the persistence boundary so business code does not depend on implementation details.

### 20.1. Do Not Retrieve the Implementation Directly If Only Metadata Is Needed

If you only need:

- ID: use `PersistenceUnitUtil.getIdentifier()` or the proxy initializer when Hibernate-specific is needed.
- Load state: use `PersistenceUnitUtil.isLoaded()`/`Hibernate.isInitialized()`.
- Mapped class: use appropriate metadata/type APIs.
- Concrete implementation: use `Hibernate.unproxy()` in a valid context.

Each goal has a narrower API. Choosing the right API avoids inadvertently initializing entities.

## 21. Choosing an API by Scenario

| Need | Usually appropriate choice | SQL side effects to note |
| --- | --- | --- |
| Read scalar property | Call getter inside session | May initialize proxy |
| Obtain identifier | `getId()` or `PersistenceUnitUtil.getIdentifier()` | Usually no need to load full state; verify provider/mapping |
| Check if proxy is initialized | `Hibernate.isInitialized()` | Does not initialize just to check |
| Check if attribute is loaded | `PersistenceUnitUtil.isLoaded(entity, name)` | State-checking API |
| Obtain exact mapped/concrete class | `Hibernate.getClass()` | May initialize |
| Try obtaining class without initializing | `Hibernate.getClassLazy()` | May initialize if unresolvable |
| Retrieve real implementation | `Hibernate.unproxy()` | Initializes proxy if needed |
| Proactively initialize while keeping reference | `Hibernate.initialize()` | May emit SELECT |
| Prepare data for REST/API | DTO projection/mapping | Controlled fetch plan |
| Compare entity/proxy | Proxy-aware equality | Avoid unproxying in equals/hashCode |
| Pass data across session boundary | DTO or ID then reload | Do not pass uninitialized proxies |

## 22. Combined Example: Checking Class and Retrieving Implementation

```java
import org.hibernate.Hibernate;

import jakarta.persistence.EntityManager;

try (EntityManager em = emf.createEntityManager()) {
    Department reference = em.getReference(Department.class, 10L);

    boolean initializedBefore = Hibernate.isInitialized(reference);

    Class<?> runtimeClass = reference.getClass();
    Class<?> entityClass = Hibernate.getClass(reference);

    Department actual = Hibernate.unproxy(
        reference,
        Department.class
    );

    boolean initializedAfter = Hibernate.isInitialized(actual);

    System.out.println("initialized before = " + initializedBefore);
    System.out.println("runtime class = " + runtimeClass.getName());
    System.out.println("entity class = " + entityClass.getName());
    System.out.println("actual class = " + actual.getClass().getName());
    System.out.println("initialized after = " + initializedAfter);
}
```

This is an observational example, not an assertion that every line has identical SQL behavior:

- `getReference()` can return an uninitialized proxy.
- Java's `getClass()` only returns the runtime class and does not itself request loading state.
- `Hibernate.getClass()` can initialize the proxy to determine the class.
- `unproxy()` retrieves the implementation and can reuse the state initialized in the preceding step.
- If `getClass()` or `unproxy()` already initialized the proxy, the subsequent line emits no extra SELECT for the same entity.

If the goal is solely retrieving the implementation, calling both `Hibernate.getClass()` and `unproxy()` may be unnecessary; this example intentionally demonstrates each API to observe the differences.

## 23. Testing Proxies and Unproxy

Integration tests with real Hibernate are needed, because unit tests instantiating `new Department(...)` do not create Hibernate proxies.

Assume the fixture has an `EntityManagerFactory emf`, a `departments` table, and a row with ID `10`.

### 23.1. Testing `getReference()` and Unproxy in an Open Session

```java
import jakarta.persistence.EntityManager;
import org.hibernate.Hibernate;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class UnproxyIntegrationTest {

    private final EntityManagerFactory emf;

    UnproxyIntegrationTest(EntityManagerFactory emf) {
        this.emf = emf;
    }

    @Test
    void unproxyReturnsImplementationForDepartmentReference() {
        try (EntityManager em = emf.createEntityManager()) {
            Department reference =
                em.getReference(Department.class, 10L);

            Department actual =
                Hibernate.unproxy(reference, Department.class);

            assertNotNull(actual);
            assertEquals(10L, actual.getId());
            assertTrue(Hibernate.isInitialized(actual));
            assertEquals("Department", Hibernate.getClass(actual).getSimpleName());
        }
    }
}
```

This is an illustrative test body; configure a JUnit fixture to create/provide `EntityManagerFactory`, seed data, and close the factory. JUnit 5 does not automatically inject `EntityManagerFactory` in constructors without an appropriate extension.

Asserting the class name `"Department"` only fits fixtures for entities without subtypes. With inheritance, assert according to your actual concrete/mapped type policy.

### 23.2. Testing That Proxy Runtime Class Can Differ from Entity Class

```java
try (EntityManager em = emf.createEntityManager()) {
    Department reference =
        em.getReference(Department.class, 10L);

    Class<?> runtimeType = reference.getClass();
    Class<?> mappedType = Hibernate.getClass(reference);

    assertNotEquals(Department.class, runtimeType);
    assertEquals(Department.class, mappedType);
}
```

Do not treat this test as a guarantee that every configuration creates subclass proxies. Bytecode enhancement or an entity already present in the persistence context can cause `getReference()` to return a different representation. Verify the proxy is truly uninitialized before asserting a different runtime class.

### 23.3. Testing Detached Uninitialized Proxy

A scenario:

```java
Department reference;

try (EntityManager em = emf.createEntityManager()) {
    reference = em.getReference(Department.class, 10L);
}

// If reference is still uninitialized, unproxy may fail because the session is closed.
```

Do not assert one exact exception across every enhancement/provider configuration. The test should verify the precondition `!Hibernate.isInitialized(reference)` before checking detached behavior, and run against your exact Hibernate version/fixture.

### 23.4. Testing That Lazy Associations Remain Uninitialized After Unproxy

```java
Department reference = em.getReference(Department.class, 10L);
Department actual = Hibernate.unproxy(reference);

assertTrue(Hibernate.isInitialized(actual));

// If employees is LAZY and has not been accessed:
assertFalse(Hibernate.isInitialized(actual.getEmployees()));
```

To keep the test from triggering collection loading when calling the getter, retrieve the reference and check load state immediately; calling `getEmployees()` usually returns the persistent collection wrapper without necessarily initializing it. Confirm via Hibernate Statistics/SQL logging if the test depends on exact behavior.

## 24. Common Mistakes

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `entity.getClass() == Entity.class` returns false | Object is a proxy subclass | Use `Hibernate.getClass()` or `getClassLazy()` as appropriate |
| `unproxy()` throws `LazyInitializationException` | Proxy uninitialized, session closed | Unproxy/load inside an open context or reload by ID |
| Unproxy causes a SELECT | Proxy must initialize to get implementation | Accept the side effect explicitly or avoid needing implementation |
| Accessing collection fails even after unproxy | Association is still lazy; unproxy does not load graph | Fetch collection/DTO inside transaction |
| `getClassLazy()` still emits SQL | Concrete subtype unknown without reading DB | Design type dispatch or accept load |
| `instanceof BaseEntity` true yet `getClass()` differs | Proxy subclass is still a subtype of base | Use persistent type API when comparing exact classes |
| Enhanced entity has standard runtime class yet field still lazy | Enhancement intercepts attributes instead of subclass proxy | Use load-state APIs; do not rely on `getClass()` |
| Serializing entity causes N+1 | Serializer invokes lazy getters | Map to DTOs with explicit fetch plan |
| `equals()` emits SQL | Equality calls getters/`Hibernate.getClass()`/unproxy improperly | Use proxy-aware ID/type metadata; do not load graph |
| Unproxying every element is still slow | Each proxy initializes separately, causing N+1 | Batch fetching/fetch join/entity graph/DTO |
| `getReference()` does not report missing entity | Proxy is uninitialized | Use `find()` if existence check is needed |
| `HibernateProxy` cast fails | Object is not a subclass proxy or uses enhancement | Use general `Hibernate`/JPA APIs; inspect actual representation |

## 25. Misconceptions to Avoid

**"A proxy is a different entity."** No. A proxy represents the persistent identity of the mapped entity.

**"`getClass()` always returns the entity class."** No. With subclass proxies, it can return the generated proxy class.

**"`Hibernate.getClass()` never queries the database."** No. It can initialize the proxy to determine the real class.

**"`getClassLazy()` guarantees zero initialization."** No. It tries to avoid initialization when possible; unknown polymorphic types may require loading.

**"Unproxy just strips a wrapper without SQL."** No. Retrieving the implementation can require initializing the proxy and emitting a SELECT.

**"After unproxy, all relationships are loaded."** No. Lazy associations/collections and lazy basic attributes can still be uninitialized.

**"`Hibernate.initialize()` returns the real entity."** No. The API returns `void`; it requests initializing the passed object.

**"Unproxy solves `LazyInitializationException` after the session closes."** No. If the proxy needs loading while the context is closed, unproxy cannot load data either.

**"Having an identifier means the database row exists."** No. A proxy can hold an ID without checking the row yet.

**"A bytecode-enhanced entity always has a different runtime class."** No. Enhancement can keep the entity class unchanged and intercept field/property access.

**"Just unproxy before JSON serialization."** No. Inner associations can still be lazy; DTOs are a more stable API boundary.

**"Unproxy inside `equals()` is safe."** No. It can emit SQL while hash collections operate, causing N+1 or detached-proxy errors.

## 26. Decision Workflow When Needing to Work with the Real Entity

Before using an unproxy/type API, clarify the goal:

**Step 1 — Only need the ID?**

Use the identifier getter or `PersistenceUnitUtil.getIdentifier()`. Do not load the implementation unnecessarily.

**Step 2 — Only need to know if the object is loaded?**

Use `PersistenceUnitUtil.isLoaded()` or `Hibernate.isInitialized()`. This is a state check, not unproxying.

**Step 3 — Only need the mapped/concrete class?**

Consider `Hibernate.getClassLazy()` if your version supports it and avoiding initialization matters. Use `Hibernate.getClass()` when the exact type is needed and loading is acceptable.

**Step 4 — Need to call an implementation-specific API?**

Use `Hibernate.unproxy()` inside an open persistence context. If possible, design polymorphic methods on the base type to avoid casting.

**Step 5 — Need data for an API or serialization?**

Map to a DTO inside a transaction with an explicit fetch plan. Do not return proxies to the web layer.

**Step 6 — Working with a batch of proxies?**

Do not unproxy object-by-object in a loop without measuring. Consider batch fetching, fetch join, entity graph, or projection.

**Step 7 — Inheritance/polymorphic associations involved?**

Distinguish declared type, mapped proxy class, and concrete subtype. Verify behavior on your exact strategy and Hibernate version.

## 27. Official References

- [Hibernate ORM User Guide — Proxy fetching](https://docs.hibernate.org/stable/orm/userguide/html_single/#fetching-proxies): lazy proxies, proxy initialization, and fetching behavior.
- [Hibernate ORM Javadoc — `Hibernate`](https://docs.hibernate.org/stable/orm/javadocs/org/hibernate/Hibernate.html): `getClass`, `getClassLazy`, `unproxy`, `initialize`, `isInitialized`, and load-state helpers.
- [Hibernate ORM Javadoc — `HibernateProxy`](https://docs.hibernate.org/stable/orm/javadocs/org/hibernate/proxy/HibernateProxy.html): API for identifying proxies and retrieving the lazy initializer.
- [Hibernate ORM Javadoc — `LazyInitializer`](https://docs.hibernate.org/stable/orm/javadocs/org/hibernate/proxy/LazyInitializer.html): identifier, persistent class, implementation, and initialization state of a proxy.
- [Hibernate ORM User Guide — Bytecode enhancement](https://docs.hibernate.org/stable/orm/userguide/html_single/# Bytecode-enhancement): lazy attribute loading and enhancement characteristics; anchor paths may vary by documentation version.
- [Jakarta Persistence 3.2 — `PersistenceUnitUtil`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/persistenceunitutil.html): standard-level identifier and load-state utilities.
- [Jakarta Persistence 3.2 — `EntityManager.getReference`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/entitymanager.html): semantics of referencing an entity by primary key.
- [Hibernate ORM User Guide — Fetching](https://docs.hibernate.org/stable/orm/userguide/html_single/#fetching): lazy/eager, batch fetching, join fetching, and N+1.

Hibernate-specific methods may differ between Hibernate 5, 6, and 7. In particular, check the presence/semantics of `getClassLazy()` in your exact version's Javadoc. Jakarta Persistence APIs like `PersistenceUnitUtil` are more portable, though they do not provide all of Hibernate's unproxying capabilities.

## Conclusion

A proxy is a lazy representation of an entity, so **the runtime class is not necessarily the mapped entity class**. `Object.getClass()` can return a proxy subclass; `Hibernate.getClass()` determines the class behind the proxy but can initialize; `Hibernate.getClassLazy()` tries to obtain the type without initializing when possible; and `Hibernate.unproxy()` returns the real implementation and can emit a SELECT if the proxy has not been loaded yet.

Only unproxy when code genuinely needs the implementation, and perform it within an appropriate persistence context. Unproxy does not detach, commit, load the entire association graph, or magically fix N+1 or out-of-session `LazyInitializationException`. For identifiers, load state, type metadata, and DTO mapping, use the narrower corresponding APIs. When inheritance or bytecode enhancement is involved, test on your exact Hibernate version to distinguish **runtime proxy class, mapped type, and concrete entity type** before writing type-dependent logic.
