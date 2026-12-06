# Testing Persistence, Transfer, and Deletion of Related Objects in JPA One-to-Many Relationships

A **one-to-many** relationship in JPA is more than declaring `@OneToMany` and `@ManyToOne`. In practice, operations such as **persisting a parent entity with its child entities**, **transferring a child entity from parent A to parent B**, **unlinking**, or **deleting a child entity** must be verified against actual database state, not just by inspecting in-memory collections.

A test like the following is not strong enough:

~~~java
department.getEmployees().add(employee);
assertEquals(1, department.getEmployees().size());
~~~

That assertion only proves a Java `List` contains an item. It **does not prove** the `employee.department_id` foreign key column was updated, an `INSERT` executed, or a transaction committed.

To test properly, distinguish three layers:

1. **Java object graph:** are references and collections consistent?
2. **JPA persistence context:** which entities are managed, which operations cascade, and when does flushing happen?
3. **Database:** are FKs, parent/child records, constraints, and transaction outcomes accurate when re-read from a separate context?

This lesson uses two models representing two very different business semantics:

- **Department – Employee (`Department` – `Employee`):** an employee can **transfer departments**; unlinking does not mean deleting the employee.
- **Sales Order – Order Line (`SalesOrder` – `SalesOrderLine`):** an order line's lifecycle depends on the order; removing a line from an order typically means **deleting the line** via `orphanRemoval = true`.

These two models must not mix deletion policies. Understanding the difference helps design tests matching real business semantics rather than merely checking annotations.

## 1. Define Data and Invariants Before Writing Tests

Suppose a department has many employees:

~~~text
department                      employee
-----------------------         ---------------------------------
id (PK)      1  <----------- N id (PK)
name                             full_name
                                 department_id (FK, nullable)
~~~

In this example:

- A department can have 0 to many employees.
- Each employee belongs to at most one department at a time.
- An employee may temporarily belong to no department.
- Transferring an employee from A to B means **updating the FK** of the existing employee record, not deleting the old employee and creating a new record.
- Deleting a department does not implicitly delete employees who belonged to it.
- Deleting an employee is an operation independent of unlinking the employee from a department.

Invariants to test:

| Operation | Expected Object Outcome | Expected Database Outcome |
|---|---|---|
| Create Department with Employee | Both sides reference each other accurately | Parent/child rows exist, FK points to parent |
| Transfer Employee A → B | A no longer holds employee, B holds employee, `employee.department == B` | Still **one** Employee row, same PK, FK changed from A to B |
| Unlink Employee from Department | Employee belongs to no department | Employee still exists, `department_id = NULL` |
| Delete Employee | Parent collection no longer has employee | Employee row `DELETED`, parent remains |
| Delete Department while keeping Employee | Employees are unlinked first | Parent deleted, employees still exist with `NULL` FK |
| Attempt assigning Employee to unsaved Department | May create Java object reference | Lifecycle must be handled properly; never save invalid FK |

In this model, the FK column allows `NULL` to support an "unassigned employee" state. If business rules require every employee to always belong to a department, the schema needs `NOT NULL`, and transfers must update directly from A to B without flushing an invalid intermediate state.

## 2. The Relationship-Owning Side Determines the Foreign Key

In a bidirectional JPA link:

~~~java
// Department (inverse side)
@OneToMany(mappedBy = "department")
private List<Employee> employees;

// Employee (owning side)
@ManyToOne
@JoinColumn(name = "department_id")
private Department department;
~~~

`mappedBy = "department"` points to the **Java field name** `Employee.department`, not the SQL table or column name.

Diagram:

~~~text
Department.employees
    @OneToMany(mappedBy = "department")
              |
              | inverse side
              v
Employee.department
    @ManyToOne
    @JoinColumn(name = "department_id")
              |
              | owning side
              v
employee.department_id
~~~

Changing `Employee.department` is the decisive action for JPA to update the FK. Adding an Employee only to `Department.employees` can make the in-memory collection look right while **failing to change the persisted relationship**.

Therefore, tests should always observe **the FK column after `flush()` and `clear()`** or re-read in a separate transaction. Asserting only `department.getEmployees().size()` is insufficient.

## 3. Practice Model: `Department` and `Employee`

The examples use Jakarta Persistence API (`jakarta.persistence` package), Java 17, and JUnit 5. In Spring Boot applications, `@DataJpaTest` can run repository/JPA-layer tests. The following Java classes live in package `com.example.hr.domain`.

### 3.1. `Department` Entity

~~~java
package com.example.hr.domain;

import jakarta.persistence.CascadeType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.OneToMany;
import jakarta.persistence.Table;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

@Entity
@Table(name = "department")
public class Department {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "name", nullable = false, length = 100)
    private String name;

    @OneToMany(
        mappedBy = "department",
        cascade = {CascadeType.PERSIST, CascadeType.MERGE}
    )
    private List<Employee> employees = new ArrayList<>();

    protected Department() {
        // Constructor for JPA.
    }

    public Department(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("Department name is required");
        }
        this.name = name;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public List<Employee> getEmployees() {
        return Collections.unmodifiableList(employees);
    }

    public void addEmployee(Employee employee) {
        Objects.requireNonNull(employee, "employee");
        employee.transferTo(this);
    }

    public void removeEmployee(Employee employee) {
        Objects.requireNonNull(employee, "employee");
        if (employee.getDepartment() == this) {
            employee.transferTo(null);
        }
    }

    // Internal helper, used by Employee.transferTo(...).
    void attachEmployee(Employee employee) {
        if (!employees.contains(employee)) {
            employees.add(employee);
        }
    }

    void detachEmployee(Employee employee) {
        employees.remove(employee);
    }
}
~~~

Notable points:

- `@OneToMany(mappedBy = "department")` is the inverse side.
- `cascade = {PERSIST, MERGE}` allows save/merge operations from Department to propagate to Employee appropriately.
- **No `CascadeType.REMOVE`** because deleting a department must not delete employees.
- **No `orphanRemoval = true`** because employees can unlink/transfer departments and continue existing.
- The collection exposes only an unmodifiable view so callers use helpers that keep both sides synchronized.

`CascadeType.MERGE` is included to illustrate a selective cascade policy. In many systems, `PERSIST` alone suffices; never enable `ALL` by default when child lifecycles do not depend on the parent.

### 3.2. `Employee` Entity

~~~java
package com.example.hr.domain;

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
@Table(name = "employee")
public class Employee {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "full_name", nullable = false, length = 150)
    private String fullName;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "department_id")
    private Department department;

    protected Employee() {
    }

    public Employee(String fullName) {
        if (fullName == null || fullName.isBlank()) {
            throw new IllegalArgumentException("Employee name is required");
        }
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

    public void transferTo(Department target) {
        if (this.department == target) {
            return;
        }

        Department previous = this.department;

        // Remove reference from the old collection.
        if (previous != null) {
            previous.detachEmployee(this);
        }

        // Update owning side; JPA relies on this field to write the FK.
        this.department = target;

        // Sync collection on the new side.
        if (target != null) {
            target.attachEmployee(this);
        }
    }
}
~~~

