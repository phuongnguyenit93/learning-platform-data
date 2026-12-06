# `@ManyToOne`, foreign keys, and the owning side in Hibernate

## 1. The nature of a many-to-one relationship

In the relational model, a **many-to-one** relationship describes how multiple records in one table can reference the same record in another table.

For example, an employee belongs to **one** department, while a department can have **many** employees.

```text
departments                            employees
+----+-------------+                   +----+--------+---------------+
| id | name        |                   | id | name   | department_id |
+----+-------------+                   +----+--------+---------------+
| 10 | Engineering | <---------------- |  1 | An     |            10 |
| 20 | Sales       | <---------------- |  3 | Chi    |            20 |
+----+-------------+               +-- |  2 | Binh   |            10 |
                                    |   +----+--------+---------------+
                                    +--- department_id = 10
```

In this example:

- The `departments` table has the **primary key** `id`.
- The `employees` table contains the `department_id` column referencing `departments.id`.
- Multiple `employees` rows can carry the same `department_id = 10`.
- An `Employee` record has a property referencing a single `Department` at a given time.

In Java, Hibernate represents that relationship with `@ManyToOne`:

```java
@ManyToOne
private Department department;
```

This is a **single-valued association**: each `Employee` object holds a single `Department` reference, unlike `@OneToMany`, which holds a collection of multiple objects.

The relationship between Java and SQL can be visualized as follows:

```mermaid
flowchart LR
    E["Employee.department: Department"] --> J["@ManyToOne + @JoinColumn"]
    J --> FK["employees.department_id"]
    FK --> PK["departments.id (PRIMARY KEY)"]
```

The most important thing to understand is that **the side holding the foreign key is the owning side** (*owning side*) in a standard `@ManyToOne` model. In a bidirectional relationship between `Employee` and `Department`, that is the `Employee.department` field.

## 2. What do `@ManyToOne` and `@JoinColumn` handle?

The two annotations appear together, but they have different responsibilities:

- `@ManyToOne` tells the ORM **the nature of the association between the two entities**: many `Employee` instances link to one `Department`.
- `@JoinColumn` describes the **join column** in the owning side's table, usually a foreign key column such as `department_id`.

Example of the department entity:

```java
package com.example.company;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "departments")
public class Department {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "name", nullable = false, length = 120)
    private String name;

    protected Department() {
        // For Hibernate/JPA.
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
}
```

The employee entity with an association to a department:

```java
package com.example.company;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.ForeignKey;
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

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(
        name = "department_id",
        referencedColumnName = "id",
        nullable = false,
        foreignKey = @ForeignKey(name = "fk_employee_department")
    )
    private Department department;

    protected Employee() {
    }

    public Employee(String fullName, Department department) {
        this.fullName = fullName;
        this.department = department;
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

    public void transferTo(Department newDepartment) {
        if (newDepartment == null) {
            throw new IllegalArgumentException(
                "Department is required"
            );
        }
        this.department = newDepartment;
    }
}
```

### 2.1. Meaning of each attribute

| Configuration | Meaning |
|---|---|
| `@ManyToOne` | Each employee has a reference to one department; many employees can share the same department. |
| `fetch = FetchType.LAZY` | Requests Hibernate to defer loading the department when possible. |
| `optional = false` | Required relationship at the object model level: an employee must have a department. |
| `@JoinColumn(name = "department_id")` | The FK column belongs to the `employees` table. |
| `referencedColumnName = "id"` | The referenced column in the `departments` table is `id`. |
| `nullable = false` | Hints at creating `department_id NOT NULL` when the ORM generates the schema. |
| `@ForeignKey(name = "fk_employee_department")` | Provides a name for the FK constraint in DDL generated by Hibernate/JPA if supported by the environment. |

`referencedColumnName = "id"` can be omitted if you are only referencing the **default primary key** of `Department`. Writing it explicitly in the example helps make the direction of the foreign key clear.

### 2.2. Corresponding SQL

An illustrative way to create the schema:

```sql
CREATE TABLE departments (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    name VARCHAR(120) NOT NULL
);

CREATE TABLE employees (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    department_id BIGINT NOT NULL,
    CONSTRAINT fk_employee_department
        FOREIGN KEY (department_id)
        REFERENCES departments(id)
);

CREATE INDEX idx_employee_department
    ON employees(department_id);
```

The ID generation syntax is illustrative; PostgreSQL, MySQL, Oracle, SQL Server, and H2 have DDL differences. An index on `department_id` helps many queries filtering/joining by FK, though the specific need for an index depends on the database and workload.

