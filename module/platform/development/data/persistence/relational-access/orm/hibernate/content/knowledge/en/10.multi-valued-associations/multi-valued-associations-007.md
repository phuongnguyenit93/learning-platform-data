# Synchronizing Both Sides Without Infinite Loops or Redundant Updates in Hibernate

## 1. The bidirectional association problem

In Hibernate, a bidirectional association allows navigating from entity A to entity B and back. For example, a `Department` contains many `Employee`s; each `Employee` in turn points back to its `Department`.

```java
class Department {
    List<Employee> employees;
}

class Employee {
    Department department;
}
```

These two fields are **two Java representations of the same business link**. A valid modification must keep them consistent:

```text
employee.getDepartment() == department

                ⇕ corresponds to

department.getEmployees().contains(employee)
```

If you modify only one side, the in-memory object graph can become contradictory: an employee points to department A while department B's collection still contains that employee. In some cases, mutating the wrong side even **fails to make Hibernate update the foreign key** in the database.

Another mistake is writing two methods that call each other:

```java
// WRONG ILLUSTRATION: two methods calling each other infinitely.
class Department {
    void addEmployee(Employee employee) {
        employees.add(employee);
        employee.setDepartment(this);
    }
}

class Employee {
    void setDepartment(Department newDepartment) {
        this.department = newDepartment;
        newDepartment.addEmployee(this);
    }
}
```

Calling `department.addEmployee(employee)` enters `employee.setDepartment(department)` and then returns to `department.addEmployee(employee)` with no termination condition. The result can be a `StackOverflowError`; if inserted multiple times before running out of stack, the collection also gets duplicate elements.

This lesson addresses two goals simultaneously:

1. **Correct model:** both Java sides stay synchronized with each other; changes are applied on the side managing the link (*owning side*).
2. **Clean operations:** helper methods do not infinitely recurse, do not re-edit already-correct state, and do not create extra associations or unnecessary SQL operations caused by improper mapping and lifecycle handling.

Do not interpret “synchronizing both sides” as “writing twice to the database”. With standard bidirectional mapping, Hibernate only needs **one side managing relationship data**, while the other side aids object-graph navigation.

## 2. Distinguishing the owning side and the inverse side

For a typical one-to-many / many-to-one relationship:

```mermaid
flowchart LR
    A["Department.employees\n@OneToMany(mappedBy='department')"]
    B["Employee.department\n@ManyToOne + @JoinColumn"]
    F["employees.department_id\nFOREIGN KEY"]
    P["departments.id\nPRIMARY KEY"]

    A -.->|"Inverse side"| B
    B -->|"Owning side"| F
    F --> P
```

`Employee.department` is the **owning side** because it manages the `employees.department_id` column. `Department.employees` has `mappedBy = "department"` and is the **inverse side**; it reflects the link from the opposite direction and does not own the foreign key.

Example:

```java
// Employee.java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "department_id")
private Department department;

// Department.java
@OneToMany(mappedBy = "department")
private List<Employee> employees = new ArrayList<>();
```

`mappedBy` takes the **Java property name** `department` on `Employee`, not the SQL column name `department_id`.

| Relationship kind | Side writing the link | Opposite side | Where relationship data is stored |
|---|---|---|---|
| `@OneToMany(mappedBy = "department")` / `@ManyToOne` | `Employee.department` with `@ManyToOne` | `Department.employees` | FK `employees.department_id` |
| Bidirectional `@ManyToMany` | Side declaring `@JoinTable`, e.g., `Student.courses` | Side with `mappedBy`, e.g., `Course.students` | Join table `student_course` |
| Unidirectional `@OneToMany` | Mapped collection is the link-managing side | No opposite Java side | Depends on mapping: join table or FK |
| Bidirectional `@OneToOne` | Usually side with `@JoinColumn` | Side with `mappedBy` | FK with unique constraint or matching schema |

In the one-to-many example, to transfer an employee to another department, modify **`Employee.department`**. If you only add the employee to `Department.employees` without changing this field, the database may still retain the old FK.

**Note:** “Owning side” is an ORM mapping management concept; it does not automatically define business ownership, access permissions, cascade, or entity deletion lifecycles.

## 3. Designing helper methods: single entry point, local operations do not call back

An easy-to-control practice distinguishes:

- **Public methods** that perform the complete relationship change.
- **Internal (local) methods** that update only one collection or one field, **without calling back** into the public helper.
- **A no-op guard** so repeated calls with the same link do nothing extra.

In the Department–Employee example, we let `Employee.changeDepartment(...)` handle shifting the link, while `Department.addEmployee(...)` simply delegates to that method.

### 3.1. `Department` entity