Here `department_id` allows `NULL`, so transferring to `null` carries the business meaning "unassigned," not deleting the Employee.

`transferTo(...)` updates all three relevant places in the object graph:

1. The old department's collection.
2. The `Employee.department` field (owning side).
3. The new department's collection.

Within a consistent persistence context, this method avoids having A still list the employee while Employee points to B.

**Scope limitation of the example:** the helper compares objects by reference `==` to illustrate managed entities within the same persistence context. In systems handling detached objects, proxies, or multiple persistence contexts, establish an explicit identity strategy and avoid mixing instances of the same record from different contexts in one domain operation.

### 3.3. Reference SQL Schema

PostgreSQL example:

~~~sql
CREATE TABLE department (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    name VARCHAR(100) NOT NULL
);

CREATE TABLE employee (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    full_name VARCHAR(150) NOT NULL,
    department_id BIGINT NULL,
    CONSTRAINT fk_employee_department
        FOREIGN KEY (department_id)
        REFERENCES department(id)
);

CREATE INDEX idx_employee_department_id
    ON employee(department_id);
~~~

The `employee.department_id` column represents the FK. There is no separate join table in this model.

If an application uses Hibernate schema generation, the ORM can generate equivalent SQL from the mapping; in production systems, controlled migrations are the standard way to ensure live schemas match the model.

## 4. Setting Up a JPA Integration Test Environment

### 4.1. Why Are Integration Tests Needed?

A pure unit test calling:

~~~java
Employee employee = new Employee("Lan");
Department department = new Department("Engineering");
department.addEmployee(employee);

assertSame(department, employee.getDepartment());
~~~

is useful for verifying Java helpers and invariants. Yet it **does not** exercise the JPA provider, SQL, FKs, or lifecycle callbacks.

To verify mappings and transactions, test in an environment with:

- A real JPA provider (Hibernate, EclipseLink...).
- `EntityManager`.
- Datasource/JDBC driver.
- Compatible database/schema.
- Suitable transaction manager.
- Test data setup and cleanup.

If the application runs PostgreSQL/MySQL/SQL Server in production, integration tests against the same DB family or Testcontainers reflect FK behavior, identity generation, constraints, and SQL ordering much better than H2 alone. H2 remains useful for fast feedback, yet never assume its dialect and constraints behave identically to production.

### 4.2. Choosing `@DataJpaTest` in Spring Boot

A basic test:

~~~java
package com.example.hr.persistence;

import com.example.hr.domain.Department;
import com.example.hr.domain.Employee;
import jakarta.persistence.EntityManager;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;

import static org.junit.jupiter.api.Assertions.*;

@DataJpaTest
class DepartmentMappingTest {

    @Autowired
    private EntityManager entityManager;

    @Test
    void basicJpaWiringIsAvailable() {
        Department department = new Department("Engineering");
        entityManager.persist(department);
        entityManager.flush();

        assertNotNull(department.getId());
    }
}
~~~

`@DataJpaTest` is a Spring Boot Test feature, not a standard JPA annotation. By default, many `@DataJpaTest` setups open a transaction per test and **roll back when the test finishes**.

This is good for test isolation. Remember, however: **a successful `flush()` inside a rolled-back test is not proof that data commits**. When a test must verify real commits, use an explicit transaction-control approach as shown later.

The example assumes entities lie within the application's scan scope and JPA/JUnit dependencies are present. Adjust entity scanning/test bootstrap if your package structure differs.

### 4.3. The `flush()` Then `clear()` Principle

Common pattern:

~~~java
entityManager.persist(department);
entityManager.flush();
entityManager.clear();

Department reloaded =
    entityManager.find(Department.class, departmentId);
~~~

- `flush()` forces the provider to synchronize pending SQL at that point.
- `clear()` detaches managed entities from the current persistence context so the subsequent `find` does not simply return the cached object from the first-level cache.
- `find(...)` after `clear()` lets you observe the mapping through a reload instead of checking only in-memory Java objects.

**Note:** After `clear()`, previously held objects become detached. When continuing to mutate data in the same test, fetch fresh managed entities with `find(...)`; do not keep mutating detached objects expecting JPA to save changes.

`flush()` followed by `clear()` still runs within the **same test transaction**. It improves verification of SQL/mappings, yet does not substitute for testing real commits and visibility from an independent transaction.

## 5. Testing Persisting a Department Together with New Employees

### 5.1. Testing `PERSIST` Cascade

Because `Department.employees` has `cascade = PERSIST`, persisting a new Department can also persist new Employees properly attached to the relationship.

~~~java
@Test
void persistDepartmentAlsoPersistsItsEmployees() {
    Department department = new Department("Engineering");
    Employee lan = new Employee("Lan");
    Employee minh = new Employee("Minh");

    department.addEmployee(lan);
    department.addEmployee(minh);

    // Verify object graph before persistence.
    assertSame(department, lan.getDepartment());
    assertSame(department, minh.getDepartment());
    assertEquals(2, department.getEmployees().size());

    entityManager.persist(department);
    entityManager.flush();

    Long departmentId = department.getId();
    Long lanId = lan.getId();
    Long minhId = minh.getId();

    assertNotNull(departmentId);
    assertNotNull(lanId);
    assertNotNull(minhId);

    entityManager.clear();

    Department dbDepartment =
        entityManager.find(Department.class, departmentId);

    Employee dbLan =
        entityManager.find(Employee.class, lanId);

    Employee dbMinh =
        entityManager.find(Employee.class, minhId);

    assertNotNull(dbDepartment);
    assertNotNull(dbLan);
    assertNotNull(dbMinh);

    assertEquals(departmentId, dbLan.getDepartment().getId());
    assertEquals(departmentId, dbMinh.getDepartment().getId());
    assertEquals(2, dbDepartment.getEmployees().size());
}
~~~

The test checks two categories of assertions:

- **Before saving:** helpers synchronized both sides in Java.
- **After flush/clear:** two Employees truly exist in the DB with FKs pointing to the expected Department.

### 5.2. Why Can `persist(department)` Alone Suffice?

In the snippet above, `PERSIST` cascade propagates from Department through the collection to new Employees. If that cascade is removed, calling `persist(department)` does not implicitly save employees; tests may see the parent saved while children are missing or encounter provider errors depending on the case.

An alternative without cascade is explicit persistence:

~~~java
entityManager.persist(department);
entityManager.persist(lan);
entityManager.persist(minh);
~~~

When deciding on cascade, inspect **lifecycle rules**. In a model where employees can change departments, `PERSIST` cascade from Department to Employee isn't necessarily wrong, yet many HR systems create Employees via a dedicated service and use the relationship purely as a reference; in that case no `PERSIST` cascade is needed.

