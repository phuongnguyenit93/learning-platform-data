# Mapping `@ManyToOne` on the Foreign-Key-Holding Side in JPA

In a one-to-many relationship model, the most important question when writing a JPA entity is: **which side actually holds the foreign key in the database table?** For example, a department has many employees, while each employee belongs to a department. The database typically stores the `department_id` column in the `employees` table, so the `Employee` entity is the **owning side** of the relationship and usually declares `@ManyToOne` together with `@JoinColumn`.

If you remember only one rule, remember this:

> **In a typical bidirectional one-to-many mapping, the `@ManyToOne` field on the child entity is the side that determines the foreign key value; `@OneToMany(mappedBy = "...")` on the parent entity is the inverse reference side.**

This directly affects SQL `INSERT`/`UPDATE` statements, how elements are added to or moved within a collection, cascading, relationship requiredness, and diagnosing issues where "an item was added to the list, but the database has no link."

This lesson uses Jakarta Persistence (JPA), Java, and SQL examples. Hibernate or EclipseLink may differ in flush timing, fetching behavior, and SQL optimizations, but the relationship ownership principle is core to JPA.

## 1. From Database Relationships to Java Relationships

Consider two tables:

```sql
CREATE TABLE departments (
    id BIGINT PRIMARY KEY,
    department_name VARCHAR(120) NOT NULL
);

CREATE TABLE employees (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(150) NOT NULL,
    department_id BIGINT NOT NULL,
    CONSTRAINT fk_employees_department
        FOREIGN KEY (department_id) REFERENCES departments(id)
);
```

A department can have many employees, while an employee in this example must belong to exactly one department:

```text
departments                          employees
+----+----------------+              +----+-------------+---------------+
| id | department_name|              | id | full_name   | department_id |
+----+----------------+              +----+-------------+---------------+
| 10 | Engineering    | <----------- | 91 | An          | 10            |
|    |                | <----------- | 92 | Binh        | 10            |
| 20 | Support        | <----------- | 93 | Chi         | 20            |
+----+----------------+              +----+-------------+---------------+
```

`department_id` is a foreign key in the **employees** table, not in the departments table. JPA describes the same meaning using an entity attribute:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "department_id", nullable = false)
private Department department;
```

This is a **many Employee → one Department** relationship. Reading `employee.getDepartment()` navigates from the many side to the one side; from there, you can access the corresponding department's data.

If you need to navigate from Department to its list of Employees, you add an attribute on the parent side:

```java
@OneToMany(mappedBy = "department")
private List<Employee> employees = new ArrayList<>();
```

The `@OneToMany` side uses `mappedBy = "department"` to specify the **exact relationship field name in `Employee`**, not the SQL column name.

### Cardinality in Both Directions

```mermaid
erDiagram
    DEPARTMENT ||--o{ EMPLOYEE : contains
    DEPARTMENT {
        bigint id PK
        string department_name
    }
    EMPLOYEE {
        bigint id PK
        string full_name
        bigint department_id FK
    }
```

The diagram means **one Employee belongs to one Department, and one Department can have 0 to many Employees**. Having `employees.department_id NOT NULL` does not require a Department to have at least one Employee.

## 2. Complete Entity Example: The Side Holding the Foreign Key

First, declare the target entity `Department`:

```java
// Department.java
package com.example.hr;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "departments")
public class Department {

    @Id
    private Long id;

    @Column(name = "department_name", nullable = false, length = 120)
    private String name;

    protected Department() {
        // JPA constructor
    }

    public Department(Long id, String name) {
        this.id = id;
        this.name = name;
    }

    public Long getId() { return id; }
    public String getName() { return name; }
}
```

The source entity `Employee` declares `@ManyToOne`:

```java
// Employee.java
package com.example.hr;

import jakarta.persistence.*;

@Entity
@Table(name = "employees")
public class Employee {

    @Id
    private Long id;

    @Column(name = "full_name", nullable = false, length = 150)
    private String fullName;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(
        name = "department_id",
        referencedColumnName = "id",
        nullable = false,
        foreignKey = @ForeignKey(name = "fk_employees_department")
    )
    private Department department;

    protected Employee() {}

    public Employee(Long id, String fullName, Department department) {
        if (department == null) {
            throw new IllegalArgumentException("Department is required");
        }
        this.id = id;
        this.fullName = fullName;
        this.department = department;
    }

    public Long getId() { return id; }
    public String getFullName() { return fullName; }
    public Department getDepartment() { return department; }

    public void changeDepartment(Department newDepartment) {
        if (newDepartment == null) {
            throw new IllegalArgumentException("Department is required");
        }
        this.department = newDepartment;
    }
}
```

This example uses application-assigned IDs to focus on the relationship. In projects that use `@GeneratedValue`, you need to choose an ID generation strategy suited to your database.

Each component plays a distinct role:

| Declaration | Meaning |
|---|---|
| `@Entity` / `@Table(name = "employees")` | `Employee` is an entity stored in the `employees` table. |
| `@ManyToOne` | Multiple Employees can reference the same Department. |
| `fetch = FetchType.LAZY` | Requests deferring loading the target entity when possible; does not create or remove a foreign key. |
| `optional = false` | A required relationship in the JPA model. |
| `@JoinColumn(name = "department_id")` | The join column resides on the Employee side, typically `employees.department_id`. |
| `referencedColumnName = "id"` | The referenced column in the Department table. Can be omitted if pointing to the default PK. |
| `nullable = false` | Mapping metadata indicating the foreign key column does not allow SQL `NULL`. |
| `@ForeignKey(name = "...")` | Hints the FK constraint name when the provider generates DDL; existing schemas still need to be managed properly. |

**An `Employee` holds a reference to a `Department` object in Java, while the `employees` table holds a key value `department_id`.** JPA translates between these two representations according to the mapping.

## 3. Who Is Truly the Owning Side?

In JPA terminology, the **owning side** is the side whose mapping determines how the link is updated in the database. With the `@ManyToOne` relationship in the example above:

```text
Java:      employee.department = department
                               |
                               v