```java
package com.example.company;

import java.util.ArrayList;
import java.util.Collections;
import java.util.Iterator;
import java.util.List;
import java.util.Objects;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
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

    @Column(nullable = false, length = 120)
    private String name;

    @OneToMany(mappedBy = "department")
    private List<Employee> employees = new ArrayList<>();

    protected Department() {
        // Constructor for JPA.
    }

    public Department(String name) {
        this.name = Objects.requireNonNull(name);
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public List<Employee> getEmployees() {
        // Prevent callers from calling add/remove outside helpers.
        return Collections.unmodifiableList(employees);
    }

    public void addEmployee(Employee employee) {
        Objects.requireNonNull(employee, "employee");
        employee.changeDepartment(this);
    }

    public void removeEmployee(Employee employee) {
        if (employee != null && employee.getDepartment() == this) {
            employee.changeDepartment(null);
        }
    }

    // Updates only the collection; MUST NOT call employee.changeDepartment().
    void attachLocal(Employee employee) {
        for (Employee current : employees) {
            if (current == employee) {
                return;
            }
        }
        employees.add(employee);
    }

    // Updates only the collection; MUST NOT call employee.changeDepartment().
    void detachLocal(Employee employee) {
        Iterator<Employee> iterator = employees.iterator();

        while (iterator.hasNext()) {
            if (iterator.next() == employee) {
                iterator.remove();
                return;
            }
        }
    }
}
```

Notable points:

- `addEmployee` and `removeEmployee` are the public business operations.
- `attachLocal`/`detachLocal` are package-private internal methods; they **do not call back** to `addEmployee`/`removeEmployee` or `Employee.changeDepartment`.
- The example checks **Java reference identity** with `==` to avoid relying on `equals/hashCode` implementations during object-graph sync. For two managed entities in the same persistence context, one entity identity usually corresponds to the same managed instance.
- `Collections.unmodifiableList` stops external code from directly mutating collection structure through the getter, though it does not make the `Employee`s inside immutable.
- Iterating the collection like this is easy to follow, though it can initialize large lazy collections and incur high cost; performance is analyzed in Section 10.

### 3.2. `Employee` entity: the owning side that actually changes the FK

```java
package com.example.company;

import java.util.Objects;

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

    @Column(name = "full_name", nullable = false, length = 120)
    private String fullName;

    // Optional relationship in this example so unassigning is possible.
    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "department_id", nullable = true)
    private Department department;

    protected Employee() {
    }

    public Employee(String fullName) {
        this.fullName = Objects.requireNonNull(fullName);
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

    public void changeDepartment(Department next) {
        // State is already right: do not touch object graph.
        if (department == next) {
            return;
        }

        Department previous = department;

        // Remove reference from the old inverse side.
        if (previous != null) {
            previous.detachLocal(this);
        }

        // Update owning side: Hibernate reads the FK from this field.
        department = next;

        // Add reference to the new inverse side.
        if (next != null) {
            next.attachLocal(this);
        }
    }
}
```

This follows a “**mutate the owning side, reflect to the inverse side**” pattern:

```text
Employee.changeDepartment(next)
    |
    +-- if current == next: return
    |
    +-- previous.detachLocal(employee)
    |       (updates only the old collection)
    |
    +-- employee.department = next
    |       (updates owning side / foreign key)
    |
    +-- next.attachLocal(employee)
            (updates only the new collection)
```

There is no call to `Department.addEmployee` inside `Employee.changeDepartment`. Neither `attachLocal` nor `detachLocal` calls back to `changeDepartment`, so the call chain has a clear termination point.

### 3.3. Three relationship operations

**Adding a new employee to a department:**

```java
Department department = new Department("Engineering");
Employee employee = new Employee("Lan");

department.addEmployee(employee);

// Both Java sides are synchronized:
assert employee.getDepartment() == department;
assert department.getEmployees().contains(employee);
```

**Transferring to another department:**

```java
Department engineering = new Department("Engineering");
Department sales = new Department("Sales");
Employee employee = new Employee("Lan");

engineering.addEmployee(employee);
sales.addEmployee(employee);

// Expected result:
assert employee.getDepartment() == sales;
assert !engineering.getEmployees().contains(employee);
assert sales.getEmployees().contains(employee);
```

**Leaving a department in a model allowing null FK:**

```java
sales.removeEmployee(employee);

// Result:
assert employee.getDepartment() == null;
assert !sales.getEmployees().contains(employee);
```

In this example, `department_id` is nullable. If the business requires every employee to belong to a department, disallow `changeDepartment(null)`; instead, provide a transfer to a valid department or delete the employee according to its own rules. Do not expose a helper that sets null when the mapping sets `optional = false` and the FK column is `NOT NULL`.

### 3.4. Why shouldn't recursion just be blocked with a `boolean` flag?

A common patch is:

```java
boolean updatingAssociation;
```

and ignoring calls while `updatingAssociation == true`. Such a flag makes behavior hard to trace and can skip needed updates if code hits an exception or re-entrancy. A clearer approach is defining **one public operation** and **non-callback local methods**; then no recursion guard flag is needed.