### 5.3. Verifying Real Data via JPQL Queries

Do not rely only on counting the collection:

~~~java
Long count = entityManager.createQuery(
    "SELECT COUNT(e) FROM Employee e " +
    "WHERE e.department.id = :departmentId",
    Long.class
)
.setParameter("departmentId", departmentId)
.getSingleResult();

assertEquals(2L, count);
~~~

JPQL queries via the `Employee.department` property. The provider translates it to SQL using the `employee.department_id` FK.

If table/column names and annotations mismatch, flush or queries expose failures that `List` unit tests cannot catch.

## 6. Testing Moving an Employee from Department A to B

This is the most critical test when business rules allow "moving related objects."

### 6.1. Goal of the Transfer Operation

Initially:

~~~text
Department A (id=10)         Department B (id=20)
    |                             |
    v                             |
Employee E (id=100)               |
department_id = 10                |
~~~

After transfer:

~~~text
Department A (id=10)         Department B (id=20)
                                  |
                                  v
                             Employee E (id=100)
                             department_id = 20
~~~

Invariants:

1. Employee **keeps the same ID** 100.
2. No new Employee record is created.
3. FK `department_id` changes from 10 to 20.
4. Side A's collection no longer holds Employee.
5. Side B's collection holds Employee.
6. Employee's `department` points to B.
7. If the transaction rolls back, the FK must not retain the move as a committed change.

### 6.2. Testing Transfer with Managed Entities

~~~java
@Test
void transferEmployeeUpdatesOwningSideAndBothCollections() {
    Department from = new Department("Engineering");
    Department to = new Department("Product");
    Employee employee = new Employee("Lan");

    from.addEmployee(employee);

    entityManager.persist(from);
    entityManager.persist(to);
    entityManager.flush();

    Long employeeId = employee.getId();
    Long fromId = from.getId();
    Long toId = to.getId();

    entityManager.clear();

    // Fetch fresh managed entities; avoid mutating detached objects.
    Department managedFrom =
        entityManager.find(Department.class, fromId);

    Department managedTo =
        entityManager.find(Department.class, toId);

    Employee managedEmployee =
        entityManager.find(Employee.class, employeeId);

    managedTo.addEmployee(managedEmployee);

    // Test object graph in the persistence context.
    assertSame(managedTo, managedEmployee.getDepartment());
    assertFalse(managedFrom.getEmployees().contains(managedEmployee));
    assertTrue(managedTo.getEmployees().contains(managedEmployee));

    entityManager.flush();
    entityManager.clear();

    Employee reloaded =
        entityManager.find(Employee.class, employeeId);

    assertNotNull(reloaded);
    assertEquals(employeeId, reloaded.getId());
    assertEquals(toId, reloaded.getDepartment().getId());

    // Reload collections from DB.
    Department dbFrom =
        entityManager.find(Department.class, fromId);

    Department dbTo =
        entityManager.find(Department.class, toId);

    assertTrue(dbFrom.getEmployees().isEmpty());
    assertEquals(1, dbTo.getEmployees().size());
    assertEquals(
        employeeId,
        dbTo.getEmployees().get(0).getId()
    );
}
~~~

Because `@ManyToOne` is the owning side, changing `managedEmployee.department` is translated by JPA into a foreign key update on flush.

Equivalent SQL can look like:

~~~sql
UPDATE employee
SET department_id = 20
WHERE id = 100;
~~~

This is a **single-row `UPDATE`** semantically, not "DELETE E from A then INSERT a new Employee into B."

### 6.3. Asserting the Same ID After Transfer

Confirming the ID remained unchanged matters because if code took a "create new Employee in B, delete old Employee in A" shortcut, the system could accidentally break historical references to the old employee ID.

You can additionally verify:

~~~java
Long count = entityManager.createQuery(
    "SELECT COUNT(e) FROM Employee e WHERE e.id = :id",
    Long.class
)
.setParameter("id", employeeId)
.getSingleResult();

assertEquals(1L, count);
~~~

Also assert that A has 0 employees and B has 1 employee via independent queries if the use case calls for it.

## 7. Typical Bug: Modifying Only the Inverse Collection

Suppose an entity exposed a public mutator for its collection:

~~~java
Department a = entityManager.find(Department.class, aId);
Department b = entityManager.find(Department.class, bId);
Employee e = entityManager.find(Employee.class, employeeId);

// Mutate only the @OneToMany collections:
a.getMutableEmployees().remove(e);
b.getMutableEmployees().add(e);

// e.department is still a!
entityManager.flush();
~~~

`getMutableEmployees()` in that hypothetical snippet illustrates an anti-pattern; **our lesson's entity deliberately omits this API**.

Because `Department.employees` is the inverse side, editing collections without updating `Employee.department` leaves the object graph contradictory. The SQL FK may fail to change to B.

The right way is using a helper that sets the relationship on the owning side:

~~~java
b.addEmployee(e);
// or:
e.transferTo(b);
~~~

An integration test should reproduce the bug by reading the **FK from the database after flush/clear** rather than asserting only the sizes of the two collections.

### 7.1. `mappedBy` Is Not an SQL Column Name

Wrong:

~~~java
@OneToMany(mappedBy = "department_id")
private List<Employee> employees;
~~~

Right:

~~~java
@OneToMany(mappedBy = "department")
private List<Employee> employees;
~~~

`department` is the Java property in `Employee`; the SQL column sits on `@JoinColumn(name = "department_id")`.

## 8. Testing Unlinking Without Deleting the Employee

In the HR model, an employee can be unassigned from any department. Removing from Department means `employee.department_id = NULL`, with no `DELETE`.

### 8.1. Unlink Test

~~~java
@Test
void unlinkEmployeeKeepsEmployeeRow() {
    Department department = new Department("Support");
    Employee employee = new Employee("Minh");
    department.addEmployee(employee);

    entityManager.persist(department);
    entityManager.flush();

    Long departmentId = department.getId();
    Long employeeId = employee.getId();

    department.removeEmployee(employee);

    assertNull(employee.getDepartment());
    assertFalse(department.getEmployees().contains(employee));

    entityManager.flush();
    entityManager.clear();

    Employee reloaded =
        entityManager.find(Employee.class, employeeId);

    Department reloadedDepartment =
        entityManager.find(Department.class, departmentId);

    assertNotNull(reloaded); // Employee was not deleted.
    assertNull(reloaded.getDepartment());
    assertTrue(reloadedDepartment.getEmployees().isEmpty());
}
~~~

Because `Employee.department` allows `null`, JPA can update:

~~~sql
UPDATE employee
SET department_id = NULL
WHERE id = ?;
~~~

If the schema uses `department_id NOT NULL`, this operation is invalid. In that case business logic must **transfer directly to a new department** or delete the employee per policy, never flushing an intermediate "no-department" state.