Database:  employees.department_id = departments.id
```

When `employee` is a managed entity and the `department` field changes, JPA can generate `UPDATE employees SET department_id = ? WHERE id = ?` upon flush.

To make the relationship bidirectional, add a collection on Department:

```java
@OneToMany(mappedBy = "department")
private List<Employee> employees = new ArrayList<>();
```

`mappedBy = "department"` states that **the relationship is already mapped and owned by the `Employee.department` field**, so this collection does not define another FK.

Differences between the two sides:

| Side | Annotation | Which side writes the FK column? |
|---|---|---|
| Employee → Department | `@ManyToOne @JoinColumn(name = "department_id")` | Employee is the owning side and determines the FK. |
| Department → Employees | `@OneToMany(mappedBy = "department")` | Inverse side, used to navigate the collection; does not own the FK itself. |

JPA has no `mappedBy` parameter on `@ManyToOne`. In a standard bidirectional one-to-many design, `mappedBy` sits on `@OneToMany`, and its value is the **Java property name** on the many-side entity.

### Why Is This the Most Common Point of Failure?

If you only call:

```java
department.getEmployees().add(employee);
```

without doing:

```java
employee.changeDepartment(department);
```

the Java collection has changed, but **the owning side still does not reflect the new link**. In a bidirectional relationship with `mappedBy`, the persisted FK result may not be what you expect.

Conversely, calling:

```java
employee.changeDepartment(department);
```

allows JPA to see the change on the owning side and update the FK, yet the `department.employees` collection currently in memory **is not guaranteed to be updated immediately**. The application should maintain both sides using helper methods.

## 4. Unidirectional Relationship: Having Only `@ManyToOne` Is Completely Valid

It is not mandatory to declare `@OneToMany` on Department. If business logic typically only reads an employee and looks up their department, one direction may be sufficient:

```java
@Entity
@Table(name = "employees")
public class Employee {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "department_id")
    private Department department;
}
```

Not having the `Department.employees` collection does not remove the one-to-many nature in the database. Multiple employee rows can still share the same `department_id`.

To retrieve all employees of a department, query directly:

```java
List<Employee> staff = entityManager.createQuery(
    "select e from Employee e where e.department.id = :departmentId",
    Employee.class
)
.setParameter("departmentId", 10L)
.getResultList();
```

This approach is often cleaner and reduces the effort of keeping both sides of the object graph synchronized. Add `@OneToMany` only when navigating from parent to collection genuinely benefits the model and data access.

**Unidirectional or bidirectional is an API choice for the object model; the side holding the FK in the schema does not change just because you omit the inverse collection.**

## 5. Bidirectional Variant: Declaring Both Department and Employee

When you need to traverse from a department to its list of employees, declare:

```java
// Department.java — bidirectional version
@Entity
@Table(name = "departments")
public class Department {

    @Id
    private Long id;

    @Column(name = "department_name", nullable = false)
    private String name;

    @OneToMany(mappedBy = "department")
    private List<Employee> employees = new ArrayList<>();

    protected Department() {}

    public List<Employee> getEmployees() {
        return java.util.Collections.unmodifiableList(employees);
    }

    public void addEmployee(Employee employee) {
        java.util.Objects.requireNonNull(employee);
        employee.moveTo(this);
    }

    public void removeEmployee(Employee employee) {
        java.util.Objects.requireNonNull(employee);
        if (employee.getDepartment() == this) {
            employee.moveTo(null);
        }
    }

    void addInternal(Employee employee) {
        if (!employees.contains(employee)) {
            employees.add(employee);
        }
    }

    void removeInternal(Employee employee) {
        employees.remove(employee);
    }
}
```

To support transferring an employee between departments, the Employee side provides a helper that controls both references:

```java
// Employee.java — relationship part of the bidirectional version
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "department_id")
private Department department;

public Department getDepartment() {
    return department;
}

public void moveTo(Department newDepartment) {
    if (this.department == newDepartment) {
        return;
    }

    Department oldDepartment = this.department;

    if (oldDepartment != null) {
        oldDepartment.removeInternal(this);
    }

    this.department = newDepartment; // owning side

    if (newDepartment != null) {
        newDepartment.addInternal(this);
    }
}
```

These two snippets represent **a different design variant** from the required-department Employee class in Section 2. In this variant, `moveTo(null)` is permitted by the mapping; when business rules require every employee to always have a department, the method for removing an employee must be designed around **transferring to another department or deleting the entity**, rather than detaching the relationship to null.

Key points of the helper:

1. First remove the employee from the old collection if necessary.
2. Update the `this.department` field on the **owning side**.
3. Add the employee to the new collection so the object graph within the same persistence context reflects the state accurately.
4. Avoid infinite mutual recursion between `Department.addEmployee` and `Employee.moveTo`.
5. If the collection uses a `Set`, design stable and appropriate `equals`/`hashCode` methods for the entity.

`Collections.unmodifiableList(...)` prevents callers from arbitrarily mutating the collection and bypassing the helper. This is a Java design convention, not a mandatory JPA requirement. In real projects, consider how the provider uses persistent collections and how accessors behave.

## 6. What Does `@JoinColumn` Define?

With a single FK pointing to Department's primary key:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "department_id", nullable = false)
private Department department;
```

If no name is specified, JPA applies default join column naming rules based on the relation field name and the referenced PK column name, such as `department_id`. Frameworks/providers may apply their own naming strategy. In an existing schema, specifying the name explicitly is clearer.

Common `@JoinColumn` parameters:

| Parameter | Role | Notes |
|---|---|---|
| `name` | FK column name in the owning table. | For example `department_id`. |
| `referencedColumnName` | Referenced column name in the target table. | Usually can be omitted if referencing the PK. |
| `nullable` | Metadata indicating whether the FK column allows SQL `NULL`. | Must ensure the actual schema matches. |
| `unique` | Uniqueness metadata on the join column. | **Usually false for many-to-one**; true would allow an FK value to appear only once. |
| `insertable` | Whether JPA writes the FK on `INSERT`. | Defaults to true. |
| `updatable` | Whether JPA writes the FK on `UPDATE`. | Defaults to true. |
| `foreignKey` | Foreign key metadata configuration when generating DDL. | Does not replace constraints in an existing schema. |
| `columnDefinition` | Explicit DDL fragment for the column when needed. | Database/dialect dependent. |
| `table` | Table holding the join column when mapping involves multiple applicable tables. | Should not be used without a corresponding secondary table. |

### Why Is `unique = true` Usually Wrong for Many-to-One?

Suppose `employees.department_id` has `UNIQUE`. Then two employees cannot share department 10, contradicting the "one department has many employees" model.

```sql
-- Inappropriate for multiple employees in the same department:
UNIQUE (department_id)
```

For a typical `@ManyToOne`, keep the FK **non-unique**. Only when the business relationship is truly one-to-one should you consider a `@OneToOne` mapping and corresponding uniqueness.

