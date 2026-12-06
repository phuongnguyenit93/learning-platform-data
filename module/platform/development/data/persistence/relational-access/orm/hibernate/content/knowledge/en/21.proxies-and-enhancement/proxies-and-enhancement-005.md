# Distinguishing Entity Proxies from Collection Wrappers in Hibernate

## 1. Why Distinguish These Two Types of Objects?

Hibernate supports on-demand data loading (*lazy loading*). When an entity or association does not need to be read immediately, Hibernate can place a placeholder object into the Java object graph. This placeholder holds enough information for Hibernate to load the data when the application actually accesses it.

Two common mechanisms look fairly similar externally yet serve different roles:

- **Entity proxy** represents *a specific entity*, typically one referenced via a single-valued relationship such as `@ManyToOne` or `@OneToOne`. A proxy can hold the identifier without having loaded the entity's full state yet.
- **Collection wrapper** represents *a collection-valued association* such as `@OneToMany` or `@ManyToMany`. The wrapper wraps a Java collection, holds owner/role information, and tracks initialization as well as adding, removing, and modifying elements.

Example where a Department has many Employees:

```java
Department department = em.find(Department.class, 10L);

Employee employee = ...;

// Single-valued relationship: employee's department may be an entity proxy.
Department referencedDepartment = employee.getDepartment();

// Multi-valued relationship: department's employees may be a collection wrapper.
List<Employee> employees = department.getEmployees();
```

In this example, `referencedDepartment` can be a proxy representing **one Department**; `employees` can be a wrapper representing **the Department's set of Employees**. Both may be uninitialized, yet they are not the same kind of object and do not carry the same responsibilities.

Key point: **an entity proxy is not a collection wrapper**, and a collection wrapper is not an entity proxy containing multiple entities. A collection wrapper can contain many entity proxies; both mechanisms can appear simultaneously in the same object graph.

## 2. Domain Example Used in This Lesson

Suppose a system manages departments and employees:

```mermaid
erDiagram
    DEPARTMENT ||--o{ EMPLOYEE : has
    DEPARTMENT {
        bigint id PK
        varchar name
    }
    EMPLOYEE {
        bigint id PK
        varchar full_name
        bigint department_id FK
    }
```

Bidirectional mapping:

```java
package com.example.company;

import java.util.ArrayList;
import java.util.List;

import jakarta.persistence.CascadeType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.OneToMany;
import jakarta.persistence.Table;

@Entity
@Table(name = "departments")
public class Department {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String name;

    @OneToMany(
        mappedBy = "department",
        fetch = FetchType.LAZY,
        cascade = CascadeType.PERSIST
    )
    private List<Employee> employees = new ArrayList<>();

    protected Department() {
    }

    public Department(String name) {
        this.name = name;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public List<Employee> getEmployees() {
        return employees;
    }

    public void addEmployee(Employee employee) {
        employees.add(employee);
        employee.assignDepartment(this);
    }
}
```

Employee entity:

```java
package com.example.company;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

@Entity
@Table(name = "employees")
public class Employee {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "full_name", nullable = false)
    private String fullName;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "department_id", nullable = false)
    private Department department;

    protected Employee() {
    }

    public Employee(String fullName) {
        this.fullName = fullName;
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

    void assignDepartment(Department department) {
        this.department = department;
    }
}
```

In the mapping:

- `Employee.department` is a single-valued association referencing one Department.
- `Department.employees` is a multi-valued association referencing a list of Employees.
- `Employee.department` is the owning side of the relationship because it holds the `department_id` FK.
- `Department.employees` uses `mappedBy = "department"` to point to the owning side.

This is an illustrative example. A real application needs validation, appropriate equality/hash code, cascade rules, and association helpers aligned with the domain lifecycle.

## 3. What Is an Entity Proxy?

### 3.1. A Proxy Represents One Entity

When an entity references another entity through a lazy relationship, Hibernate can return a **proxy** in place of a fully loaded entity. The proxy represents an entity with a specific identifier, while the rest of its state may not yet have been read from the database.

Example:

```java
Employee employee = em.find(Employee.class, employeeId);

Department department = employee.getDepartment();
```

If `department` is a lazy association and uninitialized, Hibernate can assign a Department proxy to the field. The application still works through the `Department` type:

```java
Long departmentId = department.getId();
String departmentName = department.getName();
```

In typical proxy mappings, reading the identifier usually does not require loading full state. When calling a getter needing data such as `getName()`, the proxy can ask Hibernate to load the real Department from the database.

### 3.2. A Proxy Is Usually a Subclass of the Entity

In the traditional subclass proxy mechanism, Hibernate generates a runtime class extending the entity class and implements proxy/interception behavior. Conceptual example:

```text
Department
    ^
    |
Hibernate-generated proxy subclass
    |
    +-- holds identifier
    +-- knows related Session/initializer
    +-- intercepts method calls needing state
```