## 4. Do not call setters on both sides independently

Another mistake is the service performing both steps manually without a consistent convention:

```java
// AVOID: business code manually mutating both the collection and owning field.
oldDepartment.getEmployees().remove(employee);
employee.setDepartment(newDepartment);
newDepartment.getEmployees().add(employee);
```

There are several problems:

- Getters might return a tracked Hibernate collection; direct mutation bypasses domain invariants.
- Operations are scattered; if one call is missed, the object graph becomes skewed.
- A setter with callback logic might mutate the collection a second time.
- If the collection is a `Set` with unstable `equals/hashCode`, `remove` can fail.
- If the association has `orphanRemoval`, removing from the collection can mean deleting the entity rather than merely transferring departments.

Call only a single command expressing the business intent:

```java
newDepartment.addEmployee(employee);
```

Or:

```java
employee.changeDepartment(newDepartment);
```

**Do not call both**, because the helper is already designed to maintain the invariant.

## 5. Impact on SQL: why does synchronizing both sides not write twice?

Suppose the schema is:

```sql
CREATE TABLE departments (
    id BIGINT PRIMARY KEY,
    name VARCHAR(120) NOT NULL
);

CREATE TABLE employees (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    department_id BIGINT,
    CONSTRAINT fk_employee_department
        FOREIGN KEY (department_id)
        REFERENCES departments(id)
);
```

With `@OneToMany(mappedBy = "department")` and `@ManyToOne`, **only one FK column** represents the link. When transferring an employee from department 10 to department 20, relationally only this is needed:

```sql
UPDATE employees
SET department_id = 20
WHERE id = 42;
```

In Java, the helper may perform three operations on the object graph (remove from old collection, change field, add to new collection), yet Hibernate detects the FK change via **`Employee.department`**.

Do not assume Hibernate must issue **two** SQL UPDATEs just because the helper updated both sides. Actual SQL count also depends on state tracking, `flush` timing, loaded collections, versioning, fetch strategy, and exact mapping.

### 5.1. Set relationships before `persist` to avoid redundant updates

For a new employee, assign the department **before persisting**:

```java
Department department = em.find(Department.class, departmentId);
Employee employee = new Employee("Lan");

department.addEmployee(employee);
em.persist(employee);

// The INSERT can usually include department_id right from the start.
```

If you persist the employee before attaching a department and then assign it afterward, depending on ID strategy and when Hibernate emits SQL, the ORM may have to insert the row first and update the FK afterward. When the relationship is mandatory and the FK is `NOT NULL`, creating an entity missing its link can also throw an error.

### 5.2. Guard to avoid repeated work when the value is unchanged

```java
employee.changeDepartment(department);
employee.changeDepartment(department);
employee.changeDepartment(department);
```

The check:

```java
if (this.department == next) {
    return;
}
```

prevents subsequent calls from touching Java state or collections. This reduces redundant work; **it does not promise** a fixed SQL count in every situation because Hibernate also tracks other fields and has its own flush strategies.

### 5.3. Multiple changes within the same transaction

```java
employee.changeDepartment(deptA);
employee.changeDepartment(deptB);
employee.changeDepartment(deptC);
```

If the entity remains managed and has not flushed, Hibernate normally uses the final state to synchronize the FK. However, if a query between calls triggers auto-flush or code calls `em.flush()` explicitly, the database may receive intermediate UPDATEs.

When the business logic knows the final destination, it is better to **determine deptC first and update once**. That is an application-level optimization independent of Hibernate's change coalescing.

## 6. Practical transaction example

Assume `EntityManagerFactory` is initialized and the persistence unit uses `RESOURCE_LOCAL`:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;

public final class DepartmentService {

    private final EntityManagerFactory emf;

    public DepartmentService(EntityManagerFactory emf) {
        this.emf = emf;
    }

    public void transferEmployee(
            Long employeeId, Long targetDepartmentId) {

        EntityManager em = emf.createEntityManager();

        try {
            EntityTransaction tx = em.getTransaction();

            try {
                tx.begin();

                Employee employee =
                        em.find(Employee.class, employeeId);

                Department target =
                        em.find(Department.class, targetDepartmentId);

                if (employee == null || target == null) {
                    throw new IllegalArgumentException(
                            "Employee or department not found"
                    );
                }

                // Update owning side + inverse side through one helper.
                target.addEmployee(employee);

                // Employee is managed; dirty checking writes changes.
                tx.commit();
            } catch (RuntimeException ex) {
                if (tx.isActive()) {
                    tx.rollback();
                }
                throw ex;
            }
        } finally {
            em.close();
        }
    }
}
```

Key points to understand:

1. `em.find(...)` returns a managed entity in the current persistence context if found.
2. `target.addEmployee(employee)` calls `employee.changeDepartment(target)` and synchronizes both sides in memory.
3. No need to call `em.persist(employee)` when employee is already managed.
4. No need to call `em.merge(employee)` when employee was just loaded via `find` in the same context.
5. Hibernate performs dirty checking and synchronizes the FK at the appropriate flush/commit point.
6. Close the transaction's entity manager after completion; do not hold onto managed entities to mutate them arbitrarily on another thread.

In Spring, transactions can be managed via `@Transactional`; the helper pattern stays identical:

```java
@Service
public class DepartmentAssignmentService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void transfer(Long employeeId, Long departmentId) {
        Employee employee = em.find(Employee.class, employeeId);
        Department department = em.find(Department.class, departmentId);