### 8.2. Distinguishing Three Actions

| Action | Employee FK | Employee Record |
|---|---|---|
| Transfer A to B | From `A.id` to `B.id` | Kept |
| Unassign from all departments | Becomes `NULL` if allowed | Kept |
| Delete Employee | Row gone | `DELETED` |

Avoid naming methods `removeEmployee` without clarifying whether it means "remove from collection" or "delete record." In our model here, `Department.removeEmployee` is an **unlink**, not deleting the employee from the DB.

## 9. Testing Deleting an Employee While Keeping the Department

To permanently delete an employee, execute `remove` on a **managed entity** or run a suitable delete query/repository operation. Removing from the collection does not auto-delete because this model **does not use `orphanRemoval`**.

### 9.1. Explicit Deletion Test

~~~java
@Test
void deletingEmployeeDoesNotDeleteDepartment() {
    Department department = new Department("Operations");
    Employee employee = new Employee("Hà");
    department.addEmployee(employee);

    entityManager.persist(department);
    entityManager.flush();

    Long departmentId = department.getId();
    Long employeeId = employee.getId();

    // Keep object graph consistent before deletion.
    department.removeEmployee(employee);

    // Delete a managed entity.
    entityManager.remove(employee);

    entityManager.flush();
    entityManager.clear();

    assertNull(entityManager.find(Employee.class, employeeId));

    Department remaining =
        entityManager.find(Department.class, departmentId);

    assertNotNull(remaining);
    assertTrue(remaining.getEmployees().isEmpty());
}
~~~

Depending on how the provider orders SQL, nulling the FK before deletion may be optimized away or unnecessary; under a nullable-FK model, the end result remains Employee deleted and Department preserved.

**Do not enable `cascade = REMOVE` from Employee to Department.** Many employees can reference the same department; deleting one employee must not delete a shared department.

### 9.2. Why Does `remove` Differ from Mutating a Collection?

~~~java
department.removeEmployee(employee);
~~~

This is an association change; since `orphanRemoval = false`, the Employee record still exists.

~~~java
entityManager.remove(employee);
~~~

This is the JPA instruction to delete a specific entity. Tests should verify it with `find` after `flush/clear` or an independent query.

### 9.3. `remove` on a Detached Entity

If `entityManager.clear()` was called, the earlier `employee` object is now detached. Calling `entityManager.remove(employee)` directly on a detached entity is generally invalid usage. Re-fetch the managed entity:

~~~java
Employee managed =
    entityManager.find(Employee.class, employeeId);

if (managed != null) {
    entityManager.remove(managed);
}
~~~

Or use a repository delete-by-ID method per your framework's contract. Do not expect an old detached object to become managed automatically.

## 10. Testing Deleting a Department While Keeping Employees

The HR model chooses the policy: deleting a department keeps its employees and clears each person's FK to `NULL`.

If deleting a Department while employees still reference it, the database FK can block deletion because child rows still point to the Department. Because `REMOVE` cascade is off and DB `ON DELETE SET NULL` is not configured, the service must handle the links first.

### 10.1. Illustrative Service

~~~java
@Transactional
public void deleteDepartmentButKeepEmployees(Long departmentId) {
    Department department =
        entityManager.find(Department.class, departmentId);

    if (department == null) {
        return;
    }

    // Take a copy to avoid mutating the List while iterating.
    List<Employee> employees =
        new ArrayList<>(department.getEmployees());

    for (Employee employee : employees) {
        department.removeEmployee(employee);
    }

    entityManager.remove(department);
}
~~~

`@Transactional` here is Spring's annotation, not part of plain JPA. Import `java.util.ArrayList`, `java.util.List`, and service dependencies. Within one transaction, JPA can flush the FK updates and delete statements in an appropriate order; keeping the FK nullable and using a SQL transaction makes this model feasible.

If business rules require **forbidding deletion of a department that still has employees**, the policy differs: check employee count and reject the operation, paired with a DB restrict/`NO ACTION` FK. No single deletion policy fits every domain.

### 10.2. Testing the Outcome

~~~java
@Test
void deletingDepartmentKeepsEmployeesUnassigned() {
    Department department = new Department("Temporary");
    Employee employee = new Employee("Linh");
    department.addEmployee(employee);

    entityManager.persist(department);
    entityManager.flush();

    Long departmentId = department.getId();
    Long employeeId = employee.getId();

    department.removeEmployee(employee);
    entityManager.remove(department);

    entityManager.flush();
    entityManager.clear();

    assertNull(entityManager.find(Department.class, departmentId));

    Employee remaining =
        entityManager.find(Employee.class, employeeId);

    assertNotNull(remaining);
    assertNull(remaining.getDepartment());
}
~~~

Verifying both that **the parent was deleted** and **the child still exists** fully validates the policy.

## 11. Contrast Case: Parent Aggregate Owning Child Lifecycles

Not every one-to-many relationship allows moving children or detaching them while keeping them alive. With **SalesOrder – SalesOrderLine**:

- An order owns its order lines.
- Each order line only makes sense as part of an order.
- If a user removes a line from an order being edited, that line should be deleted from the database.
- A line from order A must not be arbitrarily moved to order B after being persisted, per this example's business policy.

In that case, `orphanRemoval = true` fits better.

### 11.1. Diagram

~~~text
sales_order                      sales_order_line
-----------------------          -------------------------------
id (PK)          1 <-------- N  id (PK)
code                              order_id (FK, NOT NULL)
                                  sku
                                  quantity
~~~

Unlike Employee, `SalesOrderLine` cannot exist when `order_id` is `NULL`.

### 11.2. `SalesOrder` Using Cascade and `orphanRemoval`

~~~java
package com.example.shop.domain;

import jakarta.persistence.CascadeType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.OneToMany;
import jakarta.persistence.Table;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

@Entity
@Table(name = "sales_order")
public class SalesOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "order_code", nullable = false, unique = true)
    private String orderCode;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private List<SalesOrderLine> lines = new ArrayList<>();

    protected SalesOrder() {
    }

    public SalesOrder(String orderCode) {
        if (orderCode == null || orderCode.isBlank()) {
            throw new IllegalArgumentException("Order code is required");
        }
        this.orderCode = orderCode;
    }

    public Long getId() {
        return id;
    }

    public List<SalesOrderLine> getLines() {
        return Collections.unmodifiableList(lines);
    }

    public void addLine(String sku, int quantity) {
        SalesOrderLine line = new SalesOrderLine(this, sku, quantity);
        lines.add(line);
    }

    public void removeLine(SalesOrderLine line) {
        if (lines.remove(line)) {
            line.detachFromOrder();
        }
    }
}
~~~

### 11.3. `SalesOrderLine` Requiring a Parent

