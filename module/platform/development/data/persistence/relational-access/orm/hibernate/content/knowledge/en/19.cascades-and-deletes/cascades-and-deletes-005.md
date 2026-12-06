# Distinguishing Unlinking, Deleting a Child Entity, and Deleting a Parent Entity

## 1. Three Similar-Looking Operations with Different Meanings

In Hibernate ORM/Jakarta Persistence (JPA), an association between two entities can be stored using a foreign key or a join table. When a user removes an element from a collection, deletes an entity, or deletes a parent entity, the database can receive very different SQL statements.

Consider the department and employee relationship:

~~~text
Department
    |
    +--- Employee A
    +--- Employee B
    +--- Employee C
~~~

There are three commonly confused business requirements:

1. **Unlinking (unlink/dissociate):** the employee still exists, the department still exists, only the relationship between them changes. For example, Employee B moves to an unassigned state or to another department.
2. **Deleting a child entity (delete child):** permanently deletes the Employee B record from the system. The employee no longer exists after the transaction commits successfully.
3. **Deleting a parent entity (delete parent):** deletes Department. Employees referencing the department must be handled according to business rules and database constraints.

The three operations are not interchangeable. If you only want to remove an employee from a displayed list, you should not accidentally delete the employee from the database. If business rules require deleting a department, you should not leave orphaned foreign keys or delete shared employees without a clear decision.

This lesson focuses on the concepts:

- Owning side and inverse side of an association.
- `@ManyToOne`, `@OneToMany`, `@OneToOne`, `@ManyToMany`.
- Unlinking by updating a foreign key or deleting a row in a join table.
- `CascadeType.REMOVE` and `CascadeType.ALL`.
- `orphanRemoval = true`.
- `NULL`, `NOT NULL`, `RESTRICT`, `ON DELETE SET NULL`, `ON DELETE CASCADE` FKs.
- Differences between JPA/Hibernate-driven cascade and database-executed cascade.
- How to keep both sides of a relationship consistent in Java.
- Impact of transactions, flush, bulk delete, and soft delete.

## 2. A Data Example to Distinguish the Three Meanings

Suppose the database has two tables:

~~~sql
CREATE TABLE departments (
    id BIGINT PRIMARY KEY,
    name VARCHAR(120) NOT NULL
);

CREATE TABLE employees (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    department_id BIGINT NULL,
    CONSTRAINT fk_employee_department
        FOREIGN KEY (department_id)
        REFERENCES departments(id)
);
~~~

Initial data:

| departments.id | departments.name |
|---:|---|
| 10 | Engineering |
| 20 | Operations |

| employees.id | full_name | department_id |
|---:|---|---:|
| 101 | An | 10 |
| 102 | Bình | 10 |
| 103 | Chi | 20 |

`employees.department_id` is a foreign key. With this schema, `department_id` allows `NULL`, so an employee can be unassigned to any department.

### 2.1. Unlinking

To keep employee Bình existing while no longer belonging to Engineering:

~~~sql
UPDATE employees
SET department_id = NULL
WHERE id = 102;
~~~

Result:

| employees.id | full_name | department_id |
|---:|---|---:|
| 101 | An | 10 |
| 102 | Bình | NULL |
| 103 | Chi | 20 |

The `employees.id = 102` record still remains. Only the FK column changed value.

If Bình transfers to Operations, the statement might be:

~~~sql
UPDATE employees
SET department_id = 20
WHERE id = 102;
~~~

This is also changing a link, except the new link is established immediately within the same operation.

### 2.2. Deleting a child entity

To permanently delete employee Bình:

~~~sql
DELETE FROM employees
WHERE id = 102;
~~~

As a result, the Employee 102 row no longer exists. This is deleting the child entity, not merely removing a link.

### 2.3. Deleting a parent entity

To delete Engineering:

~~~sql
DELETE FROM departments
WHERE id = 10;
~~~

With the FK schema above and no cascade/set-null action, the database will normally reject the statement because Employee 101 still references Department 10. A policy must be chosen:

- Transfer employees to another department.
- Allow `department_id = NULL` and unlink them.
- Delete employees per business rules.
- Configure an appropriate delete action on the FK or configure cascade in the ORM.

**Deleting a parent does not by itself state what should happen to its children.** That is a business decision expressed through mappings, transactions, and constraints.

## 3. Owning Side: Which Side Controls the Foreign Key?

In JPA, the owning side is the side whose mapping manages the link in the database. In common many-to-one/one-to-many relationships, `@ManyToOne` is usually the owning side because it holds `@JoinColumn`.

~~~java
@Entity
@Table(name = "employees")
public class Employee {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "department_id")
    private Department department;
}
~~~

On the Department side:

~~~java
@Entity
@Table(name = "departments")
public class Department {
    @Id
    private Long id;

    @OneToMany(mappedBy = "department")
    private List<Employee> employees = new ArrayList<>();
}
~~~

Diagram:

~~~text
Employee.department
    @ManyToOne
    @JoinColumn(name = "department_id")
          |
          | owning side: controls FK
          v
    employees.department_id
          ^
          |
Department.employees
    @OneToMany(mappedBy = "department")
    inverse side: reverse navigation path
~~~

`mappedBy = "department"` is the Java property name `Employee.department`, not the SQL column name `department_id`.

### 3.1. Modifying only the inverse collection may not update the FK

~~~java
Department department = em.find(Department.class, 10L);
Employee employee = em.find(Employee.class, 102L);

// Only modifying the collection on the inverse side:
department.getEmployees().remove(employee);
~~~

If `Employee.department` still points to Department 10, the owning side has not changed. Hibernate relies on the owning side to synchronize the foreign key. Modifying only the inverse collection is not a reliable way to unlink in the database.

Both sides must be updated in the object graph:

~~~java
employee.setDepartment(null);
department.removeEmployeeInternal(employee);
~~~