        if (employee == null || department == null) {
            throw new IllegalArgumentException("Not found");
        }

        department.addEmployee(employee);
    }
}
```

This Spring example assumes corresponding imports from `jakarta.persistence` and `org.springframework`. The injected `EntityManager` is framework-managed, so the service does not close it manually.

## 7. Distinguishing relationship synchronization from cascade

`mappedBy` identifies the FK-managing side; `cascade` decides which lifecycle operations propagate between entities.

Example:

```java
@OneToMany(
    mappedBy = "department",
    cascade = CascadeType.PERSIST
)
private List<Employee> employees = new ArrayList<>();
```

`CascadeType.PERSIST` can help persist new employees when persisting a department, but **does not transfer FK ownership** from `Employee.department` to the collection.

Wrong pattern:

```java
department.getEmployees().add(employee);
em.persist(department);

// If employee.department is not properly assigned,
// cascade persist does not turn the inverse collection into the owning side.
```

Right pattern:

```java
department.addEmployee(employee); // Updates both sides.
em.persist(department);           // PERSIST cascades if configured.
```

Do not enable `CascadeType.ALL` just to “skip calling persist”. It includes `REMOVE`, which can unintentionally cascade deletes when entities have independent lifecycles. Cascade must reflect true lifecycle ownership in the domain.

### 7.1. When is `orphanRemoval = true` used?

Another example is `Order` and `OrderLine`: each line item belongs to the lifecycle of an order and must be deleted if it no longer belongs to that order.

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<OrderLine> lines = new ArrayList<>();
```

In this model, removing an `OrderLine` from the collection can cause Hibernate to schedule a **DELETE on order_line**. This is completely different from an employee leaving a department while continuing to exist.

If you want to **move** a child between two parents in the same transaction, `orphanRemoval = true` can turn detaching from the old parent into a delete operation; do not mechanically apply “remove from old parent then add to new parent”. Determine whether child entities may be reassigned; with orphan removal, normally treat the child lifecycle as owned by the parent and disallow arbitrary reparenting.

### 7.2. Helper pattern for a child owned by the parent's lifecycle

```java
public void addLine(OrderLine line) {
    Objects.requireNonNull(line);
    if (!lines.contains(line)) {
        lines.add(line);
        line.setOrderInternal(this); // Updates only the owning field.
    }
}

public void removeLine(OrderLine line) {
    if (lines.remove(line)) {
        line.setOrderInternal(null); // Child is treated as orphan for deletion.
    }
}
```

This snippet assumes `OrderLine.setOrderInternal` does not call back to `Order.addLine`/`removeLine`, and `OrderLine.order` is mapped as `@ManyToOne`. This is lifecycle logic specific to composition; do not copy it verbatim for employee/department links.

## 8. Synchronizing both sides of `@ManyToMany`

In a many-to-many relationship, both sides hold collections. Unlike `@OneToMany`/`@ManyToOne`, the owning side is typically chosen explicitly via `@JoinTable`.

For example, a student enrolls in many courses, and a course has many students:

```text
students             student_courses             courses
+----+               +------------+-----------+   +----+
| id |<--------------| student_id | course_id |-->| id |
+----+               +------------+-----------+   +----+
```

Suppose we choose **`Student.courses` as the owning side**.

### 8.1. Mapping and helpers on the owning side

```java
package com.example.school;

import java.util.Collections;
import java.util.HashSet;
import java.util.Objects;
import java.util.Set;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.JoinTable;
import jakarta.persistence.ManyToMany;
import jakarta.persistence.Table;
import jakarta.persistence.UniqueConstraint;

@Entity
@Table(name = "students")
public class Student {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToMany
    @JoinTable(
        name = "student_courses",
        joinColumns = @JoinColumn(name = "student_id"),
        inverseJoinColumns = @JoinColumn(name = "course_id"),
        uniqueConstraints = @UniqueConstraint(
            name = "uk_student_course_pair",
            columnNames = {"student_id", "course_id"}
        )
    )
    private Set<Course> courses = new HashSet<>();

    protected Student() {
    }

    public Long getId() {
        return id;
    }

    public Set<Course> getCourses() {
        return Collections.unmodifiableSet(courses);
    }

    public void enroll(Course course) {
        Objects.requireNonNull(course);

        if (courses.add(course)) {
            // Updates only the inverse side in memory.
            course.attachStudentLocal(this);
        }
    }

    public void leave(Course course) {
        if (course != null && courses.remove(course)) {
            course.detachStudentLocal(this);
        }
    }
}
```