## 7. Requiring the Relationship: `optional = false` and `nullable = false`

These two declarations often appear together:

```java
@ManyToOne(optional = false)
@JoinColumn(name = "department_id", nullable = false)
private Department department;
```

However, they are not synonymous:

| Element | Target | Question |
|---|---|---|
| `@ManyToOne(optional = false)` | JPA association | Must an Employee be linked to a Department? |
| `@JoinColumn(nullable = false)` | Join column in mapping metadata | Is `department_id` allowed to be SQL `NULL`? |
| `department_id BIGINT NOT NULL` | Database schema | Can any SQL write `NULL` into the column? |
| `FOREIGN KEY (department_id) REFERENCES departments(id)` | Database schema | Does a non-NULL FK value point to a valid Department? |
| `@NotNull` (Bean Validation) | Java value when validation runs | Is the `department` reference non-null? |

If `employee.department == null` in Java, a setter may still succeed; the error may be caught by a constructor, validation, the JPA provider, or the database on flush. The exact timing depends on configuration and the ID generation strategy.

If `department_id = 9999` has no matching department row, `NOT NULL` still passes; **FOREIGN KEY** is what rejects invalid reference data.

A `Department` can still have **zero Employees** even though every Employee requires a Department. A non-null FK on the many side does not guarantee that the one side has at least one element.

### An Optional Relationship

For example, an employee not yet assigned to a department during onboarding:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = true)
@JoinColumn(name = "department_id", nullable = true)
private Department department;
```

In this case `department_id` may be `NULL` in the schema, while the foreign key should still exist to validate assigned IDs.

Choose required or optional based on domain rules and actual lifecycle. If it is only required after a certain state (for instance, once `Employee.status = ACTIVE`), `nullable = false` across **all rows** may be too strict; state-dependent validation or an appropriate `CHECK` constraint may be needed.

## 8. Adding a New Employee: Who Gets Persisted First?

Suppose Department 10 already exists in the database.

```java
@Transactional
public void hireEmployee(Long employeeId, Long departmentId) {
    Department department = entityManager.find(
        Department.class, departmentId);

    if (department == null) {
        throw new IllegalArgumentException("Department not found");
    }

    Employee employee = new Employee(
        employeeId, "Lan", department);

    entityManager.persist(employee);
}
```

Because `department` is already a managed entity fetched from the database, calling `persist(employee)` can result in the SQL:

```sql
INSERT INTO employees (id, full_name, department_id)
VALUES (101, 'Lan', 10);
```

The `department_id` value is taken from the identifier of the referenced `Department`. **There is no need to call `persist(department)` again** for an existing, already managed Department.

When `persist(employee)` is called, the provider may queue the operation. The SQL `INSERT` is typically sent on flush or when needed (e.g., ID generation via `IDENTITY`). A successful write inside a transaction does not equate to a successful commit.

### When the Department Is Also New

If neither the department nor the employee has been saved yet:

```java
@Transactional
public void createDepartmentAndEmployee() {
    Department department = new Department(30L, "Research");
    Employee employee = new Employee(110L, "Mai", department);

    entityManager.persist(department);
    entityManager.persist(employee);
}
```

Even without enabling default cascading on `@ManyToOne`, this works when both are explicitly persisted within the same transaction and the provider can execute SQL satisfying valid FK constraints. With database-generated IDs, ID assignment and INSERT ordering must be handled appropriately by JPA/the provider.

If you only call:

```java
entityManager.persist(employee);
```

while `employee.department` is a **transient** Department that has not been persisted and there is no suitable cascade, the provider may report an error about referencing an unsaved transient entity. Do not expect a Java object with an ID to automatically qualify as a valid database row.

### Referencing by ID Without a SELECT

In some situations, you already know the Department ID and only want to assign the FK:

```java
Department department =
    entityManager.getReference(Department.class, departmentId);

employee.changeDepartment(department);
```

`getReference` can create a reference/proxy without immediately querying the database. It **does not guarantee** that the Department ID exists; if it does not exist, an error may appear when the reference is accessed or when the database checks the FK constraint. If you need a clear business error before writing, `find` or explicit verification is usually easier to control.

## 9. Changing Departments: An `UPDATE` on the FK-Holding Table

Suppose Employee 101 belongs to Department 10. When transferring to Department 20:

```java
@Transactional
public void transferEmployee(Long employeeId, Long newDepartmentId) {
    Employee employee = entityManager.find(
        Employee.class, employeeId);
    Department newDepartment = entityManager.find(
        Department.class, newDepartmentId);

    if (employee == null || newDepartment == null) {
        throw new IllegalArgumentException("Employee/Department not found");
    }

    employee.changeDepartment(newDepartment);
}
```

Because `Employee` is managed and `department` is a field on the owning side, JPA can generate:

```sql
UPDATE employees
SET department_id = 20
WHERE id = 101;
```

There is no need to delete and recreate the Employee. **Changing a many-to-one relationship** normally means **changing the FK value** on the many-side row.

If the mapping is bidirectional, a helper needs to synchronize the lists of the old and new Departments in Java. However, the FK data decision still comes from `employee.department`.

### Reassignment Differs from Modifying Department Contents

The two operations below have different meanings:

```java
employee.changeDepartment(otherDepartment);
```

→ May update `employees.department_id`.

```java
department.rename("Data Platform");
```

→ May update `departments.department_name`, not change the Employee's FK.

Changing the reference to a target entity does not automatically modify data fields of the target entity. This is the difference between **the relationship** and **the state of the referenced object**.

## 10. Removing the Link: Valid Only When the FK Is Nullable

If the department is optional, you can do:

```java
employee.changeDepartment(null);
```

and JPA can generate:

```sql
UPDATE employees
SET department_id = NULL
WHERE id = ?;
```

If the database has `department_id NOT NULL`, that SQL will be rejected. When business rules require every Employee to always have a Department, "removing" an Employee from the old Department must choose one of the valid actions:

- **Transfer** the Employee to another Department.
- **Delete** the Employee according to the proper deletion rules.
- **Change the workflow/schema** to allow an Employee to exist without a Department, if that is a new requirement.

With a required relationship, you should not invoke a `removeEmployee` method that sets `employee.department = null` and expect JPA to "automatically delete the child"; that can only happen when an appropriate orphan removal mechanism is in place, and its deletion impact must be clearly understood.

## 11. What Does `@OneToMany(mappedBy = "department")` Exactly Mean?

In the `Department` entity:

```java
@OneToMany(mappedBy = "department")
private List<Employee> employees = new ArrayList<>();
```

`mappedBy` is always the **relationship attribute name in the `Employee` entity**. Do not write:

```java
@OneToMany(mappedBy = "department_id") // Wrong if Employee does not have this field
private List<Employee> employees;
```

because `department_id` is the database column name, not the `Employee.department` field name.

In addition:

`mappedBy` makes Department the **inverse side** of the relationship, meaning the collection does not determine the FK value. When synchronizing this relationship, the provider looks at the owning side `Employee.department` to know which Department an employee belongs to.

For a bidirectional relationship, the code author must maintain consistency across the entire object graph:

```java
department.addEmployee(employee);
```

A good helper sets `employee.department = department`.

### Can `@OneToMany` Be Used Without `mappedBy`?

Yes, but that is **a different mapping style**: the collection can be the owning side and the provider may use a join table, or use `@JoinColumn` in a unidirectional relationship. It has different update behavior and SQL; it is not an equivalent variant obtained merely by dropping the `mappedBy` string.

In this lesson, the primary model is:

```text
Department (inverse collection)  ←  Employee (owning @ManyToOne)
                                          |
                                          +-- employees.department_id FK