`@ForeignKey` and `nullable = false` assist with DDL generation, yet **when the schema is managed by Flyway/Liquibase or a DBA, the actual constraints in the database determine integrity**. Do not assume annotations automatically update every production environment.

### 2.3. Why is the FK placed in `employees`?

Each employee row only needs to store a single `department_id` value. If an employee moves from Engineering to Sales, you update one row:

```sql
UPDATE employees
SET department_id = 20
WHERE id = 1;
```

There is no need to add columns like `employee_id_1`, `employee_id_2` in the department table. This demonstrates how relational databases model a many-to-one association with a single FK on the "many" side.

**Do not place a `UNIQUE(department_id)` constraint** on a standard many-to-one relationship: uniqueness on `employees.department_id` would allow a department to be referenced by at most one employee and turn the effective cardinality into one-to-one.

## 3. What is the owning side?

In Hibernate/Jakarta Persistence, the **owning side** is the side whose changes are used by the ORM to manage the association value in the database—that is, the foreign key column or corresponding join structure.

With a unidirectional relationship:

```java
@Entity
class Employee {
    @ManyToOne
    @JoinColumn(name = "department_id")
    private Department department;
}
```

`Employee.department` is the owning side. Changing this field's value on a managed `Employee` can cause Hibernate to emit `UPDATE employees SET department_id = ...` upon flush/commit.

**Note:** the owning side is not necessarily the entity with "business authority" over the other entity. This is a technical term referring to **write ownership of the relationship mapping**, not user permissions, data ownership, or domain aggregate roles.

### 3.1. Updating the FK by changing the owning side

Suppose `employee` is a managed entity and `newDepartment` is also an entity existing in the database:

```java
Employee employee = em.find(Employee.class, employeeId);
Department newDepartment = em.find(Department.class, newDepartmentId);

employee.transferTo(newDepartment);

// Upon flush/commit, Hibernate may generate:
// UPDATE employees SET department_id = ? WHERE id = ?
```

If you want to ensure the FK points to a valid department, you can query it first or use `getReference` when you know the ID is valid and accept that an FK/existence error may surface later. For data coming from external requests, you should verify the department's existence and usage permissions according to business rules.

### 3.2. "Owning the association" does not mean cascade

`@ManyToOne` determines which side writes the FK, whereas `cascade` specifies **which lifecycle operations propagate from this entity to the associated entity**. These are two independent mechanisms.

An employee can **own the FK** `department_id` while having **no** permission to delete the department when the employee is deleted. Cascade configuration must follow the actual lifecycle rules of the domain.

## 4. Unidirectional relationship: `@ManyToOne` alone is enough

If the business logic only needs to find the department from an employee and does not need to iterate over all employees from a department, a unidirectional model is sufficient:

```text
Employee  --- @ManyToOne --->  Department
```

```java
Employee employee = em.find(Employee.class, 1L);
String departmentName = employee.getDepartment().getName();
```

`Department` does not need a `List<Employee>` field. The database still has the FK `employees.department_id`, and all employees of a department can be found using JPQL:

```java
List<Employee> employees = em.createQuery(
        """
        select e
        from Employee e
        where e.department.id = :departmentId
        order by e.id
        """,
        Employee.class
    )
    .setParameter("departmentId", 10L)
    .getResultList();
```

A unidirectional relationship keeps the model simple when the inverse collection is unnecessary. You do not need to write a bidirectional mapping just because the relationship can be viewed from both sides.

## 5. Bidirectional relationship: `@ManyToOne` and `@OneToMany(mappedBy = ...)`

When you need to retrieve a list of `Employee` instances from `Department`, add the inverse side using `@OneToMany`.

```java
import java.util.ArrayList;
import java.util.List;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.OneToMany;

@Entity
public class Department {
    @Id
    private Long id;

    @OneToMany(mappedBy = "department")
    private List<Employee> employees = new ArrayList<>();

    // Other attributes, constructors, and getters.
}
```

On `Employee`, keep:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "department_id", nullable = false)
private Department department;
```

Diagram:

```mermaid
flowchart LR
    D["Department.employees<br/>@OneToMany(mappedBy='department')"]
    E["Employee.department<br/>@ManyToOne + @JoinColumn"]
    FK["employees.department_id"]
    PK["departments.id"]
    D -.->|"inverse side, uses mappedBy"| E
    E -->|"owning side writes FK"| FK
    FK --> PK