~~~java
package com.example.shop.domain;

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
@Table(name = "sales_order_line")
public class SalesOrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private SalesOrder order;

    @Column(name = "sku", nullable = false, length = 50)
    private String sku;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    protected SalesOrderLine() {
    }

    SalesOrderLine(SalesOrder order, String sku, int quantity) {
        if (order == null || sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("Invalid order line");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }

        this.order = order;
        this.sku = sku;
        this.quantity = quantity;
    }

    void detachFromOrder() {
        this.order = null;
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }
}
~~~

`detachFromOrder()` is only called when the line is **removed from its containing collection**, and the `orphanRemoval = true` mapping asks for deleting the orphaned entity on flush. The line is not permitted to exist independently in the DB. This is not an API for reparenting an already persisted line.

### 11.4. Schema Constraints

~~~sql
CREATE TABLE sales_order (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_code VARCHAR(255) NOT NULL UNIQUE
);

CREATE TABLE sales_order_line (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL
        REFERENCES sales_order(id),
    sku VARCHAR(50) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0)
);
~~~

Here the FK is `NOT NULL`, matching the intent "an order line cannot exist independently."

## 12. Testing `orphanRemoval = true` When Removing a Line from an Order

### 12.1. Creating Two Initial Lines

~~~java
SalesOrder order = new SalesOrder("ORD-1001");
order.addLine("BOOK-01", 2);
order.addLine("PEN-02", 5);

entityManager.persist(order);
entityManager.flush();

Long orderId = order.getId();
Long removedLineId = order.getLines().get(0).getId();
Long keptLineId = order.getLines().get(1).getId();
~~~

Because `cascade = ALL` includes `PERSIST`, both lines are saved together with `order`. `SalesOrderLine.order` points to the right `SalesOrder` right from the constructor.

### 12.2. Removing a Line and Reloading from the DB

~~~java
@Test
void removingLineFromOrderDeletesOrphanedRow() {
    SalesOrder order = new SalesOrder("ORD-1002");
    order.addLine("BOOK-01", 2);
    order.addLine("PEN-02", 5);

    entityManager.persist(order);
    entityManager.flush();

    Long orderId = order.getId();
    Long removedLineId = order.getLines().get(0).getId();
    Long keptLineId = order.getLines().get(1).getId();

    // Remove only the first line from the aggregate.
    SalesOrderLine removed = order.getLines().get(0);
    order.removeLine(removed);

    assertEquals(1, order.getLines().size());

    entityManager.flush();
    entityManager.clear();

    SalesOrder reloaded =
        entityManager.find(SalesOrder.class, orderId);

    assertNotNull(reloaded);
    assertEquals(1, reloaded.getLines().size());
    assertEquals(
        keptLineId,
        reloaded.getLines().get(0).getId()
    );

    // Orphaned line was deleted, not merely unlinked.
    assertNull(
        entityManager.find(SalesOrderLine.class, removedLineId)
    );

    // Remaining line was not deleted.
    assertNotNull(
        entityManager.find(SalesOrderLine.class, keptLineId)
    );
}
~~~

This test evaluates all three criteria:

1. The in-memory collection shrank.
2. The removed line **is gone from the DB** after flush/clear.
3. The remaining line and main order still exist.

If you asserted only `order.getLines().size() == 1`, you could miss a broken `orphanRemoval` mapping that left the row undeleted.

### 12.3. `orphanRemoval` Differs from `CascadeType.REMOVE`

| Mechanism | Common Trigger | Example |
|---|---|---|
| `orphanRemoval = true` | Child entity detached from its owning relationship | `order.removeLine(line)` |
| `CascadeType.REMOVE` | Parent entity removed | `entityManager.remove(order)` cascades to remove lines |
| Without `orphanRemoval` | Detaching child normally only updates association | `department.removeEmployee(employee)` keeps Employee alive |
| Explicit deletion | Calling remove on managed child entity | `entityManager.remove(employee)` |

`CascadeType.ALL` includes `REMOVE`, yet the two mechanisms keep distinct semantics. When a parent fully owns children, both cascade and orphanRemoval often fit; when parent/child are independent and children can change parents, **do not enable `orphanRemoval` just because the collection has many items**.

## 13. Why Is Moving Children Dangerous When `orphanRemoval = true`?

Some write logic like:

~~~java
orderA.getLines().remove(line);
orderB.getLines().add(line);
line.setOrder(orderB);
~~~

expecting JPA to always interpret it as "move line from A to B." Yet in a model with `orphanRemoval = true`:

- Removing `line` from A's collection can mark `line` as an **orphan** and schedule deletion.
- Re-attaching `line` to B **does not guarantee** cancelling the scheduled deletion portably across providers.
- JPA does not define "reparenting" an orphaned entity as a universally safe operation.
- It can raise "deleted entity re-saved" errors, entity state exceptions, or unexpected SQL.

If business logic **permits transferring Employees between Departments**, use a non-orphanRemoval model, update the owning FK, and preserve the employee's identity.

If business rules dictate a `SalesOrderLine` cannot move from one order to another, **forbid reparenting** in the domain. If copying contents to a new order is needed, create a **new line with a new identity** while following business rules to delete/update the old line.

### 13.1. Testing the No-Transfer Rule

Rather than writing a test hoping the ORM fixes an orphan state, define the domain API without an arbitrary mutator for `SalesOrderLine.order`:

~~~java
// Do not expose:
public void setOrder(SalesOrder anotherOrder);

// Permit only:
order.removeLine(line); // line is deleted via orphanRemoval
otherOrder.addLine(sku, quantity); // new line
~~~

Tests should verify that business code **provides no path to transfer a persisted line** if that is a model invariant. Pick a reparenting model only if business rules genuinely demand it and the mapping is designed accordingly.

## 14. Testing Parent Deletion When `REMOVE` Cascade Is Enabled

In the `SalesOrder` model:

~~~java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<SalesOrderLine> lines;
~~~

Deleting an order is expected to delete all dependent lines too.

~~~java
@Test
void deletingOrderAlsoDeletesItsLines() {
    SalesOrder order = new SalesOrder("ORD-1003");
    order.addLine("BOOK-01", 1);
    order.addLine("PEN-02", 3);

    entityManager.persist(order);
    entityManager.flush();

    Long orderId = order.getId();
    Long firstLineId = order.getLines().get(0).getId();
    Long secondLineId = order.getLines().get(1).getId();

    entityManager.remove(order);
    entityManager.flush();
    entityManager.clear();

    assertNull(entityManager.find(SalesOrder.class, orderId));

    assertNull(
        entityManager.find(SalesOrderLine.class, firstLineId)
    );

    assertNull(
        entityManager.find(SalesOrderLine.class, secondLineId)
    );
}
~~~

When `sales_order_line.order_id` must reference an order via FK, the provider must delete children before deleting the parent in a constraint-compliant manner.

If using database `ON DELETE CASCADE` instead of ORM cascade, SQL and entity callbacks will differ. Never assume DB-level cascade and JPA cascade are the exact same mechanism.