```

Once `@ManyToOne` is chosen as the side holding the FK, avoid accidentally creating **two independent mappings managing the same relationship**.

## 12. Adding to a Collection Does Not Automatically Create a Child Entity

Two concepts must be distinguished:

1. **Creating a link** between Employee and Department.
2. **Transitioning a new Employee into the persistent state**.

If an Employee is not yet persistent, merely adding the object to `department.employees` **does not guarantee** an `INSERT`. With an inverse collection mapping and no default cascade:

```java
Department department = entityManager.find(Department.class, 10L);
Employee newEmployee = new Employee(200L, "Huy", department);

department.getEmployees().add(newEmployee);
// Does not implicitly persist newEmployee without cascade.
```

In the default design, you must:

```java
entityManager.persist(newEmployee);
```

or configure appropriate cascade on the relationship authorized to own the child's lifecycle.

**Cascade controls propagation of entity lifecycle operations; the owning side controls the foreign key value.** They solve two different problems.

## 13. Cascade in One-to-Many Relationships: Where Does It Belong?

By default, `@ManyToOne` does not cascade. This makes sense because one Department can be referenced by many Employees. When saving an Employee, automatically persisting, merging, or removing the entire Department usually does not reflect the true lifecycle.

For example, do not mechanically write:

```java
@ManyToOne(cascade = CascadeType.ALL)
@JoinColumn(name = "department_id")
private Department department;
```

When deleting an Employee, a `REMOVE` cascade may try to delete the Department while many other employees still reference it. The database FK may reject it; if not, it can still be wrong business behavior.

### If Department Truly Manages the Lifecycle of Employees

In another domain, the owner may be allowed to create/delete all children; in that case, you can configure cascade on the parent collection:

```java
@OneToMany(
    mappedBy = "department",
    cascade = {CascadeType.PERSIST, CascadeType.MERGE}
)
private List<Employee> employees = new ArrayList<>();
```

When persisting a new Department, cascade can persist new Employees in the collection. **However, the `employee.department` field on the owning side must still be assigned** so the FK is correct.

You can use `CascadeType.ALL` in an aggregate that truly owns the child lifecycle, but `REMOVE`, `DETACH`, and `REFRESH` behaviors must be decided very carefully. For employees with an independent HR history, cascading `REMOVE` from Department is usually not a sensible policy.

### Decision Table

| Business Question | Direction to Consider |
|---|---|
| Department is shared; Employee is managed independently | `@ManyToOne` with no cascade. |
| New children are created and managed entirely together with parent | `@OneToMany(cascade = PERSIST)` may be appropriate. |
| Deleting parent must delete all children per business rules | Consider `REMOVE` and/or orphan removal on the parent side, along with DB constraints. |
| Deleting one child must not delete parent | Avoid `CascadeType.REMOVE` from child `@ManyToOne` to parent. |
| Moving a child from one parent to another | Do not configure orphan removal in a way that treats a move as deleting the child. |

## 14. Orphan Removal Is Not the Same as the `@ManyToOne` Owning Side

Suppose a `PurchaseOrder` completely owns its `OrderLine` items, where each line has no meaning outside the order. The relationship can be:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderLine> lines = new ArrayList<>();
```

Here `orphanRemoval = true` means that when a line is removed from the owning relationship under the defined conditions, JPA can delete the line row from the database. It is different from setting the FK to `NULL`.

Do not apply this rule mechanically to `Department.employees`, because **an employee can transfer departments while remaining the same employee**, not an object to be deleted.

With `orphanRemoval = true`, `department.getEmployees().remove(employee)` can schedule the child for deletion; if immediately added to another Department, the result may fail or cause unexpected behavior. When a child can switch owners, design the lifecycle and relationship transfer explicitly.

## 15. Deleting a Department While Employees Remain: The Database Has the Final Say

If `employees.department_id NOT NULL` has a foreign key to `departments.id` and the Department still has employees, the SQL:

```sql
DELETE FROM departments WHERE id = 10;
```

is typically rejected by the database if children have not been handled. Business options:

1. **Disallow deletion** of a Department that still has Employees and show a clear business error.
2. **Transfer Employees** to another Department before deleting.
3. **Soft delete/deactivate** the Department to preserve history and links.
4. **Also delete Employees** if that matches ownership policy, data loss is acceptable, and cascade/transactions are properly configured.

Some databases support `ON DELETE CASCADE` or `ON DELETE SET NULL` on the FK. This is a **database** behavior, not identical to JPA's `CascadeType.REMOVE`. `ON DELETE SET NULL` is incompatible with a `NOT NULL` FK column. When the database cascades deletes itself, the persistence context managing related entities may temporarily not reflect all changes immediately, so transactions and contexts must be managed properly.

## 16. `fetch = LAZY` and the `EAGER` Default of `@ManyToOne`

According to JPA, `@ManyToOne` defaults to `fetch = FetchType.EAGER`. That means the provider must satisfy eager loading according to the corresponding rules; the specific SQL emitted may be a JOIN or an additional SELECT.

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "department_id")
private Department department;
```

Declaring `LAZY` is often useful when you want to control when the Department is accessed. However, `LAZY` on certain relationship types is a **fetch hint in JPA**, and the provider/proxy capability, bytecode enhancement, or configuration can affect execution.

Note that **fetch mode does not determine the owning side**: both `LAZY` and `EAGER` use the same `employees.department_id` FK.

### An Example Causing an N+1 Query

```java
List<Employee> staff = entityManager.createQuery(
    "select e from Employee e", Employee.class
).getResultList();