The runtime class name can be dynamically generated and differ from the entity class name. Do not rely on the proxy class name or direct `getClass()` comparison to determine business identity.

Hibernate 6 uses Byte Buddy for its default proxy mechanism in common configurations. This is an implementation detail, not something the application should depend on in business logic.

### 3.3. An Uninitialized Proxy Can Still Know Its ID

Example:

```java
Department department =
        em.getReference(Department.class, 10L);

Long id = department.getId();
```

Hibernate can return a reference/proxy without executing a SELECT immediately upon `getReference`. With a typical proxy, the identifier can be read without initializing state.

However, do not infer that the record definitely exists merely because a reference was returned. `getReference` can defer existence verification until initialization or related operations are needed. Exact behavior also depends on provider, mapping, and API.

### 3.4. Accessing Attributes Causes the Proxy to Initialize

```java
Department department =
        em.getReference(Department.class, 10L);

System.out.println(department.getId());
// Usually no SELECT needed to obtain the identifier.

System.out.println(department.getName());
// May trigger a SELECT to load Department state.
```

Illustrative SQL:

```sql
SELECT d.id, d.name
FROM departments d
WHERE d.id = ?;
```

After successful initialization, the proxy continues to represent the same entity identity; Hibernate can keep the loaded state in the persistence context.

Not every method call is guaranteed to trigger loading the same way. Methods that may be handled specially include identifier accessors, overridden methods, final methods, or methods the proxy cannot intercept under the active mechanism. Understand your mapping and verify runtime behavior rather than treating a proxy as a completely transparent plain Java object.

## 4. What Is a Collection Wrapper?

### 4.1. A Wrapper Surrounds a Java Collection

For multi-valued relationships, Hibernate typically replaces the initial collection with an implementation capable of tracking persistence state. Common implementation names include:

- `PersistentBag` for certain bag-style `List` mappings.
- `PersistentList` for lists with corresponding ordering semantics.
- `PersistentSet` for `Set`.
- `PersistentMap` for `Map`.

These are Hibernate implementation names, not API types the application should use directly. Applications typically declare Java interfaces such as `List`, `Set`, or `Map`:

```java
@OneToMany(mappedBy = "department", fetch = FetchType.LAZY)
private List<Employee> employees = new ArrayList<>();
```

When the entity is hydrated, Hibernate can replace the regular collection with the corresponding wrapper. The wrapper holds information such as collection role, owner key, initialized state, and data needed for collection dirty checking.

### 4.2. The Wrapper Represents the Entire Association

When Department is loaded, Hibernate may know the Department ID and name without having loaded the Employee list yet. Instead of running a SELECT immediately, it attaches a wrapper to `employees`.

```text
Department entity
  id = 10
  name = "Engineering"
  employees = PersistentBag (uninitialized)
                  |
                  +-- owner: Department#10
                  +-- role: Department.employees
                  +-- does not yet hold loaded collection state
```

The wrapper does not represent a single specific Employee. It represents **the collection of Employees belonging to Department#10**.

When the application iterates the collection or performs an operation needing full data, the wrapper can initialize:

```java
Department department = em.find(Department.class, 10L);

List<Employee> employees = department.getEmployees();
// Retrieves wrapper; not necessarily a SELECT yet.

for (Employee employee : employees) {
    System.out.println(employee.getFullName());
    // Accesses element after the collection is initialized.
}
```

Illustrative SQL when the collection initializes:

```sql
SELECT e.id, e.full_name, e.department_id
FROM employees e
WHERE e.department_id = ?;
```

After initialization, the wrapper holds Java elements representing the loaded Employees. Each element may be a full entity or contain further associations as proxies/lazy references.

### 4.3. A Wrapper Has No Primary Key of Its Own

A collection wrapper is not an independent database row and has no entity identifier of its own. It is typically associated with:

- **Owner:** the entity holding the collection, e.g., Department#10.
- **Role:** the association name, e.g., `Department.employees`.
- **Key:** the owner key value used to query related elements.
- **Collection state:** current elements, initialization state, and information supporting dirty checking.

Employee rows have their own primary keys. The collection wrapper only manages the association between Department and the set of Employees.

With `@ManyToMany`, the wrapper manages the collection of related entities and Hibernate must also interact with the join table. Even then, the wrapper is neither a join table nor an automatic entity.

## 5. Both Mechanisms Can Appear Together

An initialized collection wrapper does not mean every association inside it is already initialized.

Suppose Department has a list of Employees, and each Employee in turn has a lazy Department association:

```java
Department department = em.find(Department.class, 10L);

List<Employee> employees = department.getEmployees();

for (Employee employee : employees) {
    Department ref = employee.getDepartment();
    System.out.println(ref.getId());
}
```

After loading the collection:

- `department.getEmployees()` may be an initialized collection wrapper.
- Employees in the collection already have the state retrieved by the SELECT.
- `employee.getDepartment()` may be a proxy representing Department.
- If Department#10 is already in the persistence context, Hibernate can reuse the same managed identity instead of re-SELECTing.
- If code accesses another unloaded Department, that proxy can emit a SELECT.

Diagram:

```mermaid
flowchart TD
    D["Department entity #10"]
    W["Collection wrapper: employees"]
    E1["Employee entity #101"]
    E2["Employee entity #102"]
    P1["Department proxy/reference"]
    P2["Department proxy/reference"]

    D --> W
    W --> E1
    W --> E2
    E1 --> P1
    E2 --> P2
```

A collection can be initialized while each element's associations remain lazy. Likewise, an entity proxy can be initialized while that entity's collections remain uninitialized wrappers.

**Initialization state is per object/association**, not a single flag for the entire graph.

## 6. Direct Comparison Between Entity Proxies and Collection Wrappers

| Criterion | Entity proxy | Collection wrapper |
|---|---|---|
| Represents | A specific entity | A collection-valued association |
| Example | `Department` referenced by Employee | `Department.employees` |
| External Java type | Usually appears as the entity class or proxy subclass | Usually appears as `List`/`Set`/`Map` |
| Identifier | Represents the entity's ID | Has no entity ID of its own; tied to owner key/role |
| Lazy initialization | Loads one entity's state | Loads collection elements/state |
| Common trigger | Calling a getter needing state on the proxy | Iterating, accessing elements, or operations needing collection state |
| Typical SQL | SELECT by primary key | SELECT by foreign key/owner key or join table |
| Change tracking | Tracks entity state | Tracks add/remove/order/collection state |
| Can contain proxies? | Not applicable in the collection sense | **Yes**, elements can hold proxies on other associations |
| Can be initialized independently? | Yes | Yes |
| Session closed while uninitialized | Accessing state can typically cause LazyInitializationException | Accessing collection state can typically cause LazyInitializationException |

A helpful mnemonic: **a proxy answers "who is this entity and what is its state when needed?"; a collection wrapper answers "which elements belong to this association and how have they changed?"**

## 7. SQL Observed in Each Case

### 7.1. Loading Employee Without Accessing Department

Code:

```java
Employee employee = em.find(Employee.class, employeeId);
```

Illustrative SQL:

```sql
SELECT e.id, e.full_name, e.department_id
FROM employees e
WHERE e.id = ?;
```

If `department` is lazy, Hibernate can create a proxy/reference from the `department_id` FK without SELECTing Department yet.

### 7.2. Accessing the Department Proxy

```java
String name = employee.getDepartment().getName();
```

Additional SQL may be:

```sql
SELECT d.id, d.name
FROM departments d
WHERE d.id = ?;
```

If Department is already managed in the context, a new query may not be needed. If the proxy is already initialized, it does not reload either.

### 7.3. Loading Department Without Accessing the Collection

```java
Department department = em.find(Department.class, departmentId);
```

SQL:

```sql
SELECT d.id, d.name
FROM departments d
WHERE d.id = ?;
```

Hibernate can attach a wrapper for `employees` without loading the Employees yet.

### 7.4. Initializing the Collection Wrapper

```java
int count = department.getEmployees().size();
```

If the collection is uninitialized and the mapping/operation needs full data, SQL may be:

```sql
SELECT e.id, e.full_name, e.department_id
FROM employees e
WHERE e.department_id = ?;
```

An extra-lazy mechanism may exist to execute certain operations like count without hydrating the entire collection, if configured and supported. Therefore, do not conclude every `size()` call must hydrate the whole collection in every mapping.

### 7.5. Collection Fetch Join

If the query uses:

```java
List<Department> departments = em.createQuery(
        """
        select distinct d
        from Department d
        left join fetch d.employees
        """,
        Department.class
    )
    .getResultList();
```

Hibernate can hydrate Department and Employee from the same result set while marking the corresponding collection wrapper as initialized. Using a fetch join does not mean the wrapper disappears; the collection association is still managed as the entity's collection.

## 8. Initialized State and Observation APIs

When debugging lazy loading, use supported Hibernate/JPA APIs rather than guessing from runtime class names.

### 8.1. `Hibernate.isInitialized()`

Hibernate provides:

```java
import org.hibernate.Hibernate;

boolean entityInitialized =
        Hibernate.isInitialized(employee.getDepartment());

boolean collectionInitialized =
        Hibernate.isInitialized(department.getEmployees());
```

This API is useful for checking whether a proxy or persistent collection has been initialized. Calling the getter to obtain the association should be done carefully if the getter has custom logic; in plain entities, getters usually just return the field.

Logging example:

```java
System.out.println(
    "department initialized = "
    + Hibernate.isInitialized(employee.getDepartment())
);

System.out.println(
    "employees initialized = "
    + Hibernate.isInitialized(department.getEmployees())
);
```