## 15. Testing Rollback: A Successful Flush Can Still Lose All Changes

A test might call:

~~~java
entityManager.persist(order);
entityManager.flush();

assertNotNull(order.getId());
~~~

This only shows the operation synchronized inside the **current transaction**, not that it committed.

### 15.1. `@DataJpaTest` Normally Rolls Back by Default

In Spring Boot Test, test transactions typically roll back after the test, so data does not persist in a committed state once the test ends. The test can still re-read after `clear()` within the same transaction and see the row.

Important distinction:

~~~text
persist -> flush -> clear -> find (same transaction)
    |
    +-- verifies mapping/SQL inside transaction
    |
    +-- DOES NOT prove COMMIT

persist -> flush -> successful commit
    |
    +-- new context/transaction -> find
        |
        +-- verifies data persists after COMMIT
~~~

### 15.2. Testing Real Commits with `TransactionTemplate`

When you need to test committed data (such as deferred constraint errors or visibility in a new transaction), create an integration test without `@Transactional` on the test method and control transactions explicitly.

~~~java
@SpringBootTest
class DepartmentCommitIntegrationTest {

    @Autowired
    private PlatformTransactionManager transactionManager;

    @Autowired
    private EntityManager entityManager;

    @Test
    void employeeExistsAfterCommittedTransaction() {
        TransactionTemplate template =
            new TransactionTemplate(transactionManager);

        Long employeeId = template.execute(status -> {
            Department department = new Department("Finance");
            Employee employee = new Employee("Linh");

            department.addEmployee(employee);
            entityManager.persist(department);
            entityManager.flush();

            return employee.getId();
        });
        // template.execute(...) has finished the transaction
        // (committed successfully if no errors occurred).

        assertNotNull(employeeId);

        Boolean exists = template.execute(status ->
            entityManager.find(Employee.class, employeeId) != null
        );

        assertEquals(Boolean.TRUE, exists);
    }
}
~~~

This assumes matching Spring and JPA imports, and that the test does not run inside an outer enclosing transaction. In a typical `@SpringBootTest`, the injected `EntityManager` is a proxy bound to the active transaction. `TransactionTemplate` callbacks use the transaction manager to create valid boundaries.

If framework/test setup already opened an outer transaction, check propagation and actual configuration rather than blindly assuming callbacks always commit independently.

### 15.3. Testing True Rollbacks

One approach is using `TransactionTemplate` and explicitly marking rollback-only:

~~~java
TransactionTemplate template =
    new TransactionTemplate(transactionManager);

Long attemptedId = template.execute(status -> {
    Department department = new Department("Rollback Team");
    entityManager.persist(department);
    entityManager.flush();

    Long id = department.getId();
    status.setRollbackOnly();
    return id;
});

// First transaction rolled back when template returned.
Boolean exists = template.execute(status ->
    entityManager.find(Department.class, attemptedId) != null
);

assertEquals(Boolean.FALSE, exists);
~~~

This test illustrates that an ID may be allocated even though the row was never committed. Use an isolated test DB; do not assume sequences or auto-increments rewind allocated values after rollback.

## 16. Verifying Foreign Keys at the DB Layer Instead of Only the JPA Object Graph

For the `Employee.department` link, a native SQL query can confirm the physical FK:

~~~java
Object fk = entityManager.createNativeQuery(
    "SELECT department_id FROM employee WHERE id = :id"
)
.setParameter("id", employeeId)
.getSingleResult();
~~~

Numeric values returned by JDBC/providers may have different Java types across databases/drivers. To compare consistently, apply a controlled conversion such as `Number`:

~~~java
Long actualDepartmentId =
    fk == null ? null : ((Number) fk).longValue();

assertEquals(expectedDepartmentId, actualDepartmentId);
~~~

This technique fits when a test specifically needs to verify physical DB column names. For portable tests, JPQL:

~~~java
Long count = entityManager.createQuery(
    "SELECT COUNT(e) FROM Employee e " +
    "WHERE e.department.id = :departmentId",
    Long.class
)
.setParameter("departmentId", expectedDepartmentId)
.getSingleResult();
~~~

is usually enough to inspect the mapping.

When running a native query inside the same persistence context, call `flush()` first so SQL sees pending changes. Re-reading after `clear()` avoids confusion with old managed objects; a separate transaction is also required when the goal is verifying commit/visibility.

## 17. Concurrency and Multi-Transaction Testing

### 17.1. Two Concurrent Requests Moving One Employee

Suppose Employee E is in department A. Two requests:

~~~text
Transaction T1                      Transaction T2
-------------------------------     -------------------------------
Read E.department = A               Read E.department = A
Move E to B                         Move E to C
Commit                              Commit
~~~

Without concurrency handling, the outcome can be **last writer wins**, or one transaction hits a conflict depending on isolation/locking. Single-transaction tests cannot catch these risks.

To prevent *lost updates*, add optimistic locking:

~~~java
@Version
@Column(name = "version", nullable = false)
private long version;
~~~

Place `@Version` on `Employee` with a matching `version` column, then test two persistence contexts/transactions concurrently modifying the same Employee. One transaction can throw `OptimisticLockException` at flush/commit if the version changed.

Do not add `@Version` in code without updating the schema and handling the exception. Decide whether to retry or report the conflict to the user based on business rules.

### 17.2. Race-Condition Tests Must Not Rely on Arbitrary Sleeps

Concurrency tests require deterministic transaction boundaries and proper thread coordination; use latches/barriers or dedicated test tools so both transactions read before either commits. Results also depend on isolation levels, locking behavior, and DB versions.

Do not simply call `Thread.sleep(...)` and treat a passing run as proof against lost updates. Against production-like DBs, concurrency tests should observe exceptions/SQL and commit outcomes.

### 17.3. FKs and Concurrent Transactions

One request deleting a Department while another moves an Employee into it creates contention. DB foreign keys and transaction isolation form the final safeguard. If business rules state "closed departments accept no new employees," that is an additional invariant requiring checks against Department status and suitable locking/concurrency controls, not just `@ManyToOne`.

## 18. Pitfalls When Testing Collections and Dirty Checking

### 18.1. False Passes Caused by First-Level Cache

Example:

~~~java
department.addEmployee(employee);
assertTrue(department.getEmployees().contains(employee));
~~~

This is Java memory only. Even `entityManager.find(Employee.class, employee.getId())` can return the exact same managed entity from the first-level cache without issuing SQL.

A clearer way to observe:

~~~java
entityManager.flush();
Long id = employee.getId();
entityManager.clear();

Employee reloaded =
    entityManager.find(Employee.class, id);

assertEquals(
    expectedDepartmentId,
    reloaded.getDepartment().getId()
);
~~~

### 18.2. Forgetting to Synchronize the Owning Side

Bidirectional design bug:

~~~java
department.getEmployees().add(employee);
~~~