for (Employee employee : staff) {
    System.out.println(employee.getDepartment().getName());
}
```

Depending on the fetch plan, the first query may fetch N Employees, and then loading Departments triggers many additional SELECTs. When employees share the same Department, the first-level cache may reduce the number of queries; however, never assume a query is always optimal by default.

### Solution 1: JPQL `JOIN FETCH`

```java
List<Employee> staff = entityManager.createQuery(
    "select e from Employee e " +
    "join fetch e.department " +
    "where e.id between :fromId and :toId",
    Employee.class
)
.setParameter("fromId", 1L)
.setParameter("toId", 100L)
.getResultList();
```

This requests loading Department together with Employee via a fetch join. If the relationship is optional and you want to keep unassigned employees as well, use `left join fetch` instead of an inner join.

### Solution 2: Entity Graph

```java
EntityGraph<Employee> graph =
    entityManager.createEntityGraph(Employee.class);
graph.addAttributeNodes("department");

List<Employee> staff = entityManager.createQuery(
    "select e from Employee e", Employee.class
)
.setHint("jakarta.persistence.fetchgraph", graph)
.getResultList();
```

An entity graph lets you express fetch needs for a query without turning every mapping eager. The hint API uses the Jakarta namespace; legacy `javax.persistence` projects have the corresponding hint name.

### Solution 3: Projection When Only a Few Columns Are Needed

```java
List<Object[]> rows = entityManager.createQuery(
    "select e.id, e.fullName, d.name " +
    "from Employee e join e.department d",
    Object[].class
).getResultList();
```

If you only need the Department name for display, projection avoids loading the entire entity graph and is worth considering.

**Do not set every relation to EAGER to "fix N+1"**: widespread eager fetching can increase joins or queries and load unnecessary data. Measure actual queries and choose a fetch plan per use case.

## 17. Lazy References, Persistence Context, and Transactions

When `Employee.department` is declared `LAZY`, the provider may hold a proxy/reference to Department. Inside a transaction:

```java
@Transactional(readOnly = true)
public String lookupDepartmentName(Long employeeId) {
    Employee employee = entityManager.find(Employee.class, employeeId);
    if (employee == null) {
        throw new IllegalArgumentException("Employee not found");
    }
    return employee.getDepartment().getName();
}
```

Accessing Department inside an active persistence context gives the provider the opportunity to load the needed data. If the EntityManager is closed or the entity is detached while the relation is uninitialized, accessing the lazy field can throw `LazyInitializationException` (in Hibernate) or a similar error.

Example:

```java
Employee employee = loadAndReturnEmployee(); // transaction has already ended
String name = employee.getDepartment().getName(); // may fail with lazy error
```

The solution is to decide what data must be read **before** the transaction ends, using fetch joins/entity graphs or DTOs per use case. Returning entities directly from a REST API and letting a JSON serializer traverse every relation often causes lazy errors or uncontrolled queries.

### Object Identity

Within the same persistence context:

```java
Department a = entityManager.find(Department.class, 10L);
Department b = entityManager.find(Department.class, 10L);
System.out.println(a == b); // true within the same persistence context
```

A managed Department can be shared by multiple managed Employees. That does not mean the Employees are identical; each Employee has its own ID while their FKs may share the same value.

## 18. JPQL Queries by Association, Not by SQL Column Name

With the mapping:

```java
@ManyToOne
@JoinColumn(name = "department_id")
private Department department;
```

JPQL uses the **Java attribute name**:

```java
select e from Employee e where e.department.id = :id
```

do not write:

```java
select e from Employee e where e.department_id = :id
```

because `department_id` is a database column name, not an Employee property.

Common queries:

| Need | JPQL |
|---|---|
| All Employees in a Department | `select e from Employee e where e.department.id = :id` |
| Search by Department name | `select e from Employee e join e.department d where d.name = :name` |
| Load Employee and Department in one query | `select e from Employee e join fetch e.department` |
| Unassigned Employees (if optional) | `select e from Employee e where e.department is null` |
| Employee count per Department | `select e.department.id, count(e) from Employee e group by e.department.id` |

The provider may optimize `e.department.id = :id` to filter directly on the FK without a join, though the exact SQL depends on mapping/provider. When attributes of Department like `d.name` are needed, JOIN is the natural expression.

### With Spring Data JPA

```java
import org.springframework.data.jpa.repository.JpaRepository;
import java.util.List;

public interface EmployeeRepository
        extends JpaRepository<Employee, Long> {

    List<Employee> findByDepartmentId(Long departmentId);

    List<Employee> findByDepartmentName(String name);
}
```

Method names depend strictly on entity property names. If the relation property is named `department`, Spring Data can resolve `department.id` or `department.name` paths via derived queries. When names become ambiguous, an underscore can mark nested path boundaries, e.g., `findByDepartment_Id`. For complex queries, an explicit `@Query` is usually easier to maintain.

## 19. Adding Children in a Bidirectional Setup: The Right Sequence

Suppose a new Department is created and the application wants to add Employees in the same transaction:

```java
@Transactional
public void createDepartmentWithEmployees() {
    Department department = new Department(40L, "Platform");

    Employee first = new Employee(301L, "An", department);
    Employee second = new Employee(302L, "Binh", department);

    // When the Department mapping has collection helpers,
    // synchronize the collection per the bidirectional version's API.

    entityManager.persist(department);
    entityManager.persist(first);
    entityManager.persist(second);
}
```

If you only have a unidirectional Employee → Department mapping, the example does not need to update `department.employees`. If there is a bidirectional mapping, a helper must set both sides.

Conceptually, the SQL may look like:

```sql
INSERT INTO departments (id, department_name)
VALUES (40, 'Platform');

INSERT INTO employees (id, full_name, department_id)
VALUES (301, 'An', 40);

INSERT INTO employees (id, full_name, department_id)
VALUES (302, 'Binh', 40);
```

The provider is allowed to defer operations until flush and can order statements based on mapping, batching, and ID generation strategies. The order of `persist()` calls in source code is not a strict contract for every SQL ordering.

**The transaction unit** should cover both the department and the employees if business rules require all operations to succeed or roll back together.

## 20. Dirty Checking When Changing Only the Owning-Side Field

Inside an open transaction:

```java
Employee employee = entityManager.find(Employee.class, 301L);
Department target = entityManager.find(Department.class, 20L);