The states of the two objects are independent. One can be true while the other is false.

### 8.2. `PersistenceUnitUtil.isLoaded()`

Jakarta Persistence has a standard API for checking load state:

```java
PersistenceUnitUtil util =
        emf.getPersistenceUnitUtil();

boolean departmentLoaded =
        util.isLoaded(employee, "department");

boolean employeesLoaded =
        util.isLoaded(department, "employees");
```

`isLoaded(entity, attributeName)` checks whether a specific attribute is loaded per persistence provider semantics. This is a more portable choice when an application wants to avoid direct dependency on Hibernate APIs.

Do not confuse:

- `util.isLoaded(entity)` refers to load state per the API definition.
- `util.isLoaded(entity, "association")` refers to a specific attribute.
- `Hibernate.isInitialized(object)` is the Hibernate API for checking a proxy/collection.

### 8.3. `Hibernate.initialize()`

Hibernate can proactively initialize a proxy or collection:

```java
Hibernate.initialize(employee.getDepartment());
Hibernate.initialize(department.getEmployees());
```

This command is useful in some situations, but is not a general fetch-plan solution. If called in a loop over hundreds of entities, it can still produce N+1.

`Hibernate.initialize(collection)` initializes the collection state; it **does not guarantee all lazy associations inside each element are initialized**.

Example:

```java
Hibernate.initialize(department.getEmployees());

for (Employee employee : department.getEmployees()) {
    // Employee may already have state, yet another association
    // such as employee.getManager() may still be an uninitialized proxy.
}
```

### 8.4. `Hibernate.isPropertyInitialized()`

In appropriate mappings, you can check an entity's property:

```java
boolean nameLoaded =
        Hibernate.isPropertyInitialized(department, "name");
```

This API is useful when working with enhanced entities/lazy attributes. It does not replace designing queries with explicit fetch plans for each use case.

## 9. Bytecode Enhancement and Lazy Attribute Interception

Entity proxy subclasses are not Hibernate's only lazy mechanism. Hibernate also supports **bytecode enhancement** to add interception capabilities directly into entity classes.

### 9.1. How Does an Enhanced Entity Differ from a Subclass Proxy?

In subclass proxying:

```text
Department
    ^
    |
Generated proxy subclass
    |
    +-- represents unloaded entity
```

In bytecode enhancement:

```text
Enhanced Department class
    |
    +-- field access interception
    +-- attribute lazy-loading metadata
    +-- dirty tracking support (depending on enhancement)
```

The entity class is instrumented during the build or according to the configured enhancement mechanism. When code accesses a lazy attribute, the interceptor can ask Hibernate to load that attribute.

Thus:

- **Entity proxy** is a placeholder object for an entity, typically using a subclass proxy in the traditional mechanism.
- **Enhanced entity** remains an instance of the instrumented entity class with an interceptor supporting lazy attributes.
- **Collection wrapper** remains the object managing a collection association; enhancement does not turn a collection wrapper into an entity proxy.

### 9.2. Lazy Basic Attributes

A basic attribute can be marked lazy:

```java
@Basic(fetch = FetchType.LAZY)
@Column(name = "large_description")
private String largeDescription;
```

Under Jakarta Persistence, LAZY for basic attributes is a hint; for Hibernate to actually defer loading this field, bytecode enhancement and proper configuration are usually required.

If the entity is loaded while `largeDescription` is not yet needed, Hibernate can load only the other fields. When the getter is called, the interceptor requests loading the corresponding lazy group.

### 9.3. Lazy Groups

Hibernate can group lazy attributes. If one attribute in the group is accessed, attributes in the same lazy group can be loaded together. Hibernate annotations like `@LazyGroup` can be used to control grouping in supported versions.

Illustrative example:

```java
@Basic(fetch = FetchType.LAZY)
@LazyGroup("documents")
private byte[] documentContent;

@Basic(fetch = FetchType.LAZY)
@LazyGroup("documents")
private String documentText;
```

If one field in the group is accessed, the provider can load the entire group. Details depend on enhancement, mapping, and Hibernate version.

### 9.4. Enhancement Supporting Lazy To-One

Bytecode enhancement can also support lazy loading for to-one associations via a mechanism that does not need traditional subclass proxies (no-proxy/lazy attribute interception depending on mapping and version). This is helpful when entity class/method restrictions make subclass proxies difficult to use.

However, enhancement does not mean all lazy behavior automatically works simply from adding a plugin. Build-time/runtime enhancement must be configured properly and actual bytecode verified. Do not assume an entity is enhanced merely because the application runs successfully.

## 10. Collection Wrappers Are Still Needed When Using Bytecode Enhancement

One misconception is that bytecode enhancement completely replaces collection wrappers. In reality, enhancement and persistent collections address two different responsibilities:

- Enhancement intercepts field/attribute access on the entity and can support lazy basic/to-one loading and dirty tracking.
- Collection wrappers manage the contents of multi-valued associations, initialized state, snapshots, and collection changes.

For example, Department is enhanced, yet `employees` can still be a `PersistentBag` or corresponding wrapper:

```java
Department department = em.find(Department.class, id);

// Attribute fields may be intercepted by enhancement.
// The collection value is still managed by a persistent wrapper.
List<Employee> employees = department.getEmployees();
```

When the collection is accessed, the wrapper handles lazy initialization. When the collection changes, the wrapper can record added/removed elements so Hibernate synchronizes the association at flush.

Do not lump everything under the term "proxy": enhancement interceptors, entity proxies, and persistent collection wrappers are related but distinct mechanisms.

## 11. Collection Wrappers and Dirty Checking

Collection wrappers do more than defer SELECTs. They also help Hibernate track changes on associations.

### 11.1. Adding Elements

```java
Department department = em.find(Department.class, departmentId);

Employee employee = new Employee("An");
department.addEmployee(employee);

em.persist(employee);
```

The helper updates both sides:

- Adds Employee to Department's collection.
- Assigns Department to the `Employee.department` field, which is the owning-side FK.

Hibernate can emit an Employee INSERT with the appropriate `department_id`. If you only add to the inverse `mappedBy` collection without setting the owning side, the FK may not be updated as expected.

### 11.2. Removing Elements

```java
department.getEmployees().remove(employee);
employee.assignDepartment(null);
```

The resulting SQL depends on mapping, nullable FK, cascade, and `orphanRemoval`. The collection wrapper tracks changes; Hibernate can emit an UPDATE setting the FK to NULL or DELETE the child if orphan removal is configured.

### 11.3. Collection Snapshots

Hibernate usually retains snapshot information to compare collection state at flush time. It can identify added/removed elements, order changes, or associations needing updates.

This differs from entity scalar field dirty checking:

- Entity state tracks attributes such as name, quantity, status.
- Collection state tracks elements and relationships in the collection.

### 11.4. Replacing the Collection with a New Collection

Do not arbitrarily reassign a collection field to another Java collection while the entity is managed:

```java
department.setEmployees(new ArrayList<>());
```

If Hibernate is managing a persistent wrapper, replacing the reference can interfere with dirty checking, orphan removal, or cause errors related to collection dereferencing. It is generally better to mutate the managed collection through controlled add/remove operations, or design setters to synchronize elements and keep the wrapper per appropriate patterns.

## 12. Extra-Lazy Collections: Operating Without Loading All Elements

Hibernate has an extra-lazy strategy for certain collection mappings. With this strategy, some operations can be performed with dedicated SQL without initializing the entire collection.

Conceptual examples:

- `size()` may use COUNT.
- `contains(element)` may check existence via query.
- Accessing an element by index may query separately on suitably ordered collections.

In Hibernate, configuration may use annotations like `@LazyCollection(LazyCollectionOption.EXTRA)` in supported versions; exact APIs/recommendations may change across versions. This is a Hibernate extension, not a JPA standard.

Extra-lazy does not mean the collection is initialized. It can allow a specific operation to return a result while the wrapper still has not loaded the full collection.

Conceptual example:

```text
PersistentCollection (uninitialized)
    |
    +-- size() -> SELECT COUNT(...)
    |              wrapper may remain uninitialized
    |
    +-- iterator() -> SELECT elements
                     wrapper becomes initialized
```

Do not assume extra-lazy behavior applies to every collection, every method, or every Hibernate version. Verify actual SQL and mapping semantics.

## 13. Session Lifecycle Affects Both Proxies and Collection Wrappers

Both uninitialized entity proxies and uninitialized collection wrappers require a valid persistence context to load data.

### 13.1. Accessing Within an Open Session

```java
Department department = em.find(Department.class, id);

Hibernate.initialize(department.getEmployees());

for (Employee employee : department.getEmployees()) {
    System.out.println(employee.getFullName());
}
```

The collection is initialized while the EntityManager is open. Once initialized, element data can generally still be read after the context closes, provided no other uninitialized lazy associations are needed.

### 13.2. Accessing a Proxy After the Session Closes

```java
Department reference;

EntityManager em = emf.createEntityManager();

try {
    Employee employee = em.find(Employee.class, employeeId);
    reference = employee.getDepartment();
} finally {
    em.close();
}

// If reference is still uninitialized:
System.out.println(reference.getName());
```

If the proxy is uninitialized and no valid Session remains to load it, Hibernate can throw `LazyInitializationException`.

If only `getId()` is called in a standard proxy mechanism, the identifier may still be readable. However, do not rely on this as a way to load data after closing the Session.

### 13.3. Accessing a Collection Wrapper After the Session Closes