If the owning field `Employee.department` is not set, the FK may be wrong. Prevent this by exposing only `department.addEmployee(employee)` helpers and read-only collections.

### 18.3. Flushing in an Invalid FK State

If `department_id` is `NOT NULL` and code runs:

~~~java
employee.transferTo(null);
entityManager.flush(); // May fail NOT NULL.
employee.transferTo(otherDepartment);
~~~

an invalid intermediate state was sent to the DB. When transferring an employee between mandatory departments, assign `employee.transferTo(otherDepartment)` directly without flushing between temporary detachment and reassignment.

### 18.4. Using `orphanRemoval = true` on a Transferable Child Model

If `Department.employees` has `orphanRemoval` true, removing an Employee from A may schedule Employee deletion; attaching it to B does not guarantee cancelling that deletion. Tests must start by verifying **lifecycle policy**. For transferable employees, disable `orphanRemoval`; for order lines bound to orders, usually enable it.

### 18.5. Confusing New and Detached Entities

When a test calls `clear()`, all managed entities in that context become detached. If after `clear`:

~~~java
department.addEmployee(new Employee("Lan"));
entityManager.flush();
~~~

mutating the detached `department` will not synchronize automatically. Re-fetch the managed Department, then perform the operation and persist the new entity via cascade or explicitly. Do not call `merge` just to "make the test pass" without understanding `merge` semantics and its returned instance.

### 18.6. Replacing a Hibernate-Managed Collection with a New List

Example:

~~~java
this.employees = new ArrayList<>(newEmployees);
~~~

On a managed entity, the provider may use a persistent collection wrapper to track changes, especially with `orphanRemoval`. Replacing the collection reference wholesale can cause unexpected updates/deletions or ORM errors.

Prefer operating via helpers like `addEmployee`, `removeEmployee`, `addLine`, `removeLine`; avoid reassigning the collection field directly.

### 18.7. `equals()`/`hashCode()` Breaking Collections

An entity with a generated ID may lack an ID before persisting. If `hashCode()` relies on a mutable ID while the entity sits in a `HashSet`, once the ID is assigned the hash code changes, making `remove`/`contains` unpredictable.

These examples use `List` and default Java identity to focus on mapping. In real applications, equality must align with entity lifecycles, generated IDs, proxies, and collection semantics. Never auto-generate `equals()`/`hashCode()` across bidirectional associations, which risks recursion and unintended lazy loading.

## 19. Testing Constraint Errors and Deletion Policies

### 19.1. Deleting a Department Still Referenced by Employees

If FKs have not been cleared, calling:

~~~java
entityManager.remove(department);
entityManager.flush();
~~~

can be rejected by the database because `employee.department_id` still points to Department. That is usually the intended constraint behavior when `ON DELETE SET NULL` or DB cascade is absent.

Policy tests should verify the expected rule:

- **Restrict:** a department with employees cannot be deleted; the service throws a business error and the DB enforces the FK.
- **Unassign:** unlink employees from the department before deleting; Employees survive.
- **Cascade delete:** delete employees along with the department—rarely right for HR, though valid for tightly dependent aggregates.

Do not write assertions tied to exact database error message strings if tests may run across multiple dialects. Check the appropriate exception type and verify data state after transaction rollback per desired policy.

### 19.2. FK Errors Do Not Always Surface at `persist()`

Providers can defer SQL until flush/commit. Therefore:

~~~java
entityManager.persist(employee);
// FK might not be checked here yet.
entityManager.flush();
// SQL and constraints are normally checked here.
~~~

Some DBs support deferred constraints checked at commit. If testing "writing an invalid FK must fail," the test must know when constraints are enforced in the live DB configuration.

### 19.3. Do Not Keep Testing on a Broken Transaction After a Constraint Error

Once a flush fails due to FK/`UNIQUE`, the transaction may be marked rollback-only and the context is no longer reliable. Do not keep running assertions on the same transaction as if it were still healthy.

A test checking expected failures should end/roll back the transaction cleanly, then inspect state from a fresh context if needed. In Spring Test, isolate failure tests so expected exceptions do not poison subsequent assertions.

## 20. Building Meaningful Test Suites from Use Cases

Instead of writing dozens of repetitive tests, view coverage as a behavior matrix:

| Test Group | Initial Data | Operation | Minimum Assertions |
|---|---|---|---|
| Persist parent + children | New Department, 2 new Employees | add helper + persist parent | 2 Employee rows, same Department FK |
| Persist child referencing existing parent | Persisted Department | add new Employee + persist Employee | Valid FK, child ID assigned |
| Transfer | Employee in A, B exists | `transferTo(B)` | ID preserved, FK changed, both collections accurate |
| Unlink | Employee in A | `transferTo(null)` | Employee row kept, FK `NULL` |
| Delete child | Employee in A | unlink + `remove(employee)` | Employee gone, Department kept |
| Delete parent/keep child | A has Employee | unlink all + remove A | A gone, Employee kept |
| Cascade delete aggregate | Order has 2 lines | remove Order | Order + lines all gone |
| Orphan removal | Order has 2 lines | remove 1 line | Only 1 line `DELETED` |
| Rollback | Create A and Employee | flush then rollback | No committed rows |
| Concurrency | 2 transactions read same Employee | both transfer to B/C | Conflict/lock per expected policy |
| Invalid reference | Child points to invalid parent | persist/flush/commit | FK protects data |
| Read visibility | Uncommitted writer | read from another transaction | Matches chosen isolation level |

**Every test should have a clear business reason.** Variations across annotations, providers, and transactions belong when they uncover a real failure mode.

## 21. Structuring Test Data for Readability and Order Independence

A good test creates its own data:

~~~java
Department sales = new Department("Sales");
Department support = new Department("Support");
Employee employee = new Employee("An");

sales.addEmployee(employee);

entityManager.persist(sales);
entityManager.persist(support);
entityManager.flush();
~~~

Avoid hardcoded IDs like `1L`, `2L` because database sequences/identities increment across tests and rollbacks. Capture actual IDs:

~~~java
Long salesId = sales.getId();
Long supportId = support.getId();
Long employeeId = employee.getId();
~~~

Then `clear` and `find` by those exact IDs.

If tests share a database across runs, apply proper transaction rollbacks or cleanup. Tests altering schema state or committing data must clean up in FK order and never assume test method execution order.

### 21.1. Avoid Guessing Whole-Table Row Counts

If a test may share a DB, asserting:

~~~java
assertEquals(1L,
    entityManager.createQuery(
        "SELECT COUNT(e) FROM Employee e", Long.class
    ).getSingleResult()
);
~~~

can fail due to data created by other tests or fixtures. Instead, count scoped by Department ID or a test-specific business key:

~~~java
Long count = entityManager.createQuery(
    "SELECT COUNT(e) FROM Employee e WHERE e.department.id = :id",
    Long.class
).setParameter("id", targetDepartmentId)
 .getSingleResult();