```

**Only `Employee.department` is the owning side of the FK.** `Department.employees` is the **inverse side**, meaning the object representation of the relationship from the opposite direction.

### 5.1. `mappedBy` must be the Java property name

```java
@OneToMany(mappedBy = "department")
private List<Employee> employees;
```

The value `"department"` points to the **field/property name** `Employee.department` that is mapped with `@ManyToOne`. It is **not** the column name `department_id` and it is also not the entity name `Department`.

Incorrect example:

```java
// Wrong: department_id is the SQL column name, not the Java property.
@OneToMany(mappedBy = "department_id")
private List<Employee> employees;
```

Another mistake: declaring both sides as two separate owning relationships, which causes the ORM to interpret them as two inconsistent mappings or require an unintended join structure. Once you choose a bidirectional model with the FK on `Employee`, declare `@JoinColumn` on the `@ManyToOne` owning side and place `mappedBy` on the `@OneToMany` side.

### 5.2. Why might modifying only the collection fail to update the FK?

The following code changes the collection in memory:

```java
Department dept = em.find(Department.class, 10L);
Employee employee = em.find(Employee.class, 1L);

// Not enough to change the Employee's foreign key:
dept.getEmployees().add(employee);
```

If `Employee.department` still points to a different department, you have created **two inconsistent Java sides**. With a standard `mappedBy` mapping, Hibernate treats `Employee.department` as the source driving FK updates; merely adding to the inverse collection is not a reliable way to change `employees.department_id`.

Correct relationship example:

```java
Department dept = em.find(Department.class, 10L);
Employee employee = em.find(Employee.class, 1L);

employee.transferTo(dept); // Updates the owning side.
```

However, when you have a bidirectional relationship and the collection has already been loaded in the same persistence context, updating only the owning side can leave `Department.employees` holding a stale snapshot **in Java memory** until the object graph is synchronized again. Therefore, the application should maintain consistency across **both sides** using helper methods.

## 6. Helper methods for bidirectional synchronization

The following example designs a more complete entity pair. `Department.addEmployee(...)` synchronizes both the collection and the owning-side property:

```java
package com.example.company;

import java.util.ArrayList;
import java.util.Collections;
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

    @Column(nullable = false)
    private String name;

    @OneToMany(mappedBy = "department")
    private List<Employee> employees = new ArrayList<>();

    protected Department() {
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

    // Only allow external code to read the collection via a view.
    public List<Employee> getEmployees() {
        return Collections.unmodifiableList(employees);
    }

    public void addEmployee(Employee employee) {
        Objects.requireNonNull(employee);

        if (employee.getDepartment() == this) {
            if (!employees.contains(employee)) {
                employees.add(employee);
            }
            return;
        }

        Department old = employee.getDepartment();

        if (old != null) {
            old.employees.remove(employee);
        }

        employee.setDepartmentInternal(this);

        if (!employees.contains(employee)) {
            employees.add(employee);
        }
    }
}
```

The corresponding `Employee` entity:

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

    @Column(name = "full_name", nullable = false)
    private String fullName;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "department_id", nullable = false)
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

    // Package-private: relationship changes go through Department's helper.
    void setDepartmentInternal(Department department) {
        this.department = department;
    }
}
```

Usage:

```java
Department engineering = new Department("Engineering");
Employee employee = new Employee("An");

// Set both sides before persisting.
engineering.addEmployee(employee);

em.persist(engineering);
em.persist(employee);
```

Hibernate treats `employee.department` as the owning side, writing `department_id` in the `INSERT employees` statement. The `engineering.employees` collection is updated synchronously so that the in-memory domain model also reflects the new relationship.

### 6.1. Transferring an employee between two departments

```java
Department sales = em.find(Department.class, salesDepartmentId);
Employee employee = em.find(Employee.class, employeeId);

sales.addEmployee(employee);
```

The helper will:

1. Retrieve the employee's old department.
2. Remove the employee from the synchronized collection of the old department.
3. Assign `employee.department = sales`, changing the owning side.
4. Add the employee to the new department's collection.
5. Let Hibernate synchronize the FK during `flush/commit`.

This helper illustrates a bidirectional object graph with entities working within the same valid context. In production applications, you also need to consider department transfer business rules, entity equality, and how to handle very large or unloaded collections. Helpers calling `contains` or `remove` may initialize lazy collections and trigger unnecessary SQL; sometimes updating only the owning side and refreshing/re-reading collections at an appropriate boundary is more efficient.

### 6.2. Why is there no `removeEmployee` in the example?

The association above is declared **required**:

```java
@ManyToOne(optional = false)
@JoinColumn(nullable = false)
private Department department;
```

If you call `employee.setDepartmentInternal(null)` and then flush, the record violates the `department_id NOT NULL` requirement (or violates the object model rules). Removing an employee from a department requires one of the following business decisions:

- **Transfer to another department:** change the FK to the new department.
- **Allow employees without a department:** change the mapping to `optional = true`, column `nullable = true`, and adjust the business rules accordingly.
- **Delete the employee entity:** delete the employee according to the designed transaction and lifecycle; do not assume removing from the collection will automatically delete it.

Therefore, you should not write a `removeEmployee` helper that assigns `null` in a model with a required FK without clarifying the business rule first.

## 7. Java SE transaction example with Jakarta Persistence

Assume `EntityManagerFactory emf` has been created and managed according to the application lifecycle. For a persistence unit with `transaction-type="RESOURCE_LOCAL"`:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;

public class EmployeeService {

    private final EntityManagerFactory emf;

    public EmployeeService(EntityManagerFactory emf) {
        this.emf = emf;
    }

    public Long hire(String employeeName, Long departmentId) {
        EntityManager em = emf.createEntityManager();

        try {
            EntityTransaction tx = em.getTransaction();

            try {
                tx.begin();

                Department department =
                    em.find(Department.class, departmentId);

                if (department == null) {
                    throw new IllegalArgumentException(
                        "Department does not exist"
                    );
                }

                Employee employee = new Employee(employeeName);

                // Update both sides if the model has a collection.
                department.addEmployee(employee);

                // Department is already managed; Employee is still new.
                em.persist(employee);

                tx.commit();
                return employee.getId();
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

    public void transfer(Long employeeId, Long newDepartmentId) {
        EntityManager em = emf.createEntityManager();

        try {
            EntityTransaction tx = em.getTransaction();

            try {
                tx.begin();

                Employee employee =
                    em.find(Employee.class, employeeId);

                Department destination =
                    em.find(Department.class, newDepartmentId);

                if (employee == null || destination == null) {
                    throw new IllegalArgumentException(
                        "Employee or department does not exist"
                    );
                }

                destination.addEmployee(employee);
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

Here:

- `Department` retrieved via `find` is a managed entity in the current context.
- The new `Employee` is persisted, holding the FK through the `department` field.
- When transferring departments, `employee` is managed, so Hibernate **dirty-checks** it and updates the FK on flush/commit; there is no need to `persist` the employee again.
- Both Java sides are synchronized via the helper, while the SQL FK is determined by the owning side.
- `commit()` finishes the transaction; calling `flush()` alone does not replace `commit()`.

In Spring/Jakarta EE with framework- or container-managed transactions, you can use `@Transactional` and an injected entity manager instead of manually opening/closing each transaction as shown above.

## 8. Why is `@ManyToOne` EAGER by default and why should you consider LAZY?

By default in Jakarta Persistence, `@ManyToOne` has `fetch = FetchType.EAGER`. This represents a requirement for the provider to load the associated entity, though it **does not guarantee it will use a single SQL join**. Hibernate may choose a join or an additional query depending on the situation.

For example:

```java
@ManyToOne
private Department department;
```

By default, this is equivalent in fetch policy to:

```java
@ManyToOne(fetch = FetchType.EAGER)
private Department department;
```

In many applications, you should consider declaring:

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "department_id")
private Department department;
```

`FetchType.LAZY` in JPA is a **hint to the provider**. Hibernate supports lazy many-to-one via proxies or bytecode enhancement depending on the mapping, final classes/methods, configuration, and entity proxyability. Do not assume every case will successfully defer loading without inspecting the actual SQL/behavior.

### 8.1. Accessing a lazy association

```java
Employee employee = em.find(Employee.class, employeeId);

// Department may not be fully loaded yet here.
Department dept = employee.getDepartment();

// Accessing a field may cause Hibernate to initialize the proxy.
String deptName = dept.getName();
```

If the `EntityManager` is already closed and `Department` has not been initialized, accessing it can trigger a `LazyInitializationException`. Therefore:

- Fetch the needed data while the persistence context is still valid.
- Choose an explicit fetch plan in the query or use a DTO projection.
- Do not rely on extending sessions indefinitely or passing lazy proxies to workers to work around errors.

### 8.2. The N+1 problem

Suppose you load 100 employees and loop to get department names:

```java
List<Employee> employees = em.createQuery(
        "select e from Employee e",
        Employee.class
    )
    .getResultList();

for (Employee employee : employees) {
    System.out.println(employee.getDepartment().getName());
}
```

If the departments are not already loaded and not cached, Hibernate may issue:

- One query to fetch the list of employees.
- Multiple additional queries to fetch the accessed departments.

The number of queries depends on the number of distinct departments, the persistence context, caching, batch fetching, and configuration; "N+1" describes the pattern of the problem, not necessarily exactly 101 queries on every run.

### 8.3. `JOIN FETCH` solution for queries needing the department

```java
List<Employee> employees = em.createQuery(
        """
        select e
        from Employee e
        join fetch e.department
        where e.id in :employeeIds
        """,
        Employee.class
    )
    .setParameter("employeeIds", employeeIds)
    .getResultList();
```

`join fetch e.department` instructs JPA/Hibernate to load `Department` together with the employees in that query. For a required department mapping, an inner join is appropriate; if the relationship is optional, `left join fetch` can be used to avoid dropping employees without a department.

Other techniques:

- `@EntityGraph` or an application-constructed entity graph.
- DTO projections that select only the required columns.
- Hibernate batch fetching when loading lazy associations multiple times.
- Optimizing queries per use case instead of enabling global EAGER fetching.

A many-to-one `JOIN FETCH` is generally easier to control than fetching multiple collections simultaneously; when pagination or collection fetches are involved, you should check the specific limitations of the ORM.

### 8.4. Selecting only a few columns with a DTO projection

When you only need the employee name and department name, you do not have to load the entire entity graph:

```java
public record EmployeeView(
        Long employeeId,
        String employeeName,
        String departmentName
) {}
```

```java
List<EmployeeView> views = em.createQuery(
        """
        select new com.example.company.EmployeeView(
            e.id, e.fullName, d.name
        )
        from Employee e
        join e.department d
        """,
        EmployeeView.class
    )
    .getResultList();
```

This approach maps only the queried values into the DTO. The package/class must match a real class on the classpath, and the DTO constructor must accept the exact types and order of values.

## 9. `optional`, `nullable`, and nullable FKs

There are two related layers of rules:

- `@ManyToOne(optional = false)` declares that at the ORM model level, the associated entity must have a value.
- `@JoinColumn(nullable = false)` instructs DDL that the join column does not allow `NULL`.
- The actual `NOT NULL` in the database is a constraint enforced by the database.

Example of a required relationship:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "department_id", nullable = false)
private Department department;
```

Example of an optional relationship:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = true)
@JoinColumn(name = "mentor_id", nullable = true)
private Employee mentor;
```

In the mentor case, an employee might not have a mentor yet, so `employees.mentor_id` is allowed to be null. If it is null and the association is accessed:

```java
if (employee.getMentor() != null) {
    System.out.println(employee.getMentor().getFullName());
}
```

**Do not confuse a nullable FK with having no FK constraint**: a column may allow null, while any **non-null** value must still reference an existing record if a constraint exists.

### 9.1. Referencing an unsaved record

The following code can be invalid if `department` is transient and cascade persist is not configured:

```java
Department transientDepartment = new Department("Engineering");
Employee employee = new Employee("An");
transientDepartment.addEmployee(employee);

em.persist(employee);
// If department is not persisted and there is no cascade,
// Hibernate may report an unsaved transient instance at flush time.
```

The proactive approach:

```java
em.persist(transientDepartment);
em.persist(employee);
```

Within a context/transaction, Hibernate can order SQL statements to satisfy constraints. If the department already exists, load it via `em.find(...)` or obtain an appropriate reference before assigning it.

## 10. Cascade: what should propagate from Employee to Department?

`CascadeType` controls whether certain persistence operations **propagate along the association**:

```java
@ManyToOne(cascade = CascadeType.PERSIST)
private Department department;
```

This means: when persisting an employee, the persist operation can be forwarded to the department. However, in a typical many-to-one relationship, **`Department` is a shared object** among many employees and usually has an independent lifecycle. Therefore, you should not apply `CascadeType.ALL` unconditionally.

### 10.1. The danger of `CascadeType.REMOVE` on `@ManyToOne`

An example **to avoid** in an employee/department model:

```java
@ManyToOne(cascade = CascadeType.ALL)
private Department department;
```

`ALL` includes `REMOVE`. When deleting an employee, cascade remove may attempt to delete the department used by many other employees, leading to FK errors or unintended deletions.

A generally safer design:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "department_id", nullable = false)
private Department department;
```

Here no cascade is declared; `Department` is created/managed separately. If a domain has a "one"-side object completely dependent on the "many" side (rare for a true many-to-one relationship), analyze the lifecycle carefully before adding cascade.

### 10.2. Cascading from `Department` to `employees`

With a bidirectional relationship, you can configure certain cascades on `@OneToMany` if the department owns the lifecycle of its employees according to business logic, for example:

```java
@OneToMany(
    mappedBy = "department",
    cascade = {CascadeType.PERSIST, CascadeType.MERGE}
)
private List<Employee> employees = new ArrayList<>();
```

This allows propagating `persist`/`merge` from the department to the corresponding employees. **It does not change the owning side of the FK**: `Employee.department` still determines the `department_id` value.

Do not add cascade merely to "make Hibernate automatically update the relationship" when you only modify the inverse collection. The right approach is to update the owning side and keep both sides consistent.

### 10.3. `orphanRemoval` is not the default choice for every employee

`orphanRemoval = true` makes sense when a child entity **belongs to the parent entity's lifecycle** and removing it from the collection should delete it from the database:

```java
@OneToMany(
    mappedBy = "department",
    orphanRemoval = true
)
private List<Employee> employees = new ArrayList<>();
```

In a department/employee model, transferring an employee to another department **should not be interpreted as deleting that person from the system**. Thus, `orphanRemoval = true` is usually not used in this case. It is more suitable for truly dependent entities like `Order` and `OrderLine` under appropriate rules.

## 11. Foreign keys and deleting a referenced record

Suppose department `id = 10` currently has employees:

```sql
DELETE FROM departments WHERE id = 10;
```

The database has the constraint:

```sql
FOREIGN KEY (department_id) REFERENCES departments(id)
```

Without a special delete policy, the database normally rejects the deletion because `employees` rows still reference that department.

The application must choose a business rule:

1. **Prevent deleting the department** while employees remain.
2. **Transfer employees** to another department within a transaction before deletion.
3. **Allow an empty department** and set the FK to null, which requires changing the schema/mapping to nullable.
4. **Delete dependent employees**, only when the business genuinely permits it and controlled cascade or delete operations are designed.

Databases also have policies such as `ON DELETE CASCADE`, `ON DELETE SET NULL`, etc., depending on the DBMS. These policies are not the same as Hibernate `CascadeType`: one is database behavior on the FK, while the other is entity operation propagation in the ORM. If using database-level cascade, be mindful of Hibernate's persistence context/cache state when the database changes outside the operations tracked by the ORM.

## 12. Can `@JoinColumn` reference a non-PK column?

A standard `@ManyToOne` mapping references the **primary key** of the target entity. There are cases where you need to link via a business key or unique column:

```java
@Entity
@Table(name = "departments")
public class Department {
    @Id
    private Long id;

    @Column(name = "code", nullable = false, unique = true)
    private String code;
}
```

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(
    name = "department_code",
    referencedColumnName = "code"
)
private Department department;
```

This approach requires the target column to be unique and the FK/schema to match in the database. Non-PK reference mappings have Hibernate/dialect-specific details and can introduce complexity if the business code is allowed to change. For most applications, **referencing a stable PK** keeps models and migrations easier to control.

### 12.1. Composite foreign keys

When the target entity has a composite primary key, `@JoinColumns` can be used to map multiple FK columns:

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumns({
    @JoinColumn(
        name = "office_country",
        referencedColumnName = "country_code"
    ),
    @JoinColumn(
        name = "office_code",
        referencedColumnName = "office_code"
    )
})
private Office office;
```

This code assumes `Office` actually has a corresponding composite key mapped with `@EmbeddedId` or `@IdClass` and the schema has both referenced columns. The order, column names, and constraints must match. This is an extension of a regular `@ManyToOne`, not two separate associations.

## 13. Using `@ManyToOne` with Spring Data JPA

In Spring applications, repository/service beans typically receive a framework-managed entity manager. The same owning-side principles still apply:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class EmployeeAssignmentService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void transfer(
            Long employeeId,
            Long targetDepartmentId) {

        Employee employee =
            em.find(Employee.class, employeeId);

        Department target =
            em.find(Department.class, targetDepartmentId);

        if (employee == null || target == null) {
            throw new IllegalArgumentException(
                "Employee or department not found"
            );
        }

        // Change owning side and synchronize the object graph via helper.
        target.addEmployee(employee);
    }
}
```

Here, the transaction is managed by Spring. Hibernate dirty-checks the managed entity and issues SQL when the transaction flushes/commits. It is not mandatory to call `employeeRepository.save(employee)` just to dirty-check an already managed entity inside a transaction; however, Spring Data has its own repository usage conventions depending on the codebase architecture.

### 13.1. Risks when accepting entities directly from requests

Do not deserialize an entire JSON object containing `department` and call `merge`/`save` without verifying the ID and update permissions. A client could send a non-existent department, one belonging to another tenant, or an unintended entity graph.

A safer and more manageable API uses a DTO:

```java
public record TransferEmployeeRequest(Long departmentId) {}
```

The service receives `departmentId`, validates the target entity inside the transaction, and then assigns the link. This boundary clearly expresses the business decision and helps avoid accidentally cascading client-supplied data.

## 14. Understanding IDs, entities, and references

In an entity, the association field should be **`Department`**, not just a `Long departmentId`, if you want to leverage the ORM's relationship mapping:

```java
@ManyToOne
@JoinColumn(name = "department_id")
private Department department;
```

Hibernate will then manage joins and the FK value based on `department`'s identifier.

If the service only has an ID and knows for sure that the record exists, it can use:

```java
Department reference =
    em.getReference(Department.class, departmentId);

employee.transferTo(reference);
```

`getReference` can return a proxy and defer querying for state. It **does not guarantee** the record exists at call time; errors may surface when accessed or when the database checks the FK at flush/commit. For untrusted input or when an immediate "department does not exist" error is needed, `find` is generally easier to control.

### 14.1. Should you map both `departmentId` and `department`?

Sometimes code needs to read the raw FK without loading the association. You can map two properties to the same column, but you must prevent both from trying to write to the column:

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "department_id")
private Department department;

@Column(
    name = "department_id",
    insertable = false,
    updatable = false
)
private Long departmentId;
```

This is an advanced mapping. `department` continues to own FK updates; `departmentId` is a read-only view of the column. Be careful with the in-memory value after changing `department` before flushing/refreshing: the read-only field may not immediately synchronize as expected. Do not add dual mappings just to avoid understanding/planning fetches.

## 15. Concurrency issues when changing associations

Two transactions can simultaneously transfer the same employee to two different departments:

```text
Transaction A                    Transaction B
  load Employee #1                 load Employee #1
  set Department #10               set Department #20
  commit                           commit
```

Without a concurrency detection mechanism, the last update can overwrite the earlier one (*lost update*) depending on the SQL and isolation level used.

You can add `@Version`:

```java
import jakarta.persistence.Version;

@Version
private Long version;
```

When Hibernate updates a versioned entity, it checks the expected version to detect concurrent modifications and report an optimistic locking conflict. The application must decide whether to return an error, ask the user to reload, or perform a controlled retry. `@Version` does not replace the FK constraint: the FK still ensures the target department exists, while the version protects against concurrent updates on the employee.

### 15.1. Consistency when transferring between departments

Java helpers update collections within a single persistence context. In a multi-request system, a `department.employees` collection in another context may already be loaded and not yet reflect the new change. Do not assume every managed collection in every session updates automatically after a commit from another session. Use transactions, caching policies, and data refreshes/re-queries when you need the latest state.

## 16. When does Hibernate emit `INSERT`, `UPDATE`, and `SELECT`?

Example:

```java
Department department = em.find(Department.class, 10L);

Employee employee = new Employee("Lan");
department.addEmployee(employee);

em.persist(employee);
```

This may emit:

```sql
INSERT INTO employees (full_name, department_id)
VALUES ('Lan', 10);
```

For an existing entity:

```java
Employee employee = em.find(Employee.class, 1L);
Department target = em.find(Department.class, 20L);

target.addEmployee(employee);
```

Upon `flush/commit`:

```sql
UPDATE employees
SET department_id = 20
WHERE id = 1;
```

This is **logically illustrative** SQL, not an exact guarantee of query or column counts. Hibernate may include version columns, auditing, mapped fields, execute selects for lazy associations, or apply other optimizations depending on dialect and configuration. When using `GenerationType.IDENTITY`, the insert can also happen early to obtain the ID.

### 16.1. `flush()` vs. `commit()`

`flush()` requests synchronization of persistence context changes with the database; `commit()` successfully completes the transaction. An FK `UPDATE` statement may have already run during flush, but if the transaction rolls back, the change will not become a committed result.

### 16.2. Bulk updates bypass normal dirty checking

A JPQL bulk update:

```java
em.createQuery(
        """
        update Employee e
        set e.department = :target
        where e.id = :id
        """
    )
    .setParameter("target", target)
    .setParameter("id", employeeId)
    .executeUpdate();
```

This can affect the database directly without **automatically synchronizing entities/collections already loaded in the persistence context**. If mixing bulk updates with a managed object graph, plan appropriate flush/clear/refresh steps and consider caching. For transferring a single managed employee, changing `employee.department` within a transaction is usually easier to reason about.

## 17. Common misconceptions about `@ManyToOne`

| Misconception | Correct understanding |
|---|---|
| A many-to-one relationship requires creating a `List<Employee>` collection in `Department`. | No. A unidirectional mapping only needs `@ManyToOne` on `Employee`. |
| A department has many employees, so `Department` is the owning side. | The owning side of a standard FK is `Employee.department` because `department_id` resides in `employees`. |
| `mappedBy = "department_id"` because that is the SQL column name. | `mappedBy` points to the **Java property name** `department` on the owning entity. |
| Calling `department.getEmployees().add(employee)` alone always makes Hibernate change the FK. | You must update `employee.department`, which is the owning side, and keep the object graph consistent. |
| `@ManyToOne` is equivalent to `@OneToOne` if there is a single reference field. | One employee has one department, but many employees can share a department. A standard FK is not unique. |
| `fetch = LAZY` always guarantees no `SELECT` for the association. | LAZY is a hint; behavior also depends on the provider/mapping and when the application accesses the data. |
| `@ManyToOne` defaults to LAZY. | The JPA default is `EAGER`; you should choose the fetch plan intentionally. |
| `@JoinColumn(nullable = false)` is enough for the production database to have `NOT NULL`. | The actual database schema must have the corresponding constraint; the annotation aids DDL generation. |
| `optional = false` means the application does not need to check whether the department exists. | You must ensure the FK points to a valid row and handle business errors and database constraints. |
| `CascadeType.ALL` on `@ManyToOne` is a good way to auto-save the department. | It includes `REMOVE`, easily causing deletion of shared entities. Choose cascades based on lifecycle. |
| `orphanRemoval = true` when transferring an employee to another department automatically means "transfer". | It may cause the employee to be deleted because they no longer belong to the old collection; do not use it when the business logic only changes the FK. |
| FK constraints and ORM cascades are the same thing. | An FK enforces integrity in the DB; JPA/Hibernate cascade propagates entity operations. |
| Changing `employee.department` immediately updates collections in every session. | Other persistence contexts do not automatically update the object graphs they hold. |
| `@Version` replaces an FK. | Version helps detect concurrency conflicts; an FK guarantees a valid reference. |

## 18. Practice exercises

**Exercise 1 — Unidirectional mapping.** Create two tables `departments` and `employees`, and define `Employee.department` with `@ManyToOne` and `@JoinColumn(name = "department_id")`. Persist two employees in the same department and verify both rows reference the same FK.

**Exercise 2 — Transferring departments.** Inside a transaction, load an `Employee` and a new `Department`, then update the owning side. Observe the `UPDATE employees SET department_id = ...` SQL at flush/commit.

**Exercise 3 — Adding the inverse side.** Declare `Department.employees` with `@OneToMany(mappedBy = "department")`. Try modifying only the collection and check the FK in the database; then use a helper synchronizing both sides and compare.

**Exercise 4 — Required relationship.** Set `optional = false` and `nullable = false`. Try persisting an employee without a department and observe the exception at the appropriate validation/flush/commit point.

**Exercise 5 — N+1.** Load a list of employees, iterate accessing `getDepartment().getName()`, and compare the SQL count against JPQL with `join fetch e.department`.

**Exercise 6 — Cascade.** Experiment with intentionally configuring cascade persist; explain why `CascadeType.REMOVE` should not be enabled from an employee pointing to a shared department.

**Exercise 7 — Concurrency.** Add `@Version` to `Employee`, simulate two transactions concurrently transferring departments, and build a conflict-handling policy.

## 19. Key takeaways

- `@ManyToOne` describes an association from **many child entities to one parent/target entity**; `@JoinColumn` describes the FK column typically located on the "many"-side table.
- In a standard bidirectional mapping, the `Employee.department` field is the **owning side**; the `Department.employees` collection with `mappedBy = "department"` is the **inverse side**.
- **Change the owning side so Hibernate writes the FK**, while synchronizing the in-memory collection side if the bidirectional object graph needs to stay consistent.
- `@ManyToOne` defaults to `EAGER` per JPA. `LAZY` and queries using `join fetch`/entity graphs/DTO projections help control data loading depending on the situation.
- `optional` expresses the association requirement and `nullable` supports DDL; actual DB FKs/`NOT NULL` constraints enforce data integrity.
- Cascade and orphan removal are **lifecycle rules**, independent of FK ownership. Do not use `CascadeType.ALL` or `orphanRemoval` just to work around relationship mapping issues.
- Transactions, constraints, and optimistic locking work together to protect association updates during concurrent requests.

### References

- [Jakarta Persistence Specification 3.1 — Relationship mappings](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1)
- [Jakarta Persistence API — `ManyToOne`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/ManyToOne.html)
- [Jakarta Persistence API — `JoinColumn`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/JoinColumn.html)
- [Hibernate ORM 6.6 User Guide — Associations](https://docs.jboss.org/hibernate/orm/6.6/userguide/html_single/Hibernate_User_Guide.html#associations)