```java
List<Employee> employees;

EntityManager em = emf.createEntityManager();

try {
    Department department = em.find(Department.class, id);
    employees = department.getEmployees();
} finally {
    em.close();
}

// If the collection is uninitialized, this operation may fail.
System.out.println(employees.size());
```

The collection wrapper still exists as a Java object, yet it cannot connect to the database on its own after the context has closed. The result is usually `LazyInitializationException`.

### 13.4. Initialized Objects Remain Usable After Close

If a proxy/collection was initialized while the Session was open, already-loaded state can usually still be read after the Session closes:

```java
Hibernate.initialize(department.getEmployees());
em.close();

for (Employee employee : department.getEmployees()) {
    System.out.println(employee.getFullName());
}
```

However, associations inside Employee may still be uninitialized proxies. Having an initialized collection does not prove the entire object graph is ready.

## 14. Distinguishing Lazy Initialization Errors by Object Type

| Scenario | Uninitialized object | Operation causing error after Session close |
|---|---|---|
| Employee has lazy Department | Entity proxy/reference | Calling a getter needing Department state |
| Department has lazy Employees | Collection wrapper | Iterating, getting elements, or operations needing collection state |
| Employee has lazy Manager | Entity proxy/reference inside collection | Calling Manager state getter after collection is loaded |
| Department has lazy Projects | Another collection wrapper | Accessing Projects collection after close |
| Enhanced entity has lazy basic field | Attribute interceptor on entity | Accessing lazy field after close |

Not every getter after close fails. Getters of normally loaded fields remain usable. Errors occur when an operation asks Hibernate to load uninitialized state without an appropriate context remaining.

## 15. How to Identify During Debugging

### 15.1. Do Not Look Only at Runtime Class Names

You can print:

```java
Object departmentRef = employee.getDepartment();
Object employeesRef = department.getEmployees();

System.out.println(departmentRef.getClass().getName());
System.out.println(employeesRef.getClass().getName());
```

You may see a dynamically generated proxy class or Hibernate's collection implementation class. However, **do not write business logic based on specific class names**. Implementation names are internal details that can change across versions or mappings.

### 15.2. Use State APIs

```java
System.out.println(
    "department proxy initialized: "
    + Hibernate.isInitialized(employee.getDepartment())
);

System.out.println(
    "employees collection initialized: "
    + Hibernate.isInitialized(department.getEmployees())
);
```

With JPA:

```java
PersistenceUnitUtil util = emf.getPersistenceUnitUtil();

System.out.println(
    util.isLoaded(employee, "department")
);

System.out.println(
    util.isLoaded(department, "employees")
);
```

### 15.3. Inspect SQL

Enable SQL logging in development:

```xml
<property name="hibernate.show_sql" value="true"/>
<property name="hibernate.format_sql" value="true"/>
<property name="hibernate.use_sql_comments" value="true"/>
```

Observe:

- SELECT by entity primary key when a proxy initializes.
- SELECT by FK/owner key when a collection wrapper initializes.
- Additional SELECTs when to-one proxies on collection elements are accessed.
- No SELECT when the entity/collection is satisfied from the persistence context or cache.

Exact SQL depends on dialect, fetch plan, query, cache, and mapping. Do not rely on one trace to infer that every proxy or wrapper emits exactly one SELECT.

## 16. Proxies and Collection Wrappers Are Not DTOs

Some applications try to return entities in REST responses hoping Hibernate proxies/wrappers will behave like plain data objects. This typically creates problems:

- JSON serializers invoke lazy getters, triggering unexpected SELECTs.
- Serializers attempt to iterate uninitialized collection wrappers after the Session closes, causing LazyInitializationException.
- Proxy subclasses can cause serializers to misidentify classes or properties.
- Bidirectional relationships can create serialization loops.
- The API accidentally exposes associations clients should not access.

Proxies and wrappers are **persistence management mechanisms**, not response models. Convert data to DTOs inside a transaction with a clear fetch plan:

```java
public record EmployeeResponse(
        Long id,
        String fullName,
        String departmentName
) {
}
```

```java
List<EmployeeResponse> result = em.createQuery(
        """
        select new com.example.company.EmployeeResponse(
            e.id,
            e.fullName,
            d.name
        )
        from Employee e
        join e.department d
        order by e.id
        """,
        EmployeeResponse.class
    )
    .getResultList();
```

The DTO contains the needed data and does not depend on the Session once created.

## 17. Impact on equals(), hashCode(), and toString()

### 17.1. Do Not Access Lazy Associations in equals/hashCode

If `equals()` or `hashCode()` reads a lazy association:

```java
@Override
public int hashCode() {
    return Objects.hash(id, department, employees);
}
```

this method can trigger proxies or collection wrappers. Consequences:

- Adding an entity to a `HashSet` can unexpectedly emit SQL.
- Equality can traverse deep into the object graph and cause loops.
- Hash codes change when collections/associations change.
- Detached entities can throw LazyInitializationException when equality is called.