### 8.2. Inverse side updates only its local collection

```java
package com.example.school;

import java.util.Collections;
import java.util.HashSet;
import java.util.Objects;
import java.util.Set;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.ManyToMany;
import jakarta.persistence.Table;

@Entity
@Table(name = "courses")
public class Course {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToMany(mappedBy = "courses")
    private Set<Student> students = new HashSet<>();

    protected Course() {
    }

    public Long getId() {
        return id;
    }

    public Set<Student> getStudents() {
        return Collections.unmodifiableSet(students);
    }

    // Convenient entry point from Course -> Student direction:
    public void enrollStudent(Student student) {
        Objects.requireNonNull(student).enroll(this);
    }

    public void removeStudent(Student student) {
        if (student != null) {
            student.leave(this);
        }
    }

    // Mutates only the inverse collection; does not call student.enroll().
    void attachStudentLocal(Student student) {
        students.add(student);
    }

    void detachStudentLocal(Student student) {
        students.remove(student);
    }
}
```

Usage:

```java
Student student = em.find(Student.class, studentId);
Course course = em.find(Course.class, courseId);

student.enroll(course);
// Or course.enrollStudent(student); do not call both.

student.leave(course);
// Or course.removeStudent(student).
```

This pattern has the following properties:

- `Student.enroll`/`leave` govern changes on the **owning collection**.
- `Course.enrollStudent`/`removeStudent` delegate back to the owning side.
- `Course.attachStudentLocal`/`detachStudentLocal` only update the object graph without calling back.
- `Set.add`/`Set.remove` return whether the set changed; helpers do nothing further when the relationship already exists or does not exist.
- Unique constraint on the FK pair makes the database reject duplicate links from concurrent transactions or other writers.

**Condition of the example:** `Set` requires stable `equals/hashCode`. When both entities are loaded in the same persistence context without overriding equality, default reference comparison works for this simple example. In real applications, entities can be detached/merged, proxied, or handled across multiple contexts; design custom `equals/hashCode` fitting the lifecycle. Do not expect `Set` alone to handle all duplicate cases by database ID.

### 8.3. Mutating only the inverse side does not guarantee join table updates

```java
Course course = em.find(Course.class, courseId);
Student student = em.find(Student.class, studentId);

// Wrong in intent: touches only the inverse collection.
course.getStudents().add(student);
```

If the getter returned a mutable collection, this call could mutate the object graph without affecting join table ownership. In the example above the getter returns an unmodifiable view so the call is rejected; that is intentional to encourage using helpers.

Correct approach:

```java
course.enrollStudent(student);
```

This flows into `student.enroll(course)`, modifying the owning collection and syncing the inverse collection once.

### 8.4. Avoid cascade remove in many-to-many

A `Course` has many `Student`s and a student takes many courses. Deleting an enrollment should only delete **the link row in `student_courses`**, not delete students or courses.

Avoid declaring indiscriminately:

```java
@ManyToMany(cascade = CascadeType.ALL)
private Set<Course> courses;
```

`ALL` includes `REMOVE`; deleting a student could try to delete courses shared by other students. Usually you only need to manage links in the join table, while the lifecycles of `Student` and `Course` remain independent.

If a many-to-many association has its own attributes like `enrolledAt`, `status`, or `grade`, consider **turning the join table into an `Enrollment` entity** with two `@ManyToOne` links; then lifecycles, unique constraints, and link metadata are far easier to express.

## 9. Two kinds of “loops” to distinguish

### 9.1. Method call loops in helper methods

```text
Department.addEmployee(...)
    -> Employee.setDepartment(...)
        -> Department.addEmployee(...)
            -> ...
```

This is **method recursion**, which can trigger `StackOverflowError`. Prevent it by separating the public business API from local field/collection updates, plus guarding when the relationship has not changed.

### 9.2. Object graph traversal loops

Even with correct helpers, bidirectional entities can still cause loops when calling:

- `toString()`, especially if `Department.toString()` prints all employees and `Employee.toString()` prints its department back.
- `equals()`/`hashCode()` if computing across associations on both sides.
- JSON serialization when a library walks `department.employees[].department.employees[]...`.
- Mappers converting entities to DTOs recursively without bounds.

Example:

```java
@Override
public String toString() {
    return "Department{employees=" + employees + "}";
}
```

If `Employee.toString()` also prints `department`, logging can loop infinitely or trigger unexpected lazy queries.

With Lombok, do not apply `@Data` mechanically to entities with bidirectional associations. Consider `@ToString.Exclude` and `@EqualsAndHashCode.Exclude` on relationship fields, or implement equality/toString manually based on appropriate identity.