employee.changeDepartment(target);
```

If Employee is a managed entity, dirty checking at flush can detect the changed Department reference and generate `UPDATE employees SET department_id = 20`. There is no need to call `entityManager.merge(employee)` to force saving an already managed entity.

Distinct milestones:

```mermaid
sequenceDiagram
    participant S as Service
    participant PC as Persistence Context
    participant DB as Database
    S->>PC: find Employee and Department
    PC->>DB: SELECT if needed
    S->>PC: employee.changeDepartment(target)
    Note over PC: Reference in Java changed
    S->>PC: flush or transaction about to commit
    PC->>DB: UPDATE employees SET department_id = ?
    Note over DB: FK checked within transaction
    S->>DB: commit
```

- Changing a Java reference **does not necessarily** send SQL immediately.
- Flush sends changes to the database, **not yet** a commit.
- Commit confirms the transaction and can fail even if the preceding flush succeeded.
- Rollback discards uncommitted database changes, but Java objects are not automatically reverted to their previous state.

If Employee is **detached**, changing `employee.department` does not automatically emit SQL. You must re-fetch the managed instance or merge appropriately; `merge` returns a managed entity and does not turn the detached instance itself into a managed one.

## 21. When Multiple Fields Map the Same FK

Sometimes an API needs direct access to `departmentId` while still keeping the association:

```java
@Column(name = "department_id", insertable = false, updatable = false)
private Long departmentId;

@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "department_id")
private Department department;
```

In this design:

- `department` is the **source that writes the FK value**.
- `departmentId` only reads from the same column because it has `insertable = false, updatable = false`.
- If both mappings attempt to write `department_id`, the provider may report a repeated/duplicate column error.
- After changing the association in memory, the scalar property `departmentId` **is not guaranteed to synchronize immediately** to the new ID before flush/refresh.
- You must clearly pick one source of truth rather than setting both `departmentId` and `department` to two different values.

Do not overuse dual mappings just to avoid `getDepartment().getId()`; sometimes a DTO projection or an FK-based query solves the requirement more cleanly.

## 22. Composite Foreign Keys: When Department Has a Multi-Column ID

In multi-tenant systems, a Department may be identified by the pair `(tenant_id, department_code)`. When Employee references it, the FK also consists of two columns.

Illustrative SQL:

```sql
CREATE TABLE tenant_departments (
    tenant_id BIGINT NOT NULL,
    department_code VARCHAR(30) NOT NULL,
    display_name VARCHAR(100) NOT NULL,
    PRIMARY KEY (tenant_id, department_code)
);

CREATE TABLE tenant_employees (
    employee_id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    department_code VARCHAR(30) NOT NULL,
    full_name VARCHAR(150) NOT NULL,
    FOREIGN KEY (tenant_id, department_code)
        REFERENCES tenant_departments(tenant_id, department_code)
);
```

JPA can map this using `@JoinColumns`:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumns({
    @JoinColumn(
        name = "tenant_id",
        referencedColumnName = "tenant_id",
        nullable = false
    ),
    @JoinColumn(
        name = "department_code",
        referencedColumnName = "department_code",
        nullable = false
    )
})
private TenantDepartment department;
```

This example assumes `TenantDepartment` uses a corresponding `@EmbeddedId` or `@IdClass`. Both `tenant_id` and `department_code` on the Employee side **participate together** in the FK; a single column alone does not uniquely identify the Department.

If `tenant_id` is both an Employee scalar and part of the relationship FK, avoid two mappings writing the same column. You can use a read-only scalar mapping, design a derived key with `@MapsId` when the FK is part of Employee's ID, or structure the mapping otherwise to fit JPA and the schema.

**Tenant constraints still require authorization checks**: having tenant ID in a composite FK helps keep data within key boundaries, but does not replace authorization and tenant-scoped queries.

### If the FK Is Part of the Child's Primary Key

For example, an order line with PK `(order_id, line_no)`, where the owning field is `OrderLine.order`:

```java
@EmbeddedId
private OrderLineId id;

@MapsId("orderId")
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "order_id", nullable = false)
private PurchaseOrder order;
```

`@MapsId("orderId")` represents **derived identity**: the `orderId` component of the composite key is taken from the `order` relationship. This mechanism is useful when the same `order_id` column is both an FK and a PK component. It is unnecessary for ordinary `@ManyToOne` mappings; use it only when entity identity mapping requires it.

## 23. Indexing FKs and Understanding Query Patterns

An FK guarantees referential integrity, but **you cannot assume** every database automatically creates a separate index on the FK column. With a large Employees table and queries frequently filtering by Department:

```sql
SELECT id, full_name
FROM employees
WHERE department_id = 10;
```

you can consider:

```sql
CREATE INDEX idx_employees_department_id
ON employees(department_id);
```

An index speeds up department-based queries and can assist FK-related checks/operations depending on the database. However, it carries write and storage overhead, so base the decision on actual workload.

If the application frequently queries a department's employees by name and status, an appropriate composite index may be needed, though column order, data distribution, and execution plans must be evaluated for your database.

In JPA, `@Table(indexes = @Index(...))` can provide metadata during schema generation; for production environments using migrations, manage indexes in migration scripts.

### FK Does Not Imply `UNIQUE`

This is critical for many-to-one relationships. An FK like `employees.department_id` can repeat across thousands of employees; that is **correct**. The FK constraint ensures the target ID exists, whereas placing UNIQUE on a single-column FK would break many-to-one cardinality when multiple employees are allowed in the same Department.

## 24. Optimistic Locking When Changing Links

Suppose two requests simultaneously change Employee 301's department:

- Transaction T1 transfers the Employee to Department 10.
- Transaction T2 transfers the Employee to Department 20.
- Both read the same initial state.

If you need to detect lost updates, you can add `@Version` on **Employee**:

```java
@Version
@Column(name = "version", nullable = false)
private Long version;
```

The provider can use SQL such as:

```sql
UPDATE employees
SET department_id = ?, version = ?
WHERE id = ? AND version = ?;
```

When the version does not match, optimistic locking can detect the conflict and the transaction must handle/retry it appropriately.