Base equality on identifiers or well-designed immutable business keys, and do not include the whole association graph in equality.

### 17.2. toString() Can Cause N+1

An auto-generated or hand-written `toString()` that prints `department` and `employees` can initialize proxies/wrappers. Logging a list of entities can inadvertently run hundreds of SELECTs.

Log IDs and available scalar fields; do not automatically traverse lazy associations inside `toString()`.

### 17.3. Lombok `@Data` on Entities

`@Data` can generate `equals/hashCode/toString` based on many fields, including associations. For Hibernate entities, this can cause lazy loading, bidirectional loops, and unstable hashes.

If using Lombok, choose explicit annotations such as `@Getter` and design object methods around the entity's identity semantics. Do not treat entities as POJOs without an ORM lifecycle.

## 18. Ways to Load Associations and Their Effect on Wrappers/Proxies

### 18.1. JOIN FETCH

```java
List<Department> departments = em.createQuery(
        """
        select distinct d
        from Department d
        left join fetch d.employees
        """,
        Department.class
    )
    .getResultList();
```

The collection wrapper still manages `employees`, yet its state has been loaded in the query. Employee elements may still hold proxies for other unfetched associations.

### 18.2. EntityGraph

```java
EntityGraph<Department> graph =
        em.createEntityGraph(Department.class);

graph.addAttributeNodes("employees");

List<Department> departments = em.createQuery(
        "select d from Department d",
        Department.class
    )
    .setHint("jakarta.persistence.fetchgraph", graph)
    .getResultList();
```

EntityGraph describes associations to load. The provider may use joins or separate SELECTs; wrappers/proxies are how object state is represented in the persistence context and are not removed just because a graph is applied.

### 18.3. Batch Fetching

```java
@OneToMany(mappedBy = "department", fetch = FetchType.LAZY)
@BatchSize(size = 32)
private List<Employee> employees = new ArrayList<>();
```

Batch fetching groups multiple collection wrappers awaiting initialization into grouped queries. It does not turn a wrapper into a plain Java collection; the wrapper still tracks initialization and dirty state.

### 18.4. DTO Projection

Projections typically do not create entity proxies or collection wrappers for data returned strictly as scalars/DTOs. If a query returns entities alongside DTOs or complex entity graphs, associations still retain their own semantics.

When the goal is purely reading a few fields, projections avoid both creating large object graphs and unnecessary lazy loads.

## 19. Common Misconceptions

| Misconception | Reality |
|---|---|
| Proxies and wrappers are "the same kind of proxy" | Proxies represent entities; wrappers manage collection associations |
| A collection wrapper is an entity | It has no entity identity of its own; tied to owner/role/key |
| Initializing a collection means child entities loaded all associations | Child entities can still hold proxies/lazy attributes |
| Initializing an entity proxy means the entity's collections are loaded | Collection wrappers can still be uninitialized |
| Calling `getId()` always emits a SELECT | With typical proxies, the identifier can usually be read without initialization |
| Having a proxy/reference means the record definitely exists | `getReference` can defer existence verification |
| `size()` always loads the entire collection | Extra-lazy may use COUNT or separate queries if configuration supports it |
| Bytecode enhancement removes collection wrappers | Enhancement and persistent collections solve two different responsibilities |
| JOIN FETCH makes the wrapper disappear | The wrapper can be marked initialized from the result set |
| Closing the Session destroys the proxy/wrapper | Java objects remain; only uninitialized lazy state cannot lazy-load |
| Entity proxies always have the entity class as runtime class | Subclass proxies can have dynamically generated runtime classes |
| You can rely on class names to detect proxies | Use Hibernate/JPA state APIs |
| OSIV makes lazy loads free | Lazy loads still emit SQL and can cause N+1 |
| DTOs and proxies are the same kind of reference | DTOs hold projected data; proxies depend on the persistence context |

## 20. Hands-On Exercises: Observing Proxies and Wrappers Separately

### Exercise A — Observing a To-One Proxy

1. Create an Employee referencing a Department.
2. Open a new EntityManager.
3. Load the Employee via `find`.
4. Check `Hibernate.isInitialized(employee.getDepartment())`.
5. Call `getDepartment().getId()` and observe SQL.
6. Call `getDepartment().getName()` and observe SQL.
7. Explain why the identifier can be read before the proxy is initialized.

### Exercise B — Observing a Collection Wrapper

1. Load Department via `find`.
2. Obtain `department.getEmployees()`.
3. Print the runtime class to observe the wrapper implementation.
4. Check `Hibernate.isInitialized(collection)`.
5. Iterate the collection.
6. Check initialized state again and compare SQL before/after.

### Exercise C — Initialized Collection with Still-Lazy Child Associations

1. Load Department and fetch the Employee collection.
2. Do not fetch `Employee.department` or `Employee.manager`.
3. Verify the collection is initialized.
4. Check each to-one association.
5. Access a getter needing state and observe whether the proxy initializes.