For REST APIs, prefer **DTOs** containing only the required response structure. When entity serialization with Jackson is truly required, options such as `@JsonManagedReference`/`@JsonBackReference` or `@JsonIdentityInfo` exist, though they address the **JSON object graph** and do not alter Hibernate's owning side or guarantee relationship consistency.

## 10. Avoiding redundant updates caused by structural and operational choices

### 10.1. Avoid mapping two independent owning relationships

Common mistake:

```java
// Employee: one FK-owning relationship.
@ManyToOne
@JoinColumn(name = "department_id")
private Department department;

// Department: an independent OneToMany mapping,
// lacking mappedBy linking to Employee.department.
@OneToMany
private List<Employee> employees;
```

Without `mappedBy`, Hibernate may interpret `Department.employees` as **a separate association**, often needing a join table depending on mapping. The result is two inconsistent representations of the relationship, extra DDL, or unintended DML.

Use:

```java
@OneToMany(mappedBy = "department")
private List<Employee> employees;
```

to indicate that both sides represent the same relationship and `Employee.department` is the source controlling the FK.

Do not use `insertable = false, updatable = false` arbitrarily to patch over two mappings writing to the same column. Those flags have specific uses in read-only/special mappings; for standard bidirectional `@OneToMany`/`@ManyToOne`, `mappedBy` is the right declaration.

### 10.2. Do not call `clear()` then `addAll()` when only a small part changed

```java
// Pattern prone to unnecessary collection operations:
department.getEmployees().clear();
department.getEmployees().addAll(newEmployees);
```

Even when most membership stays unchanged, replacing the entire collection can make the ORM treat many elements as removed/added, generating heavy DML or triggering unintended orphan removal. With `@ManyToMany`, collection type and mapping also influence how Hibernate deletes and inserts join table rows.

Compute **the actual delta** and only add/remove the links that changed. For instance, to enroll in a course, call `student.enroll(course)`; to leave, call `student.leave(course)`. Do not rebuild the entire set of courses from scratch when only one element changed.

### 10.3. `List`, `Set`, and ordering in the database

- `Set` expresses duplicate-free membership at the object collection level, but requires suitable `equals/hashCode`.
- `List` allows ordering and can hold the same element multiple times if helpers do not guard against it.
- `@OrderBy` requests sorting by column value on read; it does not necessarily store positional indices.
- `@OrderColumn` persists element positions; inserting/removing/moving elements can make Hibernate update extra order indices in the table.

If the domain does not require persisting physical order, do not automatically add `@OrderColumn` just because you used `List`.

With `@ManyToMany`, a properly mapped `Set` with stable equality is usually convenient for adding/removing individual link pairs; verify actual SQL for your Hibernate version/dialect and data model before drawing performance conclusions.

### 10.4. Helpers can trigger lazy collection loading

In the Department–Employee example:

```java
previous.detachLocal(employee);
next.attachLocal(employee);
```

If `previous.employees` or `next.employees` is not yet initialized, iterating the collection to check/remove/add can force Hibernate to load elements from the database. For a department with hundreds of thousands of employees, this can be a huge cost even though the FK UPDATE SQL needs only one row.

There are three design directions depending on requirements:

1. **Small object graph needing bidirectional navigation in the same transaction:** use full bidirectional sync helpers as shown.
2. **Very large collection, primarily queried:** consider a unidirectional `Employee.department` model; when needing the employee list, use paginated queries instead of keeping `Department.employees`.
3. **Need optimization when one side is unloaded:** design a strategy that adjusts only known state under a clear consistency policy, avoiding touching huge inverse collections; understand Hibernate collection behavior and query/flush timing. Do not simply skip in-memory synchronization while code in the same transaction still depends on that collection.

Checking `Hibernate.isInitialized(...)` and skipping inverse collection updates without a clear policy can leave the object graph inconsistent from the perspective of business code. If this kind of optimization is needed, revisit the API/domain model rather than adding an ad-hoc conditional.

### 10.5. Avoid fetching the entire collection just to check one element

For instance, checking “is the student already enrolled in course X?” does not need to initialize all of `student.courses`. For very large collections, query directly:

```java
boolean enrolled = !em.createQuery(
        """
        select s.id
        from Student s
        join s.courses c
        where s.id = :studentId and c.id = :courseId
        """,
        Long.class
    )
    .setParameter("studentId", studentId)
    .setParameter("courseId", courseId)
    .setMaxResults(1)
    .getResultList()
    .isEmpty();
```

Checking state in the database does not replace concurrency protection: two requests can still both see “not enrolled” and then both insert. A unique constraint on the `(student_id, course_id)` pair plus exception handling is the final safeguard.

## 11. `equals()/hashCode()` and entities in a `Set`

Using `Set` does not automatically eliminate all logical duplicates. Java relies on element `equals` and `hashCode`; Hibernate entities also have a **transient → managed → detached** lifecycle and can be represented by proxies.

A dangerous pattern is computing hash from an auto-generated ID:

```java
@Override
public int hashCode() {
    return Objects.hash(id);
}
```

If an entity is placed in a `HashSet` while `id == null`, and after `persist` Hibernate assigns an ID, the hash can change. Then `set.contains(entity)` or `set.remove(entity)` may fail to find the element in its original bucket.

Likewise, do not include bidirectional collections inside `equals/hashCode`, as doing so can trigger recursion and lazy association loading.

Options to consider:

- Use a natural key that is **immutable, genuinely unique, and available at object creation** if the domain has one.
- For auto-generated surrogate IDs, design equality so missing IDs or hash changes do not break collections; implementations must account for proxies and inheritance.
- If the object graph only manipulates managed instances within a single context, reference-based guards can be used for helpers as in the `Department` example.
- Do not assume entities from two different sessions are always the same Java object.

There is no single `equals/hashCode` recipe right for every entity; choose based on the model and lifecycle.

## 12. Transactions, persistence contexts, and consistency

Both sides of an association should be modified within the **same unit of work** and on entities belonging to an appropriate persistence context.

For a managed employee:

```java
Employee employee = em.find(Employee.class, employeeId);
Department target = em.find(Department.class, departmentId);

target.addEmployee(employee);
```

Hibernate tracks changes in the context, then synchronizes at `flush` or `commit`. Thus:

- No need to call `em.merge(employee)` when employee is already managed in the same context.
- No need to call `em.persist(employee)` to save an FK change on an existing managed employee.
- Avoid calling `em.flush()` repeatedly after every helper call when the transaction can end with an appropriate commit.
- If a transaction rolls back, database changes are rolled back; however, Java objects in memory may still hold the assigned values. Do not continue treating that object graph as authoritative database state after a rollback.

### 12.1. Entities from two different persistence contexts

Suppose `Department` is read in `EntityManager A`, `Employee` is read in `EntityManager B`, and they are wired directly together:

```java
Department fromA = emA.find(Department.class, departmentId);
Employee fromB = emB.find(Employee.class, employeeId);

// Do not arbitrarily combine managed entities from two contexts.
fromA.addEmployee(fromB);
```

The two entities are managed by two different contexts. Mixing an object graph across contexts makes management state and lifecycles unpredictable; mutating the collection in `emA` does not mean `emB` is synchronized the way the application expects.

Pass **IDs** into the unit of work, then load the required entities inside the same entity manager/transaction to modify relationships. If detached entities must be handled, enforce explicit `merge` rules and remember that `merge` returns **a new or existing managed instance in the target context**; the original detached entity does not become managed.

### 12.2. Do not share a Session/EntityManager across threads

`EntityManager`/`Session` is not designed for concurrent use across threads. Even if helpers prevent recursion well, a managed object graph remains tied to its original context. An asynchronous worker should receive IDs or DTOs, open/obtain its own transaction and context, and reload entities.

### 12.3. Concurrent updates require a dedicated policy

Two transactions may concurrently transfer the same employee to two different departments. Helpers maintain synchronization **within each context**, but do not prevent cross-transaction conflicts:

```text
Transaction A            Transaction B
  load Employee #7         load Employee #7
  assign Department 10     assign Department 20
  commit                   commit
```

`@Version` on `Employee` can be used to detect certain concurrent updates:

```java
@Version
private Long version;
```

When Hibernate checks version in UPDATE, the losing transaction can receive an optimistic locking exception. The application must define an error or retry policy. Do not rely on updating `Department.employees` automatically incrementing Department's version in a way sufficient to protect every membership invariant; critical concurrency rules must be designed and verified explicitly.

## 13. Anti-patterns and fixes

| Anti-pattern | Why it is a problem | Proper design |
|---|---|---|
| `addChild()` calls `setParent()`, and `setParent()` calls `addChild()` | Causes infinite recursion or duplicate inserts. | Single public operation; local methods without callbacks. |
| Mutating only `parent.children` when `mappedBy` points to `child.parent` | Inverse side does not own the FK. | Update `child.parent` and sync collection if needed. |
| Mutating only `child.parent` in a bidirectional model then immediately reading loaded `parent.children` | Java object graph may be inconsistent. | Use helper updating both sides, or use a suitable unidirectional model. |
| Calling both `parent.addChild(child)` and `child.setParent(parent)` | Redundant work and callback coupling. | Call only one guarded entry point. |
| Missing `mappedBy` for bidirectional `@OneToMany` | ORM may create a second association, join table, or unintended DML. | Map inverse side with exact Java field name on owning side. |
| `clear()` whole collection then `addAll()` | Can trigger heavy DELETE/INSERTs or unwanted orphan removal. | Add/remove only actual changes. |
| Using `@OrderColumn` when persisted order is not needed | Reordering may emit extra position UPDATEs. | Use only when order is business data. |
| Using `Set` with hash based on post-persist generated ID | Changing hash causes `remove/contains` failures. | Design lifecycle-stable equality. |
| Applying `@Data` to entities with both associations | `toString`/`equals`/`hashCode` may recurse or hit lazy proxies. | Exclude associations from object methods; use DTOs for JSON. |
| Placing `CascadeType.REMOVE` on `@ManyToMany` | Unlinking risks deleting shared entities. | Delete join rows; keep lifecycles of both entities separate. |
| Using `orphanRemoval = true` and arbitrarily moving children between parents | Child may be scheduled for DELETE. | Only use orphan removal when parent truly owns child's lifecycle. |
| Persisting child entity before assigning mandatory FK | Can INSERT without FK then UPDATE, or fail NOT NULL. | Set relationship before persisting. |
| Calling `merge`/`persist` after every setter on managed entities | Redundant and obscures persistence context semantics. | Rely on dirty checking inside a valid transaction. |