**Changing the `Employee.department` association primarily updates Employee's state.** Do not assume Department's version increases merely because an Employee arrives or leaves, especially if Department's collection is the inverse side. If business rules limit the number of employees in a department, optimistic locking on Employee alone is usually insufficient; business constraints, locking/isolation, or a proper synchronized counting mechanism is required.

## 25. When Might `@ManyToOne` Not Use `@JoinColumn` Directly?

Although the common case places the FK on the child table, JPA also permits some associations to use a **join table**, such as a many-to-one mapped through a link table in special schemas. In that case, `@JoinTable` and corresponding join columns are needed.

This is a design exception; for one parent with many children in a standard schema, the model:

```text
employees.department_id -> departments.id
```

is usually simpler, easier to read, and easier to query. If an existing schema uses a link table, first determine whether that table serves a many-to-many relationship, historical data, or a special many-to-one rule; do not switch to `@JoinColumn` without evaluating the data and constraints.

Another case is a **foreign key referencing a non-PK unique column** via `referencedColumnName`. The database requires the target column to be an appropriate key/unique column, and mapping support may depend on the provider; using the target entity's PK is usually more predictable. If a business code is needed, you can map a separate UNIQUE code column while still using a technical PK as the FK to reduce coupling between the schema and mutable attributes.

## 26. Using `@ManyToOne` in REST APIs: Avoiding JSON Cycles and Hidden Queries

If Department has `List<Employee>` and Employee has `Department`, directly serializing entities:

```text
Department
  -> employees
      -> Employee.department
          -> Department.employees
              -> ...
```

can cause a JSON serializer to follow the relationship cycle, produce infinite/nested JSON, or trigger lazy loading outside a transaction.

The usual solution is to return API-specific DTOs:

```java
public record EmployeeResponse(
    Long id,
    String fullName,
    Long departmentId,
    String departmentName
) {}
```

In the service, fetch according to requirements and build DTOs while data is available. Having `@ManyToOne` does not mean you must return the entire Department or employees collection in the response.

For update APIs, accept `departmentId` instead of accepting a Department object with unclear managed/detached state:

```java
public record TransferEmployeeRequest(Long departmentId) {}
```

The service then validates the ID, loads the Department, and assigns the relation. This clearly separates **changing an FK link** from **modifying Department contents**.

## 27. Complete Practical Example with a Spring Service

Suppose the system has Departments 10 and 20. Business rules:

1. Create a new Employee belonging to an existing Department.
2. Transfer an Employee to another Department.
3. Disallow Employees without a Department.
4. Do not automatically delete the Department when deleting an Employee.

Entity mapping:

```java
// Owning side in Employee
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "department_id", nullable = false)
private Department department;
```

Illustrative service:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class EmployeeService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void hire(Long employeeId, String name, Long departmentId) {
        Department department = requireDepartment(departmentId);
        Employee employee = new Employee(employeeId, name, department);
        em.persist(employee);
    }

    @Transactional
    public void transfer(Long employeeId, Long departmentId) {
        Employee employee = em.find(Employee.class, employeeId);
        if (employee == null) {
            throw new IllegalArgumentException("Employee not found");
        }
        Department target = requireDepartment(departmentId);
        employee.changeDepartment(target);
    }

    @Transactional
    public void removeEmployee(Long employeeId) {
        Employee employee = em.find(Employee.class, employeeId);
        if (employee == null) {
            return;
        }
        em.remove(employee);
        // Does not delete the Department referenced by employee.
    }

    private Department requireDepartment(Long departmentId) {
        if (departmentId == null) {
            throw new IllegalArgumentException("Department is required");
        }
        Department department = em.find(Department.class, departmentId);
        if (department == null) {
            throw new IllegalArgumentException("Unknown department");
        }
        return department;
    }
}
```

This snippet uses the **unidirectional Employee → Department relationship** from Section 2. If the system adds a bidirectional collection, the service or domain methods must use helpers to keep the in-memory object graph synchronized. Do not mix simple `employee.changeDepartment(target)` calls with an inverse collection without defining a synchronization policy.

Typical SQL flow:

| Operation | SQL that may appear on flush |
|---|---|
| `hire(301, "An", 10)` | `INSERT INTO employees (..., department_id) VALUES (..., 10)` |
| `transfer(301, 20)` | `UPDATE employees SET department_id = 20 WHERE id = 301` |
| `removeEmployee(301)` | `DELETE FROM employees WHERE id = 301` |
| `requireDepartment(20)` | `SELECT ... FROM departments WHERE id = 20`, unless already in the persistence context |

Exception handling, transaction boundaries, validation, and concurrency must be handled according to the real application. In particular, verifying a Department exists when `find` runs does not completely eliminate the possibility of concurrent deletion before Employee insertion; the database FK must still exist to enforce referential integrity.

## 28. Common Mapping Errors

| Symptom | Possible Cause | What to Check |
|---|---|---|
| Adding Employee to `department.employees` leaves FK unchanged | Only modified the inverse collection, not `employee.department` | Assign the owning side and use bidirectional synchronization helpers. |
| `mappedBy = "department_id"` fails | `mappedBy` takes a Java field name, not an SQL column | Use `mappedBy = "department"`. |
| Unintended join table created | Unidirectional `@OneToMany` mapping or missing `mappedBy` compared to design | Check ownership and mappings on both sides. |
| `department_id` does not exist | Wrong `@JoinColumn(name)`, naming strategy, or schema | Inspect actual SQL/DDL. |
| `NOT NULL` violation on insert | `department` field is null, or SQL writes null to FK | Align domain logic, `optional`, `nullable`, and DDL. |
| Foreign key violation | Department does not exist or has not been properly persisted | Check target ID, transaction, and persist order. |
| Unsaved transient instance error | Employee references an unsaved new Department with no cascade | Persist the parent properly or manage cascade per domain rules. |
| Deleting Employee also deletes Department | Improperly configured `REMOVE`/`ALL` cascade on `@ManyToOne` | Remove deletion cascade from child to shared parent. |
| Cannot transfer Employee between Departments | `orphanRemoval` or helper treats detaching child as deletion | Re-examine child lifecycle ownership. |
| Query emits many SELECTs | EAGER/LAZY and fetch plan cause N+1 | Measure SQL; use join fetch, entity graph, or projection. |
| Accessing `getDepartment()` outside transaction fails with lazy error | Uninitialized proxy when context is closed | Load required data within transaction/DTO. |
| Repeated or huge JSON | Directly serializing bidirectional entity relationships | Use DTOs or intentional serialization configuration. |
| `@JoinColumn(unique = true)` causes duplicate key error | A Department can be referenced by only one Employee | Remove UNIQUE if the business relationship is many-to-one. |
| Having both `departmentId` and `department` causes duplicated column error | Two mappings both write the FK | Keep only one writable mapping; make the other read-only. |
| Changing inverse collection and expecting Department version to increment | Inverse collection is not the source of FK updates | Understand owner versioning and concurrency policy. |
| JPA mapping looks right but DB still allows null FK | Annotations were not migrated to `NOT NULL` | Check schema and clean up legacy data. |

## 29. When Adding `@ManyToOne` to an Existing Schema

Suppose Employees originally had no Department. Adding a mandatory relationship requires an appropriate sequence:

1. Add the `department_id` column initially nullable while legacy rows are unassigned.
2. Determine valid Departments for existing Employees based on business rules.
3. Backfill FK values and check for orphan values.
4. Add the FOREIGN KEY constraint and alter to `NOT NULL` after data is valid.
5. Update the entity with `@ManyToOne(optional = false)` / `@JoinColumn(nullable = false)`, services, and all import flows.
6. Control deployment order if multiple application versions access the same database concurrently.

PostgreSQL SQL example:

```sql
ALTER TABLE employees
ADD COLUMN department_id BIGINT;