### Exercise D — Closed Session

1. Obtain Employee and the Department proxy inside an EntityManager.
2. Close the EntityManager before accessing an unloaded scalar getter.
3. Observe LazyInitializationException.
4. Retry after initializing the proxy inside the Session.
5. Repeat with a collection wrapper and compare results.

### Exercise E — EntityGraph and JOIN FETCH

Using the same dataset, load the association via EntityGraph and then via JOIN FETCH. Observe SQL, initialized state, and statement counts. Explain why two different ways of expressing fetch plans can both still use collection wrappers.

### Exercise F — Extra-Lazy

If your Hibernate version/mapping supports it, try configuring an extra-lazy collection. Call `size()` then `iterator()`; observe the COUNT statement and element SELECT, and check whether the wrapper is initialized.

### Exercise G — Bytecode Enhancement

Enable Hibernate bytecode enhancement in the build according to your project version's guide. Mark a basic attribute lazy and check property initialization before/after the getter. Compare an enhanced entity with a subclass proxy and a collection wrapper.

### Exercise H — Logging and Serialization

Pass an entity with lazy associations through a serializer in a test environment. Observe which getters cause SELECTs or LazyInitializationException. Switch to a DTO projection and compare.

## 21. Self-Check Questions

**1. What does an entity proxy represent?**

A specific entity, usually with a known identifier, though its state may not be loaded yet.

**2. What does a collection wrapper represent?**

A collection-valued association of an owner, holding role/key and element/initialization state.

**3. Can a collection wrapper contain entity proxies?**

Yes. A collection can be initialized while lazy associations inside its elements remain proxies.

**4. Does calling `getId()` on an entity proxy always emit a SELECT?**

Not necessarily. With standard proxies, the identifier is usually readable without initializing state.

**5. Does `Hibernate.initialize(collection)` initialize all associations inside elements?**

No. It initializes the collection state; lazy associations on individual elements may remain unloaded.

**6. Does bytecode enhancement replace collection wrappers?**

No. Enhancement intercepts fields/attributes on entities; collection wrappers still manage multi-valued associations.

**7. Does closing a Session delete proxies/wrappers?**

No. The Java objects still exist, but uninitialized lazy state cannot load itself without an appropriate context.

**8. Why should you not check for proxies by class name?**

Runtime class names are implementation details that can change across Hibernate versions/proxy mechanisms. Use Hibernate/JPA state APIs.

**9. Does `@OneToOne(fetch = LAZY)` always behave like a `@ManyToOne` proxy?**

No. Optionality, inverse side, bytecode enhancement, and mapping affect lazy loading capability.

**10. Does EntityGraph eliminate proxies/wrappers?**

No. It only describes associations to fetch; the provider still manages entities and collections via ORM mechanisms.

## 22. Key Takeaways

- An **entity proxy** represents a specific entity; a **collection wrapper** is an object managing a collection-valued association.
- Proxies typically hold an identifier and defer loading entity state; wrappers hold owner/role/key and defer loading collection elements.
- An initialized collection wrapper can still contain entities whose other associations remain proxies.
- An initialized entity proxy does not mean the entity's collections are also initialized.
- Use `Hibernate.isInitialized`, `PersistenceUnitUtil.isLoaded`, and `Hibernate.initialize` for intentional observation/control.
- Bytecode enhancement adds interception to entities and supports lazy attributes; it is not identical to subclass proxies or collection wrappers.
- Both uninitialized proxies and wrappers need a valid persistence context to lazy-load; after the Session closes, accessing unloaded state can cause LazyInitializationException.
- Proxies/wrappers are persistence mechanisms, not DTOs. Do not let serializers, `toString`, `equals`, or `hashCode` inadvertently traverse lazy graphs.
- Fetch join, EntityGraph, batch fetching, and DTO projections control what data to load; they do not remove the proxy/wrapper concept from the ORM model.

### References

- [Hibernate ORM 6.6 User Guide — Proxies and lazy fetching](https://docs.jboss.org/hibernate/orm/6.6/userguide/html_single/Hibernate_User_Guide.html#fetching)
- [Hibernate ORM 6.6 User Guide — Persistent collections](https://docs.jboss.org/hibernate/orm/6.6/userguide/html_single/Hibernate_User_Guide.html#collections)
- [Hibernate ORM 6.6 User Guide — Bytecode enhancement](https://docs.jboss.org/hibernate/orm/6.6/userguide/html_single/Hibernate_User_Guide.html# BytecodeEnhancement)
- [Hibernate ORM 6.6 JavaDoc — Hibernate utility API](https://docs.jboss.org/hibernate/orm/6.6/javadocs/org/hibernate/Hibernate.html)
- [Jakarta Persistence 3.1 Specification — Fetching and entity lifecycle](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1)