This example is only valid when business rules allow an employee without a department and the FK is nullable. If the relationship is mandatory, you must transfer to another department or handle the child under a different rule.

### 3.2. Helper methods keep both sides consistent

An entity pattern can provide helpers:

~~~java
@Entity
@Table(name = "departments")
public class Department {
    @Id
    private Long id;

    @OneToMany(mappedBy = "department")
    private List<Employee> employees = new ArrayList<>();

    public List<Employee> getEmployees() {
        return Collections.unmodifiableList(employees);
    }

    public void addEmployee(Employee employee) {
        if (employee == null) {
            throw new IllegalArgumentException("employee is required");
        }
        employee.changeDepartment(this);
    }

    public void removeEmployee(Employee employee) {
        if (employee != null && employees.contains(employee)) {
            employee.changeDepartment(null);
        }
    }

    void addEmployeeInternal(Employee employee) {
        if (!employees.contains(employee)) {
            employees.add(employee);
        }
    }

    void removeEmployeeInternal(Employee employee) {
        employees.remove(employee);
    }
}
~~~

On the Employee side:

~~~java
@Entity
@Table(name = "employees")
public class Employee {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "department_id", nullable = true)
    private Department department;

    public Department getDepartment() {
        return department;
    }

    public void changeDepartment(Department next) {
        if (department == next) {
            return;
        }

        Department previous = department;
        if (previous != null) {
            previous.removeEmployeeInternal(this);
        }

        department = next;

        if (next != null) {
            next.addEmployeeInternal(this);
        }
    }
}
~~~

This helper assumes the FK can be null. It updates the owning reference and in-memory collections. When Employee is managed, Hibernate can emit an UPDATE on `employees.department_id` at flush.

If `department_id` is `NOT NULL`, `changeDepartment(null)` must be forbidden or replaced by transferring to a valid Department. Do not let helpers allow a Java state that the database cannot persist.

### 3.3. Bidirectionality is not required to unlink

With a unidirectional mapping:

~~~java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "department_id")
private Department department;
~~~

Simply update the owning field:

~~~java
employee.changeDepartment(null);
~~~

There is no `Department.employees` to synchronize. JPA can still write `department_id = NULL` if the column is nullable. Unidirectional vs. bidirectional is a Java navigation choice, whereas unlinking is changing the association on the owning side.

## 4. Unlinking in `@OneToMany` / `@ManyToOne`

This is the most common situation when a child entity belongs to a parent entity.

### 4.1. Nullable FK: child is allowed to exist independently

Mapping:

~~~java
// Employee is the owning side.
@ManyToOne(fetch = FetchType.LAZY, optional = true)
@JoinColumn(name = "department_id", nullable = true)
private Department department;

// Department is the inverse side.
@OneToMany(mappedBy = "department")
private List<Employee> employees = new ArrayList<>();
~~~

When unlinking:

~~~java
@Transactional
public void unassignEmployee(Long employeeId) {
    Employee employee = em.find(Employee.class, employeeId);
    if (employee == null) {
        throw new IllegalArgumentException("Employee not found");
    }

    employee.changeDepartment(null);
}
~~~

If helpers synchronize collections as in the previous example, both sides in memory remain consistent. Conceptual SQL:

~~~sql
UPDATE employees
SET department_id = NULL
WHERE id = ?;
~~~

Employee still exists, just without belonging to any Department.

### 4.2. NOT NULL FK: cannot unlink to null

If the mapping/schema is:

~~~java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "department_id", nullable = false)
private Department department;
~~~

and the DB actually has `NOT NULL`, then:

~~~java
employee.changeDepartment(null);
~~~

cannot be saved successfully. At flush, the DB may reject the UPDATE because `department_id` cannot be null. `optional = false`/`nullable = false` describe mapping and schema generation; the actual constraint must exist in the DB.

Business options:

1. Transfer Employee to another Department.
2. Delete Employee if that is the business decision.
3. Change schema and mapping to allow unassigned employees.
4. Use a special Department such as "Unassigned" if that is a real concept in the domain and explicitly managed.

Do not resolve the error by arbitrarily disabling constraints; decide on the valid data state.

### 4.3. Moving a child to another parent

~~~java
@Transactional
public void transferEmployee(Long employeeId, Long targetDepartmentId) {
    Employee employee = em.find(Employee.class, employeeId);
    Department target = em.find(Department.class, targetDepartmentId);

    if (employee == null || target == null) {
        throw new IllegalArgumentException("Unknown employee or department");
    }

    employee.changeDepartment(target);
}
~~~

When the owning side changes, Hibernate can emit:

~~~sql
UPDATE employees
SET department_id = ?
WHERE id = ?;
~~~

There is no need to delete Employee from the database and recreate it. Employee's ID, history, and other relationships are preserved.

## 5. Deleting a Child Entity: DELETE the Child Record

When business rules require that Employee no longer exist, the entity must be deleted. In JPA, standard `remove()` requires a managed entity:

~~~java
@Transactional
public void deleteEmployee(Long employeeId) {
    Employee employee = em.find(Employee.class, employeeId);
    if (employee == null) {
        return;
    }

    em.remove(employee);
}
~~~

Hibernate marks Employee as removed; SQL DELETE is synchronized on flush/commit per transaction:

~~~sql
DELETE FROM employees
WHERE id = ?;
~~~

Do not confuse this operation with:

~~~java
employee.changeDepartment(null);
~~~

The second call only unlinks and can emit an UPDATE, without deleting the row.

### 5.1. Deleting a child when an inverse collection is already loaded

If Department holds an Employee collection in memory, directly removing Employee can leave the in-memory collection still holding a reference to an entity marked removed. To prevent the object graph from being confusing for the rest of the transaction, update the collection:

~~~java
@Transactional
public void deleteEmployee(Long employeeId) {
    Employee employee = em.find(Employee.class, employeeId);
    if (employee == null) {
        return;
    }

    Department department = employee.getDepartment();
    if (department != null) {
        department.removeEmployeeInternal(employee);
    }

    em.remove(employee);
}
~~~

In this example, we only remove the reference from the inverse collection and remove the child entity itself. There is no need to set the FK to null before deleting if the entity will be deleted in the same transaction; doing so can create an unnecessary UPDATE or conflict with `NOT NULL`, depending on mapping/provider and flush ordering.

If the application needs a single domain helper, name methods clearly by intent: `unassignEmployee()` to unlink; `deleteEmployee()` to delete the entity. Do not create an ambiguous `removeEmployee()` method that does both without callers knowing.

### 5.2. Can FKs block deleting a child?

If the child is still referenced by another entity via an FK, the DB can reject deleting the child. For example, a `timesheets` table referencing `employees`:

~~~sql
FOREIGN KEY (employee_id) REFERENCES employees(id)
~~~

Before deleting Employee, decide how to handle Timesheet: preserve history by blocking deletion, reassign references, delete per rules, or use soft delete. `CascadeType.REMOVE` does not automatically resolve every dependent relationship and should not cascade deletes into shared historical data.

## 6. Deleting a Parent Entity: Decide the Fate of Children

Suppose deleting Department 10 while Employee 101 and 102 still exist.

Without cascade and while FKs are still referenced, the DB will reject:

~~~sql
DELETE FROM departments WHERE id = 10;
-- Possible FK error: employees.department_id still references departments.id = 10.
~~~

There are four common policies.

### 6.1. RESTRICT/NO ACTION: disallow deleting a parent with children

This is a safe choice when Department cannot be deleted while Employees remain:

~~~sql
FOREIGN KEY (department_id)
REFERENCES departments(id)
ON DELETE RESTRICT
~~~

Exact names and semantics of `RESTRICT`/`NO ACTION` vary across DBs. Some databases default to `NO ACTION`; some check immediately, while others allow deferred constraints if declared appropriately.

The application can check beforehand to provide a friendly message, yet the FK remains the final line of defense because another transaction could insert an Employee after the check:

~~~java
if (!department.getEmployees().isEmpty()) {
    throw new IllegalStateException(
        "Cannot delete a department that still has employees"
    );
}
~~~

Checking the collection can load a lot of data and does not protect against concurrency by itself. The DB constraint guarantees deletion does not violate references.

### 6.2. ON DELETE SET NULL: keep children, remove links

If Employees are allowed not to belong to a department, the schema can use:

~~~sql
FOREIGN KEY (department_id)
REFERENCES departments(id)
ON DELETE SET NULL
~~~

When Department is deleted, the database sets `department_id = NULL` on Employee rows referencing it. Employees continue to exist.

This is **bulk unlinking performed by the database**, not child remove cascade.

Condition: the column must allow null and the DB must support that action. If `department_id NOT NULL`, `SET NULL` cannot succeed.

### 6.3. Delete children first, then delete parent

If business rules dictate that a department's employees must be deleted along with the department, a service can delete explicitly:

~~~java
@Transactional
public void deleteDepartmentAndEmployees(Long departmentId) {
    Department department = em.find(Department.class, departmentId);
    if (department == null) {
        return;
    }

    List<Employee> employees = em.createQuery(
            "select e from Employee e where e.department.id = :id",
            Employee.class)
        .setParameter("id", departmentId)
        .getResultList();

    for (Employee employee : employees) {
        em.remove(employee);
    }

    em.remove(department);
}
~~~

All operations here are inside one transaction. If a DELETE fails, the transaction can roll back uncommitted changes. For very large collections, loading all Employees into the context may be unsuitable; consider batching/chunking or database-level cascade matching the required semantics.

If another entity references Employee, deleting children can still be blocked by FKs. All dependent relationships must be handled per the domain.

### 6.4. REMOVE cascade from parent to child

Mapping:

~~~java
@OneToMany(
    mappedBy = "department",
    cascade = CascadeType.REMOVE
)
private List<Employee> employees = new ArrayList<>();
~~~

When calling:

~~~java
Department department = em.find(Department.class, departmentId);
em.remove(department);
~~~

JPA REMOVE cascade propagates the remove operation from Department to related Employees per the association mapping. Hibernate executes appropriate deletes within the transaction.

**Meaning:** deleting the parent drags along deleting the children. This is not unlinking. Do not use this configuration if Employees can exist independently or are shared in the business domain.

`CascadeType.ALL` also includes REMOVE, requiring the same consideration:

~~~java
@OneToMany(
    mappedBy = "department",
    cascade = CascadeType.ALL
)
private List<Employee> employees = new ArrayList<>();
~~~

Do not use `ALL` merely to persist children when creating the parent: you may only need `PERSIST`/`MERGE`, not `REMOVE`.

## 7. CascadeType.REMOVE and orphanRemoval Differ

The two mechanisms are often confused because both can result in deleting a child, yet **their triggers and business meanings differ**.

### 7.1. CascadeType.REMOVE: deleting parent propagates remove to children

~~~java
@OneToMany(
    mappedBy = "department",
    cascade = CascadeType.REMOVE
)
private List<Employee> employees = new ArrayList<>();
~~~

When calling `em.remove(department)`, remove propagates to related Employees.

If you only call:

~~~java
department.removeEmployee(employee);
~~~

without deleting Department, `CascadeType.REMOVE` **does not automatically mean** Employee will be deleted just because the element left the collection. If the owning side is set to null and the FK is nullable, that is unlinking; if the FK is NOT NULL, the operation is invalid until handled properly.

### 7.2. orphanRemoval = true: removing child from private relationship deletes child

~~~java
@OneToMany(
    mappedBy = "department",
    orphanRemoval = true
)
private List<Employee> employees = new ArrayList<>();
~~~

With an association expressing a child with a dependent/private lifecycle owned by the parent, removing the child from the relationship can cause JPA to apply remove to the orphan at flush:

~~~java
department.removeEmployee(employee);
~~~

If the helper updates both the collection and the owning reference, Hibernate can issue a DELETE for Employee on flush instead of merely updating the FK to NULL. The purpose of orphan removal is: **when a child is no longer owned by the parent via that relationship, the child should no longer exist**.

Orphan removal is designed for `@OneToOne` and `@OneToMany` relationships with children having dependent lifecycles. Do not use it for objects that can be shared by multiple parents or multiple parts of the business.

### 7.3. Direct comparison

| Operation | `cascade = REMOVE` | `orphanRemoval = true` |
|---|---|---|
| Calling `remove(parent)` | Propagates remove to children per mapping | When parent is removed, remove also propagates to children per orphan removal semantics |
| Only removing child from collection while parent remains | Does not auto-delete child solely for leaving collection | Child is treated as orphan and removed per JPA rules |
| Purpose | Propagate delete operation from parent | Manage child lifecycle dependent on association |
| Use with shared child | Usually dangerous | Inappropriate |
| Supported associations | REMOVE cascade on appropriate associations | `@OneToOne`, `@OneToMany` |
| Equivalent to DB ON DELETE CASCADE? | No | No |

When `orphanRemoval = true`, JPA has child removal semantics when the source entity is deleted; it is not strictly necessary to also declare `cascade = REMOVE` just for that effect. Even so, PERSIST/MERGE cascades are independent choices depending on how the application creates and updates the graph.

### 7.4. Orphan removal does not mean "delete everything in a collection"

A collection can represent privately owned child entities, or simply an access path to shared data. For example:

- `Order` — `OrderLine`: OrderLine usually cannot exist independently without Order; orphan removal can fit.
- `Department` — `Employee`: employees can transfer departments and have independent records; orphan removal is usually wrong if "removing from department" merely means changing workplace.
- `User` — `Role`: Role is shared among many Users; orphan removal does not fit.
- `Post` — `Tag`: Tag is usually shared data; deleting the association does not mean deleting the Tag.

Decide based on domain lifecycle, not because the collection is named `children`.

### 7.5. Do not arbitrarily change the parent of an orphan at the same time

When moving a child from parent A to parent B, if A's mapping has orphan removal, detaching the child from A can carry child-deletion semantics. JPA does not design orphan removal to treat every owner transfer as a safe, portable move across all flush orders.

If a child is allowed to move between parents, usually disable orphanRemoval or design the transfer/transaction according to provider semantics and schema. Do not simultaneously remove from collection A and add to B assuming every provider/version will treat it as "move child, do not delete."

## 8. Database ON DELETE CASCADE Differs from JPA Cascade REMOVE

A database can declare:

~~~sql
FOREIGN KEY (department_id)
REFERENCES departments(id)
ON DELETE CASCADE
~~~

When running directly:

~~~sql
DELETE FROM departments WHERE id = 10;
~~~

the database automatically deletes Employees with `department_id = 10` per the FK action.

This is a **database-level referential action**. It is not synonymous with JPA `CascadeType.REMOVE`.

| Criterion | JPA `CascadeType.REMOVE` | DB `ON DELETE CASCADE` |
|---|---|---|
| Who controls it? | EntityManager/Hibernate per mapping and entity lifecycle | Database per FK DDL |
| When triggered? | Application calls remove on managed parent | SQL DELETE on parent executes |
| Applies when SQL outside ORM deletes parent? | Does not run automatically because external SQL bypasses JPA cascade | Yes, if FK has ON DELETE CASCADE |
| Child entity lifecycle callbacks | Can run per JPA/provider when remove is applied | Does not invoke JPA callbacks per DB-cascaded row |
| Dirty checking/persistence context | Provider manages entities participating in cascade | Database does not update managed Java objects |
| Cache invalidation | Provider can manage state/cache per ORM operations | External/native deletes can leave context/cache stale |
| Portability | Standard JPA | DDL depends on database |
| Can be used together? | Yes, if designed carefully | Yes, but avoid misconceptions and check SQL/ordering |

### 8.1. Why can DB cascade make the Hibernate context stale?

Suppose EntityManager has loaded Department 10 and Employee 101:

~~~java
Department d = em.find(Department.class, 10L);
Employee e = em.find(Employee.class, 101L);
~~~

Another native SQL/JDBC statement deletes Department 10 and DB `ON DELETE CASCADE` deletes Employee 101. The Java objects `d` and `e` in the current persistence context do not automatically vanish or update all fields. The context can still hold them as if old data existed.

If you continue using the context, you can read stale state or encounter errors on flush. Establish clear context/transaction boundaries, or refresh/clear appropriately; do not keep using the old graph as if database cascade synchronized RAM.

### 8.2. Does Hibernate have @OnDelete?

Hibernate provides extensions such as `@OnDelete` in some mappings/versions to describe `ON DELETE` behavior in the database schema. This is a Hibernate-specific API, not a portable JPA annotation. Check the User Guide for your exact Hibernate version and inspect the actual generated DDL or applied migrations.

Do not confuse `@OnDelete` with `CascadeType.REMOVE`: one relates to a database FK action, while the other is ORM lifecycle cascade.

### 8.3. Choose one or both?

- If all deletions go through JPA and require lifecycle callbacks/cascade semantics, JPA cascade can fit.
- If DB protection is needed when multiple apps/scripts delete parents via SQL, FK actions can fit.
- If using both, check SQL ordering, whether the provider attempts to delete children before DB cascade, and first-level/second-level cache state.
- For historical data, usually do not cascade delete; block deletion, archive, or soft-delete instead.

Do not add `ON DELETE CASCADE` merely to "fix an FK error" without understanding its impact on child data.

## 9. `@OneToOne`: Unlinking, Orphans, and Deleting the Parent

For example, an Account has at most one Profile:

~~~java
@Entity
@Table(name = "accounts")
public class Account {
    @Id
    private Long id;

    @OneToOne(
        mappedBy = "account",
        cascade = CascadeType.PERSIST,
        orphanRemoval = true
    )
    private AccountProfile profile;

    public AccountProfile getProfile() {
        return profile;
    }

    public void attachProfile(AccountProfile profile) {
        if (profile != null && profile.getAccount() != null
                && profile.getAccount() != this) {
            throw new IllegalStateException("Profile belongs to another account");
        }
        this.profile = profile;
        if (profile != null) {
            profile.assignAccount(this);
        }
    }

    public void detachProfile() {
        if (profile != null) {
            AccountProfile old = profile;
            profile = null;
            old.assignAccount(null);
        }
    }
}
~~~

The Profile entity is the owning side:

~~~java
@Entity
@Table(name = "account_profiles")
public class AccountProfile {
    @Id
    private Long id;

    @OneToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "account_id", nullable = false, unique = true)
    private Account account;

    public Account getAccount() {
        return account;
    }

    void assignAccount(Account account) {
        this.account = account;
    }
}
~~~

This mapping illustrates a profile with a lifecycle dependent on the account that cannot exist separately when detached. When `Account.detachProfile()` is called, orphan removal can delete Profile on flush. Because the `account_id` FK is NOT NULL, do not interpret that operation as a DB state "profile still alive with null account_id"; the goal is deleting the orphan.

If business logic only wants to unlink and retain Profile for later reattachment, choose a schema/mapping allowing a nullable FK or design the association/lifecycle appropriately, and **do not enable orphanRemoval**. If a profile must always have an account, independent unlinking is not a valid state.

### 9.1. Deleting Account

If Account is removed, orphan removal carries semantics to remove the Profile belonging to the association. Without orphanRemoval, you can declare `cascade = REMOVE` when Profile genuinely depends on Account's lifecycle. If Profile is independent, handle the FK before deleting Account.

Do not carelessly cascade remove from Profile to Account; an Account is usually a root object that may have other data and its own lifecycle.

## 10. `@ManyToMany`: Deleting a Link Does Not Mean Deleting a Shared Entity

A many-to-many relationship between Student and Course is usually stored with a join table:

~~~sql
CREATE TABLE students (
    id BIGINT PRIMARY KEY,
    name VARCHAR(120) NOT NULL
);

CREATE TABLE courses (
    id BIGINT PRIMARY KEY,
    title VARCHAR(150) NOT NULL
);

CREATE TABLE student_courses (
    student_id BIGINT NOT NULL,
    course_id BIGINT NOT NULL,
    PRIMARY KEY (student_id, course_id),
    FOREIGN KEY (student_id) REFERENCES students(id),
    FOREIGN KEY (course_id) REFERENCES courses(id)
);
~~~

One student enrolls in many courses; one course has many students.

~~~java
@Entity
public class Student {
    @Id
    private Long id;

    @ManyToMany
    @JoinTable(
        name = "student_courses",
        joinColumns = @JoinColumn(name = "student_id"),
        inverseJoinColumns = @JoinColumn(name = "course_id")
    )
    private Set<Course> courses = new HashSet<>();
}
~~~

~~~java
@Entity
public class Course {
    @Id
    private Long id;

    @ManyToMany(mappedBy = "courses")
    private Set<Student> students = new HashSet<>();
}
~~~

### 10.1. Dropping an enrollment

To make Student 1 no longer take Course 5:

~~~java
student.removeCourse(course);
~~~

If the helper updates both collections, Hibernate can delete the **row in the join table**:

~~~sql
DELETE FROM student_courses
WHERE student_id = 1 AND course_id = 5;
~~~

Both `Student` and `Course` entities remain. This is unlinking an association.

### 10.2. Deleting a Course

To delete Course 5 from the system, join table rows must be handled first or via an appropriate FK action, then Course is deleted. However, that does not mean deleting all Students enrolled in that Course.

### 10.3. Why is REMOVE cascade dangerous in ManyToMany?

A Course can be taken by hundreds of Students. If the Student mapping is:

~~~java
@ManyToMany(cascade = CascadeType.ALL)
private Set<Course> courses = new HashSet<>();
~~~

then deleting one Student can propagate REMOVE to shared Courses. The provider may attempt to delete Courses referenced elsewhere, leading to unintended data deletion or FK errors.

With `@ManyToMany`, REMOVE cascade is normally inappropriate for shared target entities. Removing an association should usually only delete rows in the join table.

### 10.4. When the join table has business attributes, use an association entity

If `student_courses` needs `enrolled_at`, `grade`, `status`, `attempt_number`, the join table is no longer just a pure link. Model it as an `Enrollment` entity:

~~~text
Student 1 ---- * Enrollment * ---- 1 Course
~~~

Then:
- Deleting an Enrollment deletes one registration.
- Removing an Enrollment from a Student can be orphan removal if Enrollment belongs exclusively to Student.
- Deleting a Student can cascade remove Enrollments if lifecycles depend on it.
- Course remains a shared entity and should not be remove-cascaded from Student/Enrollment.

This is a clearer representation to avoid confusing "deleting a link" with "deleting a Course."

## 11. Association Entities: Distinguishing Deleting a Link Record from Deleting Either End

For example, Employee participates in Project via `ProjectAssignment`, with a role and start date:

~~~sql
CREATE TABLE project_assignments (
    id BIGINT PRIMARY KEY,
    employee_id BIGINT NOT NULL,
    project_id BIGINT NOT NULL,
    role_name VARCHAR(80) NOT NULL,
    started_at DATE NOT NULL,
    UNIQUE (employee_id, project_id),
    FOREIGN KEY (employee_id) REFERENCES employees(id),
    FOREIGN KEY (project_id) REFERENCES projects(id)
);
~~~

Intermediate entity:

~~~java
@Entity
@Table(name = "project_assignments")
public class ProjectAssignment {
    @Id
    @GeneratedValue
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "employee_id", nullable = false)
    private Employee employee;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "project_id", nullable = false)
    private Project project;

    @Column(name = "role_name", nullable = false, length = 80)
    private String roleName;

    @Column(name = "started_at", nullable = false)
    private LocalDate startedAt;
}
~~~

Removing an Employee from a Project means deleting `ProjectAssignment`, not deleting Employee or Project. Deleting Employee or Project is a different business operation requiring handling all related assignments.

An association entity makes the three behaviors clear:

| Action | Data deleted/updated |
|---|---|
| Remove assignment | Deletes `project_assignments` row |
| Delete Employee | Deletes or processes assignments per policy; Project remains |
| Delete Project | Deletes or processes assignments; Employee remains |

If an assignment's lifecycle depends solely on Employee, you can use cascade/orphanRemoval from Employee to assignment. Do not cascade REMOVE from assignment to Project or Employee because those two entities are referenced and have independent lifecycles.

## 12. SQL and JPA Mapping: Looking at Actual Operations

The following table helps predict behavior:

| Business intent | Java/JPA operation | Conceptual SQL | Which rows remain? |
|---|---|---|---|
| Unlink nullable FK | Set owning reference to null | `UPDATE child SET parent_id = NULL` | Parent and child |
| Move child to another parent | Change owning reference | `UPDATE child SET parent_id = ?` | Old parent, new parent, child |
| Delete child | `em.remove(managedChild)` | `DELETE FROM child ...` | Parent |
| Delete parent, keep unlinked child | DB `ON DELETE SET NULL` or unlink first | `UPDATE child SET parent_id = NULL`, `DELETE parent` | Child |
| Delete parent and children via JPA cascade | `em.remove(parent)` with REMOVE cascade | DELETE children then parent per provider/constraints | Neither parent nor child |
| Delete parent via DB cascade | SQL DELETE parent with `ON DELETE CASCADE` FK | DB deletes related child rows | Neither parent nor child |
| Remove ManyToMany relationship | Remove from owning-side collection | `DELETE FROM join_table ...` | Both entities |
| Delete ManyToMany target entity | `em.remove(managedTarget)` after handling join rows | DELETE join rows, DELETE target | First entity remains if valid |

Specific SQL depends on Hibernate version, mapping, flush order, JDBC batching, dialect, and actual constraints. The table shows data semantics, not a guarantee that the provider always emits an exact SQL statement in the illustrative order.

## 13. Cascade Is Not a SQL Command and Does Not Replace FKs

### 13.1. PERSIST/MERGE cascade does not mean REMOVE

~~~java
@OneToMany(
    mappedBy = "order",
    cascade = { CascadeType.PERSIST, CascadeType.MERGE }
)
private List<OrderLine> lines = new ArrayList<>();
~~~

This configuration lets persist/merge propagate to OrderLine, yet does not automatically delete children when Order is removed. To delete children with the parent, an appropriate REMOVE rule or DB FK action is required.

### 13.2. What does CascadeType.ALL include?

`CascadeType.ALL` includes standard cascade operations:
- `PERSIST`
- `MERGE`
- `REMOVE`
- `REFRESH`
- `DETACH`

Because it includes REMOVE, `ALL` is a strong choice. Do not use it merely for "convenience" when creating graphs if related objects are shared or have independent lifecycles.

### 13.3. Cascade propagates along the declared association direction

Example:

~~~java
@ManyToOne(cascade = CascadeType.REMOVE)
private Department department;
~~~

Cascades from Employee to Department. When removing Employee, remove can propagate to Department — usually wrong if multiple Employees share one Department.

Conversely:

~~~java
@OneToMany(mappedBy = "department", cascade = CascadeType.REMOVE)
private List<Employee> employees;
~~~

Cascades from Department to Employee. This is the direction usually considered if Employees genuinely depend on Department's lifecycle.

**FK direction and cascade direction do not have to be the same.** Read cascade from where the association is declared toward the target entity.

### 13.4. FKs still protect data when the ORM does not know

Even when entity mappings declare no cascade, DB FKs still block deleting a parent if children remain and no other FK action exists. Conversely, declaring REMOVE cascade in Java when the schema has another constraint/trigger can still cause deletion to fail.

ORM mappings are part of the contract; the actual database schema remains the enforcer of referential integrity for all write sources.

## 14. Deletion Across Transactions and Flush Timing

JPA `remove()` marks a managed entity as removed. SQL DELETE may not run immediately on that call line.

~~~java
em.getTransaction().begin();

Department department = em.find(Department.class, departmentId);
em.remove(department);

// Here the entity is marked removed.
// SQL DELETE may not have executed yet.

em.flush();
// Provider sends pending SQL; FK constraints can be checked.

em.getTransaction().commit();
// Only when commit succeeds is the deletion durably confirmed.
~~~

### 14.1. Flush errors cannot be ignored to continue normally

If an FK constraint rejects deleting a parent, `flush()` may throw `PersistenceException`/a Hibernate-specific exception. The transaction may be marked rollback-only or the DB may put the transaction in an error state. Do not catch the exception, ignore it, and keep using the same EntityManager to delete other entities.

Typically you must roll back and reprocess in a new transaction/context after resolving the cause.

### 14.2. Deleting parent with JPA cascade

~~~java
@OneToMany(mappedBy = "department", cascade = CascadeType.REMOVE)
private List<Employee> employees;
~~~

When `em.remove(department)` is called, Hibernate applies cascade per the association. Actual SQL ordering must satisfy FK constraints; the provider may need to load children, use batching, or optimize per mapping. Do not infer that a single parent DELETE statement will always run when using JPA cascade.

### 14.3. DB ON DELETE CASCADE may use a single parent DELETE