-- Backfill based on verified business data.
-- UPDATE employees SET department_id = ... WHERE ...;

ALTER TABLE employees
ADD CONSTRAINT fk_employees_department
FOREIGN KEY (department_id) REFERENCES departments(id);

ALTER TABLE employees
ALTER COLUMN department_id SET NOT NULL;
```

If any Employee still has `department_id NULL`, the final step will fail. If `department_id` contains a non-existent ID, the FK constraint will fail. Changing Java annotations does not automatically clean up historical data or guarantee existing databases have the constraint.

In production projects, migrations via Flyway/Liquibase are generally preferable to relying on the provider's schema-update mode for every change.

## 30. Mental Checklist When Reading a `@ManyToOne` Mapping

When reading code:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "team_id", nullable = false)
private Team team;
```

answer in order:

1. **What is the many side?** The entity containing the `team` field: e.g., `Member`.
2. **What is the one side?** The referenced `Team`.
3. **Where does the foreign key live?** In the current entity's table, e.g., `members.team_id`.
4. **Who is the owning side?** The `Member.team` field.
5. **Is the relationship required or optional?** Check `optional` and schema `NOT NULL`; verify alignment with business rules.
6. **If there is a collection on Team, what does `mappedBy` point to?** `@OneToMany(mappedBy = "team")`.
7. **Which field changes a Member's Team?** Assign `member.team = targetTeam`; helpers update the collection if bidirectional.
8. **Who manages the lifecycle?** Determine cascade, orphan removal, and deletion policies independently of ownership.
9. **Where do queries access Team?** Choose a fetch plan to avoid N+1 and out-of-transaction lazy access.
10. **Does the database protect the link?** Verify actual FK, nullability, and indexes according to workload.

## 31. Frequently Asked Questions

### Is `@OneToMany` required in Team/Department?

No. Unidirectional `@ManyToOne` is a complete JPA mapping for many-to-one, using an FK in the many-side table. An inverse collection is only needed if you want to navigate from the one side to children in the object model.

### Does `@OneToMany(mappedBy = "department")` generate an FK column itself?

It reuses the existing owning mapping at `Employee.department`. The FK column is defined by `@JoinColumn` on the many side and the database schema. A unidirectional `@OneToMany` without `mappedBy` can lead to a different join-table structure.

### If Employee is already managed, do I need to call `repository.save(employee)` after changing Department?

Not required merely to synchronize a change on a managed entity within a transaction. JPA performs dirty checking and flushes appropriately. For detached or newly created entities, handle persist/merge/repository calls accordingly.

### Should `CascadeType.ALL` be used on `@ManyToOne`?

Usually not, especially when the one side is shared by multiple children. Cascading REMOVE may try to delete the parent when deleting a child. Configure cascade strictly according to **lifecycle ownership rules**, not for convenience when calling `persist`.

### Does `@ManyToOne` always trigger a JOIN when reading Employee?

No. JPA may only need the FK to represent the association and load Department only when needed, or eager-fetch depending on configuration. The SQL shape depends on the query, fetch mode, and provider. If Department is needed in a specific query, fetch join or entity graph is the right tool.

### Can `department_id` be changed by directly modifying `Department.id`?

Do not do this. `Department.id` is the target entity's identity; changing the ID of a managed entity is not how an Employee is transferred to another Department. The right way is to assign a **different Department entity** to `employee.department`.

### Must FKs be indexed?

Not every database automatically creates an index on an FK. Evaluate creating an index on `employees.department_id` if the application frequently filters Employees by Department or needs support for relationship operations at scale.

### What if `department_id` is nullable while `optional = false`?

The mapping expresses an inconsistent intent: JPA says the association is required, while the column is described as allowing SQL NULL. Providers may treat the metadata differently, and the database has its own live schema. Align both with business rules and actual constraints.

### If a Department is deleted, are Employees automatically deleted?

Not by default. That depends on JPA cascade, `orphanRemoval`, the FK's `ON DELETE` behavior, and service logic. In a typical Department–Employee relationship, deleting all employees along with a Department is likely wrong business behavior.

## 32. Key Takeaways

Mapping `@ManyToOne` is the natural way to represent **the many side holding the foreign key** in JPA:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "department_id", nullable = false)
private Department department;
```

A bidirectional relationship can add:

```java
@OneToMany(mappedBy = "department")
private List<Employee> employees = new ArrayList<>();
```

From these two declarations, clearly distinguish:

- **Owning side:** `Employee.department` determines the Employee row's FK value.
- **Inverse side:** `Department.employees` enables navigation and must be kept consistent in memory if the application uses both directions.
- **Persistence:** creating/deleting entities is separate; `persist`, cascade, and `orphanRemoval` are not synonymous with owning the foreign key.
- **Database:** `NOT NULL` ensures a non-empty FK; `FOREIGN KEY` ensures a valid reference; indexes support queries based on workload.
- **Queries and transactions:** changing a reference in Java can lead to an `UPDATE` on flush; fetch mode controls reading; commit/rollback determines the final persisted data.

When you properly understand **which side holds the FK**, you can explain why assigning `employee.department` updates the link, why modifying only the inverse collection may fail to write the FK, and why cascade or fetch configuration must be decided independently from the many-to-one mapping itself.