~~~

When a test requires a completely clean table, ensure the database/schema is isolated and deterministically initialized.

## 22. Reading SQL and JPA State When a Test Fails

When an FK assertion fails, a useful investigation sequence is:

1. **Check the object graph:** what does `employee.getDepartment()` point to? What do collections A and B hold?
2. **Check the owning side:** was `Employee.department` updated?
3. **Check managed state:** were objects cleared/detached? Is the right EntityManager used?
4. **Check cascade:** was a new Employee persisted via cascade or explicit `persist`?
5. **Check transaction:** was the transaction begun, or marked rollback-only?
6. **Check flush:** was SQL actually emitted before the assertion?
7. **Check DDL:** are FK nullability, constraints, and column names right?
8. **Re-read after clear:** does a fresh read still show the error?
9. **Check commit:** does the test roll back by default or truly commit?
10. **Check provider/version:** do `orphanRemoval`, lazy loading, batching, and SQL ordering match configuration?

In Spring Boot/Hibernate, enable SQL and bind-parameter logging in **test environments** per your version's configuration. Do not log sensitive production data just to view SQL statements.

Tests here illustrate **intent and expected behavior**. Exact SQL syntax, statement counts, and execution timing may differ across Hibernate/EclipseLink, versions, dialects, batching, and flush modes; do not couple tests to exact SQL string order when business invariants can be verified more reliably via post-flush/clear state.

## 23. Practice Exercises

### Exercise 1: Spot the Weak Test

Given:

~~~java
Department department = new Department("Marketing");
Employee employee = new Employee("Huy");

department.addEmployee(employee);

assertEquals(1, department.getEmployees().size());
~~~

**Question:** Has this test proven Department and Employee were properly persisted in the database?

**Answer:** No. It only checked a Java collection. You must persist inside a transaction, flush/clear, reload Employee, and verify the FK points to Department. If verifying commits, run a real committing transaction and re-read from a separate transaction.

### Exercise 2: Transferring an Employee

Initially `Employee(id=50)` belongs to Department A. The application calls `employee.transferTo(B)` in a transaction with A and B managed.

**Question:** What should you assert after flush/clear?

**Answer:** Employee ID still equals 50, `department_id` equals `B.id`, collection A does not contain employee, collection B contains employee. Do not expect `DELETE` of old Employee and `INSERT` of a new Employee.

### Exercise 3: Unlinking an Employee from a Department

`Department.removeEmployee(e)` is called in a model without `orphanRemoval` and with a nullable FK.

**Question:** Is Employee deleted from the DB?

**Answer:** No. This is an unlink operation, typically updating `department_id = NULL`. To delete Employee, call `entityManager.remove(e)` or use an appropriate repository delete method.

### Exercise 4: Removing an Order Line from an Order

`SalesOrder.lines` has `orphanRemoval = true` and `cascade = ALL`. The service calls `order.removeLine(line)`.

**Question:** What assertion is stronger than `order.getLines().size() == 1`?

**Answer:** After `flush` and `clear`, `entityManager.find(SalesOrderLine.class, removedLineId) == null`; simultaneously the order and remaining lines still exist.

### Exercise 5: Moving an Order Line with `orphanRemoval`

The application removes a line from Order A and attaches the same line instance to Order B in the same transaction.

**Question:** Can this be treated as a safe reparenting operation in standard JPA?

**Answer:** No. The line may already be considered an orphan and scheduled for deletion. If business rules require moving children, design the association without `orphanRemoval` and update the owning side. If lines cannot transfer, create a new line or update contents per domain rules.

### Exercise 6: Test Passes Green Yet Database Is Empty Afterward

A `@DataJpaTest` calls `persist`, `flush`, `clear`, and `find`, and all assertions pass. After the test finishes, tables are empty.

**Question:** Is this a JPA bug?

**Answer:** Not necessarily. `@DataJpaTest` normally rolls back test transactions by default. Verifying mappings inside a transaction and verifying commits are two different test categories.

### Exercise 7: Desynchronized Bidirectional Sides

A developer mutates `Department.employees` and forgets `Employee.department`.

**Question:** Why is this hard to catch in unit tests yet easily exposed in integration tests?

**Answer:** The Java collection may hold the right employee, yet the owning side did not change so the DB FK is not updated. After `flush/clear` and reloading, the discrepancy becomes obvious.

### Exercise 8: Deleting a Department with Employees

Business rule: "Allow deleting a department without deleting employees."

**Question:** Should you enable `cascade = REMOVE` on `Department.employees`?

**Answer:** No. Transfer or unlink employees properly before deleting Department, with supporting FK/transactions; or configure an appropriate DB policy. `REMOVE` cascade risks deleting employee records against requirements.

## 24. Summary: Testing Must Observe Both Relationships and Lifecycles

~~~text
BUSINESS RULES
        |
        v
Choose one-to-many relationship style
        |
        +-- Can child change parents?
        |        |
        |        +-- Yes: no orphanRemoval;
        |        |        update owning FK, preserve ID
        |        |
        |        +-- No, dependent lifecycle:
        |                 may use orphanRemoval
        |
        v
Design bidirectional sync helpers
        |
        v
Persist / transfer / unlink / remove
        |
        v
Flush (synchronize SQL)
        |
        v
Clear (bypass first-level cache)
        |
        v
Find / JPQL / native SQL
        |
        v
Assert ID, FK, row counts, existence
        |
        v
If needed: verify commit/rollback
~~~

Key principles:

1. **`@ManyToOne` is usually the owning side** in bidirectional one-to-many links; `@OneToMany(mappedBy = "...")` is the inverse side.
2. **Modifying only the collection is insufficient**: helpers must sync `Employee.department` and both old/new parents' collections.
3. **Persistence tests** must confirm children were actually saved with accurate FKs, not just `id != null` or collection membership.
4. **Transfer tests** must confirm the child kept its ID, the FK switched to the new parent, and no duplicate row was created.
5. **Unlink and delete differ**: without `orphanRemoval`, unlinking does not automatically delete the child entity.
6. **`orphanRemoval = true` fits children whose lifecycle depends on the parent**; do not use it where children move across parents.
7. **`CascadeType.REMOVE` deletes by lifecycle**, chosen per business rules—never enabled merely because `@OneToMany` is present.
8. **`flush()` then `clear()` verifies persisted data** by avoiding confusion with the object graph/first-level cache, though it does not replace commit tests.
9. **Integration tests need real databases and constraints** to catch FK, SQL, transaction, and provider differences.
10. **Test rollbacks, concurrency, and real commits separately when needed**, rather than extrapolating from default rolled-back `@DataJpaTest` runs.

Well-tested one-to-many relationships do not stop at "how many items are in the collection?". They answer accurately: **which entities survive, whom the foreign key points to, whether identities are preserved, which records must be deleted, and which transaction owns the outcome**.