If the FK was created with `ON DELETE CASCADE`, the DB can delete children when processing the parent DELETE. However, Hibernate's context may not know every child row deleted by the DB. If children are managed, in-memory/cached state can become stale.

When choosing DB cascade, decide clearly:
- Which child entities might currently be managed in the context?
- Are there second-level/collection caches?
- Does deletion go through JPA or native SQL?
- Are there callbacks/audits that must run for each child?
- Are there other dependent tables that also need deleting or archiving?

## 15. Bulk DELETE: Not Equivalent to Calling remove on Each Entity

JPQL bulk delete:

~~~java
int deleted = em.createQuery(
    "delete from Employee e where e.department.id = :departmentId"
)
.setParameter("departmentId", departmentId)
.executeUpdate();
~~~

Bulk DML operates directly on the database, does not load each Employee, and does not apply full lifecycle cascade/orphanRemoval/callbacks as calling `em.remove(employee)` on each managed entity.

Points to remember:

- JPA REMOVE cascade does not automatically run for each entity deleted by bulk JPQL DML.
- Already-managed Employee entities in the context may remain in memory after rows are deleted.
- An already-loaded `Department.employees` collection may not reflect the bulk delete result.
- `@PreRemove`/`@PostRemove` are not invoked per entity like entity-by-entity removal.
- Check FK constraints, as bulk delete can be blocked by the DB.
- After a bulk operation, consider a new context or intentional `clear()`/refresh; do not clear if pending changes must be kept.

If cascade/lifecycle semantics must apply, load or query each entity and call remove in an appropriate transaction, or design intentional DB-level cascades. Bulk DML fits when direct SQL semantics are acceptable.

## 16. Soft Delete and the Meaning of "Delete"

In many domains, deleting an Employee or Department does not mean physically deleting the row. The application might mark:

~~~java
@Column(name = "deleted_at")
private Instant deletedAt;
~~~

or:

~~~java
@Column(name = "active", nullable = false)
private boolean active = true;
~~~

Then the business operation might be:
- Deactivate Employee.
- Archive Department.
- Hide an association from screens.
- Mark an assignment as ended.

This is **soft delete/archival**, distinct from default JPA `remove()` and distinct from FK `ON DELETE CASCADE`. If a parent is soft-deleted, DB FKs do not automatically delete children because the parent row remains. The application must determine whether children are hidden with the parent, transferred to another parent, or remain valid.

Hibernate has version-specific soft-delete extensions; filter/where mechanisms can also alter query behavior. Clarify whether soft-deleted rows still participate in unique constraints/FKs and how restoration works.

## 17. Common Mistakes and How to Understand Them Correctly

| Symptom | Possible cause | Resolution direction |
|---|---|---|
| Removed child from collection, yet FK still holds parent | Only modified inverse side | Update owning side |
| Set FK null, yet flush fails | FK column is actually `NOT NULL` | Transfer parent or change business logic/schema |
| Deleting parent reports FK violation | Referencing children remain, no cascade/set-null | Choose a child-handling policy |
| Removed an OrderLine, yet row remains | orphanRemoval disabled and remove not called | Delete child explicitly or use orphanRemoval if domain fits |
| Removing Employee from Department deletes Employee | orphanRemoval enabled despite Employee having own lifecycle | Remove orphanRemoval, use unlink/transfer |
| Deleting Student deletes Course | REMOVE/ALL cascade to shared entity | Do not cascade remove to Course |
| Deleted parent via SQL, yet Java child stays in context | DB ON DELETE CASCADE does not update object graph | Clear/refresh/new context |
| Bulk JPQL delete does not run callbacks | Bulk DML bypasses entity lifecycle callbacks | Remove entities individually if callbacks are required |
| `CascadeType.ALL` causes unexpected data loss | ALL includes REMOVE | Configure only required cascades |
| Deleting child blocked by another FK | Another table still references child | Handle dependent/historical relationships |
| Deleting parent via JPA cascade still fails | Child has other dependencies or schema differs from mapping | Inspect all FKs/triggers/DDL |
| Moved child to new parent and child was deleted | orphanRemoval on old relationship | Redesign ownership/lifecycle and transactions |
| Java collection still holds removed child | Only called `em.remove(child)` without syncing graph | Update collection or reload context |
| DB row deleted, yet second-level cache still has data | Native/DB cascade bypasses invalidation | Appropriate cache strategy/invalidation |

## 18. Choosing the Right Behavior from the Business Question

Before writing code, express the intent in a clear sentence:

| Business question | Action |
|---|---|
| "Employee no longer belongs to this department, yet still works at the company." | Unlink or transfer to another department |
| "Employee left and is no longer an active record." | Soft delete/deactivate or delete per retention policy |
| "Permanently delete employee from the system." | Remove child after handling dependent FKs |
| "Department has no employees left and can be deleted." | Remove parent |
| "Delete department, keep employees unassigned." | Set FK null or DB ON DELETE SET NULL |
| "Deleting a department also deletes employees belonging only to it." | REMOVE cascade/orphan lifecycle or explicit delete |
| "User drops enrollment in a course." | Delete association row, keep Student and Course |
| "Delete course from catalog." | Handle join rows/registration history then delete/archive Course |
| "Delete an assignment between employee and project." | Delete association entity, keep Employee and Project |

### 18.1. When a child can live independently

For instance, an Employee can transfer departments, leave, or retain historical records. Usually:
- FK can be nullable or have transfer rules.
- Do not enable orphanRemoval for removing from a collection.
- Do not cascade REMOVE from Department to Employee without a synchronous deletion policy.
- Deleting Department must be checked or handled separately.

### 18.2. When a child has no meaning without the parent

For instance, OrderLine only exists as part of Order. Usually:
- `OrderLine.order` is owning `@ManyToOne`, FK `NOT NULL`.
- `Order.lines` is inverse `@OneToMany(mappedBy = "order")`.
- `orphanRemoval = true` may fit.
- PERSIST/MERGE cascade may fit for saving the graph.
- Deleting Order can delete lines via orphan-removal semantics or REMOVE cascade.
- Do not cascade remove to Product referenced by OrderLine because Product is a shared entity.