## 14. Workflow for designing a bidirectional association

When building a new multi-valued association, follow these steps:

1. **Determine cardinality and lifecycle:** one-to-many or many-to-many, whether children can exist independently, and whether parents can change.
2. **Identify the owning side:** where the FK lives or which side owns the join table. Declare `mappedBy` on the inverse side with the exact Java property name.
3. **Define object-graph invariants:** when adding, transferring, or removing a link, what state must both sides reflect.
4. **Pick one public entry point per operation:** such as `changeDepartment`, `enroll`, `leave`. Internal helpers mutate only their own field/collection without callbacks.
5. **Add no-op guard and previous-state cleanup:** if the relationship already matches, return early; when transferring parents, detach from old inverse, update owning field, and attach to new inverse.
6. **Choose appropriate collection and equality:** `List`, `Set`, ordering needs, and `equals/hashCode` stability.
7. **Pick cascade/orphanRemoval by lifecycle:** do not use them to work around failing to synchronize the owning side.
8. **Keep transaction boundaries clean:** entities being updated should belong to the same persistence context; handle concurrency with locks/constraints/versioning per business rules.
9. **Watch performance on large collections:** helpers can initialize lazy collections; when only updating a single FK, a unidirectional model or paginated query is sometimes better.

## 15. Practice exercises

**Exercise 1 — Identifying recursion.** Write two methods `Department.addEmployee` and `Employee.setDepartment` that call each other, trace the call stack, then refactor into the single public entry point pattern with local helpers.

**Exercise 2 — Owning side.** Create a Department and two Employees, map `@OneToMany(mappedBy = "department")` and `@ManyToOne`. Perform an employee transfer; explain why `Employee.department` determines `employees.department_id`.

**Exercise 3 — No-op.** Call `employee.changeDepartment(sameDepartment)` multiple times. Identify which logic must return immediately and why.

**Exercise 4 — Mandatory relationship.** Change `Employee.department` to `optional = false` and FK `nullable = false`. Redesign the API to only allow transferring departments or deleting employees, without an unassign operation.

**Exercise 5 — Many-to-many.** Create `Student` and `Course` entities with a join table. Implement `enroll/leave` on the owning side and delegating methods on the inverse side, avoiding infinite callbacks. Explain why a unique constraint on the FK pair is still necessary.

**Exercise 6 — Orphan removal.** Define `Order`/`OrderLine`, clarifying why removing an order line from a collection differs from transferring an employee to a new department.

**Exercise 7 — Large collection.** Suppose a Department has 200,000 Employees. Evaluate the cost of `previous.detachLocal(employee)` and `next.attachLocal(employee)`, then propose a query API or unidirectional model for changing only the FK.

**Exercise 8 — Concurrent update conflict.** Add `@Version` to Employee, describe two transactions concurrently transferring the same employee, and explain how to handle optimistic locking failures.

## 16. Conclusion

**Synchronizing both sides** means keeping the Java object graph accurately reflecting a single association in the database; it **does not require both sides to emit SQL write statements**. For `@OneToMany(mappedBy = "...")`/`@ManyToOne`, the `@ManyToOne` side manages the foreign key. For `@ManyToMany`, the side declaring the join table manages the link rows.

A good helper has **one clear entry point**, **no mutual callbacks**, **pre-change guards**, **old-link cleanup on transfer**, and **updates on the owning side to drive persistence**. Combined with proper mapping, valid transactions, suitable collections, and lifecycle-appropriate cascade/orphanRemoval, this keeps code predictable, reduces in-memory inconsistencies, and avoids redundant database updates.

### References

- [Jakarta Persistence Specification — Relationship mappings, owning side, and mappedBy](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1)
- [Jakarta Persistence API — `OneToMany`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/OneToMany.html)
- [Jakarta Persistence API — `ManyToMany`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/ManyToMany.html)
- [Hibernate ORM User Guide — Bidirectional associations](https://docs.jboss.org/hibernate/orm/6.6/userguide/html_single/Hibernate_User_Guide.html#associations)