### 18.3. When target entities are shared

For instance, User and Role, Student and Course, Product and Category:
- Unlinking only deletes the join row.
- Do not delete target entities just because one collection stops referencing them.
- REMOVE cascade is usually inappropriate.
- If the link has business attributes, use an association entity to manage link lifecycle.

## 19. Self-Practice Exercises

### Exercise 1 — Unlink or delete?

`Employee.department_id` is nullable. User removes Bình from Engineering because Bình moves to unassigned status.

**Question:** should UPDATE or DELETE be used?

**Guidance:** UPDATE `department_id = NULL`; Employee still exists.

### Exercise 2 — NOT NULL FK

`Employee.department_id` has a NOT NULL constraint. User requests removing Employee from the department without specifying a new department.

**Question:** can `employee.setDepartment(null)` be called and committed?

**Answer:** Cannot be saved successfully with that schema. Must change business rules/schema or transfer to a valid parent.

### Exercise 3 — Modifying only the inverse side

`Department.employees` uses `@OneToMany(mappedBy = "department")`; code only calls `department.getEmployees().remove(employee)`.

**Question:** is the FK guaranteed to change?

**Answer:** No. `Employee.department` is the owning side; the owning reference must be updated.

### Exercise 4 — REMOVE cascade

`Department.employees` has `cascade = REMOVE`. `em.remove(department)` is called.

**Question:** what happens to related Employees?

**Guidance:** REMOVE is cascaded to children per the mapping. Only use if business rules genuinely intend to delete those Employees.

### Exercise 5 — Orphan removal

`Order.lines` has `orphanRemoval = true`. User removes an OrderLine from Order while Order remains.

**Question:** is the line deleted?

**Guidance:** It can be removed per orphan-removal semantics at flush. This is deleting a child due to detachment from the association, distinct from ordinary FK unlinking.

### Exercise 6 — Shared entity

A Course is taken by 100 Students. Student A drops the Course.

**Question:** should Course be deleted?

**Answer:** No. Only delete the `student_courses` association row; Student and Course still exist.

### Exercise 7 — DB ON DELETE SET NULL

FK `employees.department_id` uses ON DELETE SET NULL. Delete Department.

**Question:** is Employee deleted?

**Answer:** No. The database updates Employee's FK to NULL and keeps the Employee rows.

### Exercise 8 — DB ON DELETE CASCADE

FK uses ON DELETE CASCADE. A SQL script outside Hibernate deletes Department.

**Question:** does `@PreRemove` run on each Employee?

**Answer:** No. The DB deletes child rows directly; it does not go through JPA remove lifecycles.

### Exercise 9 — Bulk JPQL delete

Run `delete from Employee e where e.department.id = :id`.

**Question:** are cascades and callbacks executed like calling `em.remove()` on each Employee?

**Answer:** No. Bulk DML directly affects the database and bypasses normal entity lifecycle semantics.

### Exercise 10 — Moving a child between two parents

`OrderLine` has orphanRemoval on `Order.lines`. Code removes line from Order A and adds it to Order B.

**Question:** should you assume the line is always moved without being deleted?

**Guidance:** No. Orphan removal expresses dependent lifecycle and detachment can lead to removal. Design parent transfers separately, reviewing ownership/orphan policy and SQL flush ordering.

## 20. Summary

Three actions must be distinguished clearly:

- **Unlinking:** changing an FK or deleting a join table row. Both endpoint entities remain.
- **Deleting child:** calling remove on a managed child or letting orphan removal handle a child detached from an association with a dependent lifecycle.
- **Deleting parent:** deleting the parent and explicitly deciding whether children are blocked, unlinked, remove-cascaded, or handled by DB FK actions.

Annotations cannot replace business decisions:

- `mappedBy` identifies the inverse side; the owning side controls the FK.
- `CascadeType.REMOVE` propagates deletion from source to target.
- `orphanRemoval = true` deletes children when detached from private relationships per JPA semantics.
- `ON DELETE CASCADE`/`SET NULL` are database actions that can apply even when SQL bypasses the ORM.
- `CascadeType.ALL` includes REMOVE and can delete shared data if placed in the wrong direction.
- `@ManyToMany` usually only needs deleting join rows when removing associations; do not delete entities at the other end.
- Bulk JPQL/SQL does not share the same entity lifecycle callbacks, cascades, and first-level state synchronization as per-managed-entity operations.

Before writing a delete method, determine: **which entities must remain after the operation, which associations must remain, and which records must actually disappear from the database?** Once those three questions are answered, choosing unlink, `remove`, `orphanRemoval`, cascade, and FK actions becomes clear.

### Official References

- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/) — entity lifecycle, relationship mappings, cascade operations, and orphan removal.
- [Jakarta Persistence API](https://jakarta.ee/specifications/persistence/) — `EntityManager.remove`, `CascadeType`, `OneToMany`, `OneToOne`, and related annotations.
- [Hibernate ORM Documentation](https://docs.hibernate.org/orm/) — association mappings, cascading, orphan removal, flushing, and bulk operations by version.
- [Hibernate ORM 6.6 User Guide](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html) — specific examples of entity associations and delete behavior.
- [PostgreSQL Foreign Key Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html) — `ON DELETE RESTRICT`, `CASCADE`, `SET NULL`, and referential actions.
- [PostgreSQL DELETE](https://www.postgresql.org/docs/current/sql-delete.html) — semantics of the DELETE statement.

> Illustrative DDL and SQL use common relational syntax; FK action syntax and constraint behavior depend on the DBMS. Hibernate version, dialect, and actual mappings determine exact SQL. In production, verify schemas/migrations and test transactions on the target database.
