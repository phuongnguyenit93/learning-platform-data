# Unidirectional, bidirectional relationships, and the meaning of `mappedBy`

## 1. How many directions can an entity relationship have?

In a relational database, a **foreign key** indicates that a record in one table references a record in another table. In Java Persistence (Jakarta Persistence/JPA), we express the link via a property referencing another entity. Hibernate ORM reads the annotations and synchronizes that relationship with the database.

For example, an employee belongs to a department:

~~~sql
CREATE TABLE departments (
    id BIGINT PRIMARY KEY,
    name VARCHAR(100) NOT NULL
);

CREATE TABLE employees (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    department_id BIGINT NOT NULL,
    CONSTRAINT fk_employee_department
        FOREIGN KEY (department_id) REFERENCES departments(id)
);
~~~

A row in `employees` contains `department_id`. In the Java model, however, there are at least two ways to design this.

**Unidirectional relationship:**

~~~text
Employee ── getDepartment() ──> Department

Employee has a department reference.
Department has no employees property.
~~~

**Bidirectional relationship:**

~~~text
Employee ── getDepartment() ──> Department
Employee <── getEmployees() ─── Department

Still only one FK: employees.department_id.
~~~

Directionality is a property of the **object model**, not necessarily the number of foreign keys. Unidirectional mapping does not prevent the application from writing SQL or JPQL to query in the reverse direction; it simply lacks a direct navigation property on the object.

This lesson belongs to the **Single-valued associations** topic, focusing on `@ManyToOne` and `@OneToOne`. To see `mappedBy` clearly, we also look at the inverse side of `@ManyToOne`, which is an `@OneToMany` collection.

After studying this lesson, you should be able to: read mappings and identify navigation directions; recognize the **owning side** and **inverse side**; use `mappedBy` with the exact Java property name; design unidirectional and bidirectional `@OneToOne`/`@ManyToOne` associations; synchronize both sides of a relationship in memory; and avoid common cascade, fetch, and foreign key mistakes.

## 2. Distinguishing navigation direction, owning side, and inverse side

These three concepts are related, yet **not synonymous**.

### Navigation direction

Unidirectional means only one class has a property referencing the other class. Bidirectional means both classes have properties allowing traversal to the object on the opposite side.

For example, `Employee.department` lets an employee access its department. Adding `Department.employees` lets a department access its list of employees.

### Owning side (the side managing the relationship)

In JPA, the **owning side** is the side whose mapping determines relationship changes in the database. For foreign-key relationships, this is usually the side defining `@JoinColumn` containing the foreign key.

~~~java
@ManyToOne
@JoinColumn(name = "department_id")
private Department department;
~~~

The `Employee.department` property is the owning side. Hibernate relies on this side to write `employees.department_id` when the relationship changes.

**The owning side does not mean the business owner, aggregate root, deletion authority, or cascade direction.** Those aspects must be decided separately.

### Inverse side

In a bidirectional relationship, the inverse side declares `mappedBy` to state that the association mapping is owned by a property **on the other entity**.

~~~java
@OneToMany(mappedBy = "department")
private List<Employee> employees;
~~~

The string `"department"` is the **Java property name** inside the `Employee` entity, not the SQL column name `department_id`, table name, or entity name.

~~~text
Employee.department
   @ManyToOne
   @JoinColumn(name = "department_id")
                  |
                  | owns employees.department_id
                  v
            DATABASE FOREIGN KEY
                  ^
                  |
Department.employees
   @OneToMany(mappedBy = "department")
   inverse: declares the reverse navigation path
~~~

Rule: in a bidirectional mapping, find the side with `mappedBy`; that is the **inverse side**. The property pointed to by the `mappedBy` string must be the corresponding owning side.

## 3. Unidirectional @ManyToOne: employee knows department

This is usually the simplest form of a single-valued association.

The `Department` class:

~~~java
package demo.hr;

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

    private String name;

    protected Department() {}

    public Department(String name) {
        this.name = name;
    }

    public Long getId() { return id; }
    public String getName() { return name; }
}
~~~

The `Employee` class:

~~~java
package demo.hr;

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

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "department_id", nullable = false)
    private Department department;

    protected Employee() {}

    public Employee(String fullName, Department department) {
        this.fullName = fullName;
        this.department = department;
    }

    public Long getId() { return id; }
    public String getFullName() { return fullName; }
    public Department getDepartment() { return department; }

    public void changeDepartment(Department department) {
        this.department = department;
    }
}
~~~

Meaning:

- `@ManyToOne`: multiple employees can point to the same department.
- `@JoinColumn(name = "department_id")`: the FK column in the `employees` table. If `name` is omitted, the provider uses default naming rules and naming strategy.
- `optional = false`: in the JPA model, the employee–department relationship is required.
- `nullable = false`: indicates DDL intent for `NOT NULL`, while the actual constraint must exist in the database.
- `fetch = FetchType.LAZY`: requests deferred loading of the department; exact behavior depends on Hibernate and the persistence context.
- There is no `Department.employees` field, so this is **unidirectional**.

Because `Employee.department` is the owning side, when a managed employee changes departments, Hibernate can update the foreign key:

~~~java
em.getTransaction().begin();

Employee employee = em.find(Employee.class, employeeId);
Department destination =
    em.getReference(Department.class, destinationDepartmentId);

employee.changeDepartment(destination);

em.getTransaction().commit();
~~~

The expected relationship SQL looks like:

~~~sql
UPDATE employees
SET department_id = ?
WHERE id = ?;
~~~

Exact timing and SQL depend on flush, transaction, ID strategy, and Hibernate version. `getReference` does not guarantee the ID exists; constraint violations or accessing a non-existent proxy may fail later.

### Still queryable in reverse without reverse navigation

Even though `Department` does not hold a collection, we can still query employees by department:

~~~java
List<Employee> members = em.createQuery(
        "select e from Employee e where e.department.id = :departmentId",
        Employee.class)
    .setParameter("departmentId", departmentId)
    .getResultList();
~~~

This is a key design decision point: **only add a bidirectional relationship if the object model actually needs reverse navigation**, not merely because the database allows querying in reverse.

### Persisting two new entities

~~~java
em.getTransaction().begin();

Department department = new Department("Engineering");
em.persist(department);

Employee an = new Employee("An", department);
Employee binh = new Employee("Binh", department);
em.persist(an);
em.persist(binh);

em.getTransaction().commit();
~~~

The example does not attach cascade on `@ManyToOne`, so `persist` is called for the department first. A department is usually shared by many employees; using `CascadeType.ALL` or `REMOVE` from employee to department could unintentionally delete shared data.

## 4. Bidirectional @ManyToOne / @OneToMany

If business logic frequently calls `department.getEmployees()`, add the collection on `Department`:

~~~java
import jakarta.persistence.OneToMany;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

// Add to the Department entity above:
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

void addEmployeeInternal(Employee employee) {
    if (!employees.contains(employee)) {
        employees.add(employee);
    }
}

void removeEmployeeInternal(Employee employee) {
    employees.remove(employee);
}
~~~

At the same time, update `changeDepartment` on `Employee` to synchronize both sides:

~~~java
public void changeDepartment(Department newDepartment) {
    if (newDepartment == null) {
        throw new IllegalArgumentException("department is required");
    }
    if (department == newDepartment) {
        return;
    }

    Department previous = department;
    if (previous != null) {
        previous.removeEmployeeInternal(this);
    }

    department = newDepartment;
    newDepartment.addEmployeeInternal(this);
}
~~~

This is a helper pattern for synchronizing the object graph, not mandatory JPA syntax. Production implementations must consider equality, detached entities, nullability, and rules for transferring employees between departments. The internal methods in the example must be in the same package or given appropriate visibility.

### Why mappedBy = "department"?

The collection belongs to `Department` but contains `Employee` entities. Hibernate looks at `Employee` for a field/property named exactly `department`:

~~~java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "department_id", nullable = false)
private Department department;
~~~

This very field is the owning side. `mappedBy` uses the **Java property name**, so the following are wrong:

~~~java
// WRONG: department_id is the column name in the database.
@OneToMany(mappedBy = "department_id")
private List<Employee> employees;

// WRONG: Department is the class name.
@OneToMany(mappedBy = "Department")
private List<Employee> employees;

// WRONG: employees is the collection name on the current side.
@OneToMany(mappedBy = "employees")
private List<Employee> employees;
~~~

If you rename `Employee.department` to `team`, you must update `mappedBy = "team"` even if the column name remains `department_id`. Conversely, renaming the column from `department_id` to `dept_id` does not require changing `mappedBy` if the field is still named `department`.

### Is modifying only the inverse collection enough?

No. This example changes only the in-memory list without changing the owning side:

~~~java
// Example of an incorrect approach, assuming the collection is directly modifiable:
Department destination = em.find(Department.class, newDepartmentId);
Employee employee = em.find(Employee.class, employeeId);

destination.getEmployees().add(employee); // modifies only the inverse side
~~~

Even if the collection allows `add`, `employee.department` still points to the old department. Hibernate relies on the owning side to update the FK, so the two sides can conflict and the database will not update as expected.

The right approach is using the helper:

~~~java
Department destination = em.find(Department.class, newDepartmentId);
Employee employee = em.find(Employee.class, employeeId);

destination.addEmployee(employee);
// Updates Employee.department and the related collections.
~~~

**Object graph synchronization** is the responsibility of Java code. **Foreign key synchronization** is determined by Hibernate based on the owning side.

### mappedBy is not cascade

~~~java
@OneToMany(mappedBy = "department")
private List<Employee> employees;
~~~

differs from:

~~~java
@OneToMany(mappedBy = "department", cascade = CascadeType.PERSIST)
private List<Employee> employees;
~~~

Both still have `Department.employees` as the inverse side. The second form adds cascade persist; it **does not transfer FK ownership**. Cascade is a lifecycle operation propagation rule, whereas `mappedBy` specifies where the relationship is mapped.

### Comparing unidirectional and bidirectional

| Criterion | Employee → Department | Employee ↔ Department |
|---|---|---|
| Property on Employee | `department` | `department` |
| Property on Department | None | `employees` |
| FK | `employees.department_id` | Still the same single FK |
| Owning side | Employee.department | Employee.department |
| Inverse side | None | Department.employees |
| `mappedBy` | Not used | `"department"` |
| Reverse navigation path | Requires a query | Has a Java collection |
| In-memory sync complexity | Lower | Must keep both sides consistent |

Choose a bidirectional relationship when you truly need to represent the reverse navigation path. Do not add every collection just to "make it bidirectional", because collections increase complexity in the object graph, lazy loading, and serialization.
## 5. Unidirectional @OneToOne: profile references account

A `@OneToOne` relationship expresses that a source entity references at most one target entity. Unlike `@ManyToOne`, a one-to-one design usually requires a **UNIQUE constraint on the foreign key column** so the database prevents two records from referencing the same target.

For example, a system has an accounts table and a profiles table:

~~~sql
CREATE TABLE accounts (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    email VARCHAR(150) NOT NULL UNIQUE
);

CREATE TABLE account_profiles (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    account_id BIGINT NOT NULL UNIQUE,
    display_name VARCHAR(120) NOT NULL,
    CONSTRAINT fk_profile_account
        FOREIGN KEY (account_id) REFERENCES accounts(id)
);
~~~

The `AccountProfile` side holds the foreign key:

~~~java
@Entity
@Table(name = "account_profiles")
public class AccountProfile {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "display_name", nullable = false, length = 120)
    private String displayName;

    @OneToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "account_id", nullable = false, unique = true)
    private Account account;

    protected AccountProfile() {}

    public AccountProfile(Account account, String displayName) {
        this.account = account;
        this.displayName = displayName;
    }

    public Long getId() { return id; }
    public Account getAccount() { return account; }
    public String getDisplayName() { return displayName; }
}
~~~

The `Account` entity does not yet contain a reference back to the profile:

~~~java
@Entity
@Table(name = "accounts")
public class Account {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true, length = 150)
    private String email;

    protected Account() {}

    public Account(String email) {
        this.email = email;
    }

    public Long getId() { return id; }
    public String getEmail() { return email; }
}
~~~

Imports are omitted in the snippet; it uses the corresponding annotations from `jakarta.persistence`, including `Entity`, `Table`, `Id`, `GeneratedValue`, `GenerationType`, `Column`, `OneToOne`, `JoinColumn`, and `FetchType`.

Diagram:

~~~text
AccountProfile ── account: Account ──> Account
       |
       +── account_profiles.account_id (FK + UNIQUE)
~~~

This is a **unidirectional** relationship from profile to account. `AccountProfile.account` is the owning side and `Account` has no inverse side.

`optional = false` and `nullable = false` state that a profile must point to an account. They **do not guarantee every account has a profile**; an account can exist without an `account_profiles` row. The `UNIQUE` constraint in the database enforces the rule that no two profiles point to the same account.

Persisting data:

~~~java
em.getTransaction().begin();

Account account = new Account("an@example.test");
em.persist(account);

AccountProfile profile = new AccountProfile(account, "An");
em.persist(profile);

em.getTransaction().commit();
~~~

Because the example does not configure cascade, both entities are persisted explicitly. Hibernate can insert the account first, then the profile with the FK to the account. SQL order and flush timing depend on the provider/ID strategy.

## 6. Bidirectional @OneToOne: where does mappedBy go?

Now we need both navigation paths:

~~~java
AccountProfile profile = account.getProfile();
Account owner = profile.getAccount();
~~~

We keep one foreign key on the `account_profiles` table; the `AccountProfile` entity remains the owning side:

~~~java
@OneToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "account_id", nullable = false, unique = true)
private Account account;
~~~

Add the inverse side to `Account`:

~~~java
@OneToOne(mappedBy = "account", fetch = FetchType.LAZY)
private AccountProfile profile;
~~~

`mappedBy = "account"` points to the **property name `AccountProfile.account`**. It does not point to the `account_id` column.

~~~text
Account ───── profile: AccountProfile ───────▶ AccountProfile
   ▲                 inverse                        |
   |                                                |
   └───────────── account: Account ◀────────────────┘
                    owning
                       |
            account_profiles.account_id (FK)
~~~

Since these are two directions of **the same relationship**, the database only needs the existing FK.

### 6.1. Helper method to synchronize both sides

One design approach is to prevent API callers from editing the two references independently. For example, `Account` only allows attaching a profile when it does not already have one:

~~~java
// Add to Account, along with importing OneToOne, FetchType, CascadeType:
@OneToOne(
    mappedBy = "account",
    fetch = FetchType.LAZY,
    cascade = CascadeType.PERSIST
)
private AccountProfile profile;

public AccountProfile getProfile() {
    return profile;
}

public void attachProfile(AccountProfile newProfile) {
    if (newProfile == null) {
        throw new IllegalArgumentException("profile is required");
    }
    if (profile != null && profile != newProfile) {
        throw new IllegalStateException("account already has a profile");
    }
    if (newProfile.getAccount() != null &&
        newProfile.getAccount() != this) {
        throw new IllegalStateException("profile belongs to another account");
    }

    profile = newProfile;
    newProfile.assignAccount(this);
}
~~~

And `AccountProfile` in the bidirectional variant has an internal method:

~~~java
// Constructor variant for the attachProfile approach:
public AccountProfile(String displayName) {
    this.displayName = displayName;
}

void assignAccount(Account owner) {
    this.account = owner;
}
~~~

Usage:

~~~java
em.getTransaction().begin();

Account account = new Account("binh@example.test");
AccountProfile profile = new AccountProfile("Binh");

account.attachProfile(profile);
em.persist(account); // Cascades PERSIST to profile.

em.getTransaction().commit();
~~~

The helper ensures `account.profile` and `profile.account` match. Hibernate uses `profile.account` (the owning side) to write the FK. Cascading persist from account to profile is **a lifecycle rule independent** of `mappedBy`.

This example is designed for attaching a profile once; detaching or replacing a profile requires separate rules for `NOT NULL`, the unique constraint, and deletion timing. If you only set `account.profile = profile` on the inverse side while leaving `profile.account` null, Hibernate does not have the right FK value to store the relationship.

### 6.2. Must the owning side always reside on Profile?

No. With `@OneToOne`, you can choose which table holds the FK. Two different designs:

~~~text
Design A:
account_profiles.account_id -> accounts.id

AccountProfile.account       @JoinColumn(name = "account_id")
Account.profile              @OneToOne(mappedBy = "account")

Design B:
accounts.profile_id -> account_profiles.id

Account.profile              @JoinColumn(name = "profile_id")
AccountProfile.account       @OneToOne(mappedBy = "profile")
~~~

In Design A, the owning side is `AccountProfile.account`. In Design B, the owning side is `Account.profile`. Choose based on the schema, lifecycle constraints, and business needs. Switching designs requires a migration, not just moving annotations.

By contrast, with a bidirectional `@ManyToOne` and `@OneToMany` pair, the `@ManyToOne` side is the owning side in this standard mapping.

### 6.3. Why not write @JoinColumn on both sides?

If you declare:

~~~java
// Account:
@OneToOne
@JoinColumn(name = "profile_id")
private AccountProfile profile;

// AccountProfile:
@OneToOne
@JoinColumn(name = "account_id")
private Account account;
~~~

Hibernate may interpret this as **two independent owning relationships**, rather than two directions of a single association. The DB could end up with two FK columns, Java code can hold two inconsistent values, and updating one side does not manage the other as expected.

If you want a bidirectional relationship with one FK, keep one owning side and one inverse side using `mappedBy`. Conversely, do not put `mappedBy` on both sides either, because then there is no valid owning side.
## 7. Shared primary key OneToOne with @MapsId

Besides using a separate FK column with `UNIQUE`, a one-to-one relationship can use a **shared primary key**: the profile's ID is the account's ID.

Illustrative schema:

~~~sql
CREATE TABLE accounts (
    id BIGINT PRIMARY KEY,
    email VARCHAR(150) NOT NULL
);

CREATE TABLE account_profiles (
    id BIGINT PRIMARY KEY,
    display_name VARCHAR(120) NOT NULL,
    CONSTRAINT fk_profile_account
        FOREIGN KEY (id) REFERENCES accounts(id)
);
~~~

Here `account_profiles.id` is simultaneously the PK and the FK to `accounts.id`; no second `account_id` column is needed.

JPA supports mapping this via `@MapsId`:

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.MapsId;
import jakarta.persistence.OneToOne;
import jakarta.persistence.Table;

@Entity
@Table(name = "account_profiles")
public class AccountProfile {
    @Id
    private Long id;

    @MapsId
    @OneToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "id")
    private Account account;

    @Column(name = "display_name", nullable = false, length = 120)
    private String displayName;

    protected AccountProfile() {}

    public AccountProfile(Account account, String displayName) {
        this.account = account;
        this.displayName = displayName;
    }

    public Long getId() { return id; }
    public Account getAccount() { return account; }
}
~~~

`@MapsId` states that the profile's identifier is derived from the identifier of the referenced account. Because the ID depends on the account, **do not declare an independent `@GeneratedValue`** for `AccountProfile.id` in this mapping. When persisting, the account must have a valid identifier according to the project's key generation mechanism.

If bidirectional access is needed, add to `Account`:

~~~java
@OneToOne(mappedBy = "account", fetch = FetchType.LAZY)
private AccountProfile profile;
~~~

`AccountProfile.account` remains the owning side, while `Account.profile` is the inverse side. The `mappedBy` value is still the Java property name `account`, **not the SQL column `id`**.

Benefits: a clean data schema, each profile has a single account by PK, and link and identity share one key. Drawbacks: lifecycle and key generation are tightly coupled to the account; detaching/moving a profile to another account is not a simple FK update.

### What about @PrimaryKeyJoinColumn?

`@PrimaryKeyJoinColumn` appears in some shared primary key designs and other mapping forms. However, for a one-to-one relationship with a derived ID, `@MapsId` generally expresses the intent more clearly: the child entity's ID depends on the association's ID. Do not mechanically copy old `@PrimaryKeyJoinColumn` examples while overlooking how Hibernate/JPA synchronizes identifiers.

## 8. Where can mappedBy appear?

| Association | Typical owning side | Inverse side using `mappedBy` |
|---|---|---|
| Unidirectional `@ManyToOne` | The `@ManyToOne` property | None |
| Bidirectional `@ManyToOne` / `@OneToMany` | `@ManyToOne` | `@OneToMany(mappedBy = "...")` |
| Unidirectional `@OneToOne` | Reference property with FK/mapping | None |
| Bidirectional `@OneToOne` | Side with `@JoinColumn` or owning mapping | Other side uses `@OneToOne(mappedBy = "...")` |
| Bidirectional `@ManyToMany` | Side managing the join table | Other side uses `@ManyToMany(mappedBy = "...")` |

`@ManyToOne` **does not have a `mappedBy` element**. In a many-to-one/one-to-many pair, `mappedBy` goes on the `@OneToMany` collection side.

A unidirectional `@OneToMany` does not use `mappedBy` because there is no `@ManyToOne` on the child entity to reference back. Depending on the mapping, JPA/the provider may use a default join table or configure an FK via `@JoinColumn`. That is a different model from a bidirectional `@ManyToOne`/`@OneToMany(mappedBy)` relationship.

In a standard bidirectional association, there is only **one owning side**. If both sides have `mappedBy` with no valid owner, the mapping may be rejected at Hibernate bootstrap. If both declare independent join columns, they can become two distinct associations.

### Example of renaming properties and columns

~~~java
// Employee entity:
@ManyToOne
@JoinColumn(name = "department_fk")
private Department team;
~~~

If the `Department` entity has the collection:

~~~java
@OneToMany(mappedBy = "team")
private List<Employee> members;
~~~

The correct value is `mappedBy = "team"`, regardless of the SQL column being named `department_fk`. If you rename the SQL column, update `@JoinColumn` and the migration, not `mappedBy`. If you rename the Java field `team` to `department`, update `mappedBy` accordingly.

## 9. Differences between mappedBy, JoinColumn, and JoinTable

These annotations often appear near one another but have distinct meanings.

### JoinColumn: the column forming the link

~~~java
@ManyToOne
@JoinColumn(name = "department_id")
private Department department;
~~~

`@JoinColumn` describes the FK column (or appropriate join column) and attributes such as `nullable`, `unique`, `referencedColumnName`. For a single-column PK, `referencedColumnName` can be omitted because the provider uses the target entity's PK according to mapping rules.

Explicit declaration example:

~~~java
@ManyToOne
@JoinColumn(
    name = "department_id",
    referencedColumnName = "id",
    nullable = false
)
private Department department;
~~~

`name` is the column on the table holding the FK, whereas `referencedColumnName` is the column on the referenced table. Do not swap these two names.

### mappedBy: the mapping is managed by the other side

~~~java
@OneToMany(mappedBy = "department")
private List<Employee> employees;
~~~

`mappedBy` **does not create or name an FK**. It links two Java properties as two directions of the same association. The inverse side does not need a separate `@JoinColumn` re-declaring the same FK.

### JoinTable: join table

An association can be stored using an intermediate table:

~~~text
account              account_profile_link           profile
id PK  <── account_id      profile_id ──>           id PK
             UNIQUE             UNIQUE
~~~

`@JoinTable` describes the intermediate table and its join columns. For a `@OneToOne` using a join table, uniqueness on both sides may be needed to preserve the right cardinality. This is a schema structure option when you do not want or cannot place an FK directly on one of the tables.

In most standard `@ManyToOne` or `@OneToOne` problems with a direct FK, `@JoinColumn` is easier to understand and less complex. Do not deduce that a bidirectional relationship must have a join table: **bidirectional is about object navigation, not table count**.
## 10. FetchType: having a bidirectional relationship does not mean preloaded

A Java relationship is an access path; whether the target data is already loaded is a separate matter.

By default in Jakarta Persistence:

| Mapping | Default `fetch` |
|---|---|
| `@ManyToOne` | `EAGER` |
| `@OneToOne` | `EAGER` |
| `@OneToMany` | `LAZY` |
| `@ManyToMany` | `LAZY` |

These are defaults of the **specification**, not advice to always keep them unchanged. `EAGER` requests that related data be loaded per fetch semantics, but does not guarantee every entity loads in a single SQL join. For to-one relationships, many projects intentionally choose `fetch = FetchType.LAZY` and inspect the actual SQL statements.

### 10.1. LAZY is a hint, not a rigid promise

Jakarta Persistence allows providers to treat `LAZY` as a hint in certain situations. Hibernate normally uses proxies or appropriate enhancement mechanisms for deferred loading. For the **inverse side of `@OneToOne`**, Hibernate may have to check whether the related entity exists before deciding if the value is null or a reference; in some configurations/versions, this triggers an extra query or requires bytecode enhancement to achieve the expected lazy behavior.

For example:

~~~java
@OneToOne(mappedBy = "account", fetch = FetchType.LAZY)
private AccountProfile profile;
~~~

does not guarantee `profile` will not be queried in every Hibernate version. When strict fetch optimization is required, verify the SQL executed on the exact provider/version you use.

### 10.2. LazyInitializationException

Suppose a service returns an `Employee` after closing the persistence context, and then the controller calls:

~~~java
employee.getDepartment().getName();
~~~

If the department has not been initialized, Hibernate may throw `LazyInitializationException`. Bidirectional relationships and `mappedBy` do not solve this issue. Suitable approaches usually involve designing transactions to cover the read use case, using queries that fetch the right scope, or constructing DTOs while the persistence context is still valid.

### 10.3. Fetch join when related data is needed

Example fetching employees along with their department:

~~~java
List<Employee> employees = em.createQuery(
        "select e from Employee e join fetch e.department " +
        "where e.id in :ids",
        Employee.class)
    .setParameter("ids", employeeIds)
    .getResultList();
~~~

When only a few fields are needed, a DTO projection may be more suitable than carrying the full object graph. `EntityGraph` is another standard JPA option for describing the set of attributes to load.

### 10.4. N+1 queries

For instance, fetching 100 employees and reading `employee.department.name` for each can cause the provider to issue multiple SQL queries depending on persistence context, batch fetching, and fetch plan. `EAGER` does not automatically eliminate N+1 either. A bidirectional relationship can introduce extra access paths and expose the issue, yet the direct cause is **how data is loaded**, not the presence of `mappedBy`.

Optimize by inspecting actual SQL, querying for the screen's needs, using fetch joins/entity graphs, batch fetching, or appropriate projections. Do not switch every relationship to `EAGER` to fix a specific lazy error.

## 11. Cascade and orphanRemoval are not mappedBy

When two directions exist, where to place cascade is a **lifecycle decision**. It does not decide which side writes the FK.

### 11.1. CascadeType.PERSIST

~~~java
@OneToOne(
    mappedBy = "account",
    cascade = CascadeType.PERSIST
)
private AccountProfile profile;
~~~

When persisting the account, the persist operation can propagate to the profile if the object graph is properly linked. The FK owner is still `AccountProfile.account`.

### 11.2. CascadeType.REMOVE

For a child entity belonging exclusively to a parent entity, you may want to delete the child when deleting the parent:

~~~java
@OneToOne(
    mappedBy = "account",
    cascade = { CascadeType.PERSIST, CascadeType.REMOVE }
)
private AccountProfile profile;
~~~

This can be appropriate if the profile has no independent lifecycle. However, you should not automatically use `CascadeType.REMOVE` from `Employee` to `Department`: a department is shared by many employees, so deleting one employee and propagating deletion to the department violates business logic and may cause an FK violation.

### 11.3. OrphanRemoval

`orphanRemoval = true` is supported on `@OneToOne` and `@OneToMany`. It relates to **deleting a child entity that no longer belongs to an exclusively owned relationship**, such as a profile no longer attached to an account.

~~~java
@OneToOne(
    mappedBy = "account",
    cascade = CascadeType.PERSIST,
    orphanRemoval = true
)
private AccountProfile profile;
~~~

Do not confuse them:

- `CascadeType.REMOVE`: propagates the remove operation when the parent is removed.
- `orphanRemoval = true`: handles a child detached from the relationship, under the applicable JPA conditions and semantics.

For a profile holding a `NOT NULL` FK, replacing or removing a profile must be designed around transactions, SQL ordering, and unique constraints. Casually setting it to null and immediately attaching another entity can hit uniqueness limits depending on flush order; do not treat `orphanRemoval` as a substitute for full lifecycle logic.

**Do not apply orphan removal to shared objects.** For example, transferring an employee from department A to B is typically `UPDATE employees.department_id`, not deleting the employee for leaving A's collection.

### 11.4. @Version and concurrency

`mappedBy` also does not guarantee safety when two transactions concurrently modify the same association. For entities requiring lost-update protection, consider `@Version` and appropriate transaction isolation. Having owner/inverse synchronized in one persistence context does not stop another transaction from concurrently modifying data.
## 12. Transactions and bidirectional consistency

### 12.1. The object graph can drift even when the foreign key is right

In a bidirectional relationship, JPA/Hibernate does not automatically force every Java reference assignment to update the reverse property at the same time. Example:

~~~java
Employee employee = em.find(Employee.class, employeeId);
Department destination = em.find(Department.class, destinationId);

// Modifying only the owning side:
employee.changeDepartment(destination);
~~~

If `changeDepartment` is a simple setter, Hibernate may update the FK properly upon flush, yet the `employees` collections of the two departments already loaded in the same persistence context may continue reflecting the stale state. Conversely, modifying only the inverse collection may leave the FK unchanged.

Thus, four concepts must be separated:

1. **Consistency in Java:** both properties describe the exact same link.
2. **Persistence synchronization:** Hibernate uses the owning side, dirty checking, and flush to write to the DB.
3. **Data integrity in the DB:** FKs, `UNIQUE`, `NOT NULL`, and other constraints actually exist.
4. **Concurrency:** transaction isolation and optimistic locking control interactions across different requests.

A bidirectional helper solves problem (1), while the other three require their respective mechanisms. Calling a getter on the inverse side does not make Hibernate "auto-fix" the owning side.

### 12.2. Using transactional services

In an integrated environment supporting `@Transactional`:

~~~java
@Transactional
public void transferEmployee(long employeeId, long destinationId) {
    Employee employee = em.find(Employee.class, employeeId);
    Department destination = em.find(Department.class, destinationId);

    if (employee == null || destination == null) {
        throw new IllegalArgumentException(
            "Unknown employee or department"
        );
    }

    employee.changeDepartment(destination);
}
~~~

This example assumes `Employee.changeDepartment` is the helper synchronizing both sides from earlier. `@Transactional` belongs to the framework's transaction mechanism or Jakarta Transactions supported by the integration environment; in Java SE with resource-local transactions, you must explicitly `begin`, `commit`, and `rollback`.

Do not keep an `EntityManager` or Hibernate `Session` open across multiple requests just to use lazy associations. Clearly define transaction boundaries and the data returned by services.

### 12.3. When the FK cannot be null

The mapping:

~~~java
@ManyToOne(optional = false)
@JoinColumn(name = "department_id", nullable = false)
private Department department;
~~~

is incompatible with "removing an employee from a department without moving them elsewhere" if the database has `NOT NULL`. Business logic must decide whether the employee is deleted, transferred to another department, or allowed to have an unassigned state with the schema updated accordingly.

Similarly, if a profile has a `NOT NULL` FK to an account, `profile.account = null` neither deletes the profile nor makes the FK nullable. To delete the profile, perform remove/orphanRemoval and keep the object graph consistent with the chosen lifecycle rules.

## 13. Choosing a model based on the use case

### Scenario A — An order only needs to know its customer

If code commonly navigates from `Order` to `Customer`, while the order list screen uses paginated queries, you can keep it unidirectional:

~~~java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "customer_id", nullable = false)
private Customer customer;
~~~

Reverse queries do not require `Customer.orders`:

~~~java
List<Order> orders = em.createQuery(
        "select o from Order o where o.customer.id = :customerId",
        Order.class)
    .setParameter("customerId", customerId)
    .setFirstResult(offset)
    .setMaxResults(pageSize)
    .getResultList();
~~~

A collection holding all of a customer's orders can grow very large. You do not have to model it on the entity just to read a single page of results.

### Scenario B — Team and Member are manipulated together in the same operation

When an action commonly inspects the team and adjusts members at the same time, bidirectional mapping can make the object model convenient:

~~~java
// Member:
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "team_id", nullable = false)
private Team team;

// Team:
@OneToMany(mappedBy = "team")
private List<Member> members = new ArrayList<>();
~~~

A helper is needed to update `member.team` and the corresponding collection. `mappedBy` does not decide whether to cascade persist or delete members when a team is deleted.

### Scenario C — Account and extended profile

When navigation is needed from both account to profile and back:

~~~java
// AccountProfile, owning side:
@OneToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "account_id", nullable = false, unique = true)
private Account account;

// Account, inverse side:
@OneToOne(mappedBy = "account", fetch = FetchType.LAZY)
private AccountProfile profile;
~~~

One FK in the profile table suffices. If an account can have at most one profile, ensure the database has an actual `UNIQUE(account_id)`. If the profile has an independent lifecycle, do not automatically enable `orphanRemoval`; if the profile completely depends on the account, consider cascade/orphan removal per business rules.

### Scenario D — Requiring one-to-one to hold even for SQL outside the ORM

If the `account_profiles` table already has duplicate `account_id` data, adding `@OneToOne` in Java does not remove violating data. Inspect and clean up the data, then use a migration to create the constraint independently of Hibernate:

~~~sql
ALTER TABLE account_profiles
ADD CONSTRAINT uk_account_profile_account UNIQUE (account_id);
~~~

Syntax, naming, and indexing strategies vary by database. If duplicate records remain, the migration fails; if external systems write directly, the DB constraint continues to protect cardinality.

## 14. Common mistakes and misconceptions

| Misconception or mistake | Correct understanding |
|---|---|
| `mappedBy` is the SQL column name | It is the **Java field/property name** on the owning side |
| Two Java directions mean two FKs | Usually still **one FK** |
| The side with `mappedBy` writes the FK | The side with `mappedBy` is inverse; the owner controls the link mapping |
| `mappedBy` controls cascade | Cascade is a separate lifecycle rule |
| Modifying the inverse collection is enough to move a child | You must modify the owning reference and synchronize the object graph |
| Putting `@JoinColumn` on both sides is always safe | It can create two independent associations |
| `@OneToOne` guarantees uniqueness in every DB | An actual unique constraint is needed in the schema |
| `fetch = LAZY` always avoids SQL | Depends on provider/version, especially for inverse one-to-one |
| EAGER guarantees no N+1 | EAGER can still generate secondary queries |
| Without a reverse collection, reverse queries are impossible | JPQL/SQL/repositories can be used |
| Owning side means permission to delete the parent | Owning side is strictly a mapping concept |
| Removing a collection element always deletes the row | Also depends on owner, cascade, orphanRemoval, and transaction |

### 14.1. Wrong mappedBy name at bootstrap

~~~java
// Employee:
private Department department;

// Department:
@OneToMany(mappedBy = "dept")
private List<Employee> employees;
~~~

Because `Employee` has no `dept` property, Hibernate can throw a mapping error at startup. Fix it to `mappedBy = "department"` or rename the Java property on Employee to match. Do not fix it using the SQL column name.

### 14.2. Adding only to the inverse collection and persisting

If the child does not point to the parent on the owning side, the FK may be null or incorrect. A helper can be called from the parent, yet it must update the property on the child. This is especially critical when `@JoinColumn(nullable = false)`: the database will reject the insert if the FK is missing.

### 14.3. Recursive equals, hashCode, and toString

In a bidirectional mapping:

~~~text
Department.toString()
  -> Employee.toString()
     -> Department.toString()
        -> ...
~~~

If `equals`, `hashCode`, or `toString` traverses the entire relation, `StackOverflowError`, unintended lazy queries, or `Set` bugs upon identity changes can occur. When using Lombok, control which fields are included in these methods instead of auto-generating them over all associations.

### 14.4. JSON cycles when returning entities directly

A serializer can follow:

~~~text
employee.department.employees[0].department.employees...
~~~

This is an API serialization problem for object graphs. Response-specific DTOs are usually easier to control than returning ORM entities directly; beyond cycles, you also have to watch lazy loading, sensitive data, and response size.

### 14.5. Slow queries after adding the reverse side

Adding `Department.employees` does not mean it is always loaded, but it opens the door for code to access a large collection. If the collection is iterated inside loops, N+1 can occur. Choose paginated queries or projections when only a list/filter is needed instead of loading the entire graph.

## 15. Reading SQL to reinforce what the owner means

### Changing departments

Java:

~~~java
employee.changeDepartment(destination);
~~~

Conceptual SQL:

~~~sql
UPDATE employees
SET department_id = ?
WHERE id = ?;
~~~

There is no `employees` column on the `departments` table. `Department.employees` is merely inverse navigation to the same FK.

### Creating a profile

Java:

~~~java
account.attachProfile(profile);
~~~

Conceptual SQL:

~~~sql
INSERT INTO account_profiles (account_id, display_name)
VALUES (?, ?);
~~~

No `profile` column is needed on `accounts` when the owning FK already resides on the profile table.

### Querying both sides

Loading employees with their department:

~~~sql
-- Illustrative SQL, not JPQL
SELECT e.*, d.*
FROM employees e
JOIN departments d ON d.id = e.department_id;
~~~

Corresponding JPQL:

~~~java
"select e from Employee e join fetch e.department"
~~~

Loading departments with their employees:

~~~java
"select distinct d from Department d left join fetch d.employees"
~~~

Fetch-joining a collection can multiply SQL rows, produce duplicate data in the intermediate result set, and affect pagination. Do not use it for every use case merely because a bidirectional relationship exists.

## 16. Self-practice exercises

**Exercise 1 — Identify the owner**

~~~java
@Entity
class Invoice {
    @ManyToOne
    @JoinColumn(name = "customer_id")
    private Customer customer;
}

@Entity
class Customer {
    @OneToMany(mappedBy = "customer")
    private List<Invoice> invoices;
}
~~~

Question: which table holds the FK? Which side is the owner? If you only modify `Customer.invoices`, is `customer_id` guaranteed to change?

*Guidance:* `invoices.customer_id` is the FK, `Invoice.customer` is the owning side, `Customer.invoices` is inverse. Modifying only the collection is not enough.

**Exercise 2 — Fix the mappedBy name**

~~~java
@Entity
class Book {
    @ManyToOne
    @JoinColumn(name = "publisher_id")
    private Publisher publishingHouse;
}

@Entity
class Publisher {
    @OneToMany(mappedBy = "publisher_id")
    private List<Book> books;
}
~~~

Question: what should `mappedBy` be changed to?

*Answer:* `mappedBy = "publishingHouse"`; `publisher_id` is the SQL column name.

**Exercise 3 — One-to-one and uniqueness**

Entity `UserSettings` uses `@OneToOne` to `User`, but the FK column has no unique constraint in the database. A SQL script outside the application inserts two settings for the same user. Can the JPA mapping prevent this?

*Guidance:* Not guaranteed. You must create and maintain an actual DB constraint and clean up duplicates before migrating.

**Exercise 4 — Add the reverse OneToOne side**

~~~java
// UserProfile:
@OneToOne
@JoinColumn(name = "user_id", unique = true)
private User user;
~~~

Question: to call `user.getProfile()`, what annotation should be added to `User`?

*Answer:* `@OneToOne(mappedBy = "user") private UserProfile profile;`. No new FK column is needed on the user table.

**Exercise 5 — Do not delete shared data**

Deleting a department does not mean all employees must be deleted. Should `cascade = CascadeType.ALL` be placed on `Department.employees`?

*Guidance:* Not by default. You must define rules to transfer departments or prevent deletion; inspect the effects of `REMOVE` and `orphanRemoval` before using them.

**Exercise 6 — Lazy inverse OneToOne**

`Account.profile` has `@OneToOne(mappedBy = "account", fetch = FetchType.LAZY)` yet SQL queries checking the profile still appear. Can you conclude `mappedBy` is wrong?

*Guidance:* Not necessarily. The inverse side may need to know whether the relationship exists; lazy loading behavior depends on the Hibernate version, proxies, and enhancement.

**Exercise 7 — Design question**

An application always retrieves orders by customer using a paginated query. Is it mandatory to create `Customer.orders`?

*Guidance:* No. A unidirectional `Order.customer` with a repository query suffices if reverse collection navigation is not needed in the object model.

## 17. Key takeaways

A **unidirectional relationship** has one navigation path from one entity to another. A **bidirectional relationship** has two Java navigation paths for the same association and can still have just one foreign key.

The **owning side** determines the association mapping written to the database. With a bidirectional `@ManyToOne`, the many-to-one property with `@JoinColumn` is the owner. With a bidirectional `@OneToOne`, look at the location of the FK/owning mapping to identify the owner.

**`mappedBy`** only appears on the inverse side and points to the **Java property name on the owning side**, not a table or column name. It does not control cascade, does not synchronize in-memory references, does not guarantee lazy fetching, and does not replace FK/unique constraints.

Whenever reading a Hibernate association, ask: **which way does Java navigate, where is the FK, which side is the owning side, and in which transaction will the state be loaded/written?** These four questions prevent most confusion regarding unidirectional, bidirectional mappings, and `mappedBy`.

### Official references

- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/) — `@ManyToOne`, `@OneToMany`, `@OneToOne`, `mappedBy`, cascade, and derived identities.
- [Hibernate ORM Documentation](https://docs.hibernate.org/orm/) — association mappings, bidirectional navigation, fetch, and persistence context by version.
- [Hibernate ORM 6.6 User Guide](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html) — detailed examples of associations and fetching.
- [Jakarta Persistence API](https://jakarta.ee/specifications/persistence/) — standard notes and element signatures of annotations.

> SQL examples illustrate the meaning of mappings; actual SQL also depends on dialect, naming strategy, and Hibernate configuration. In production environments, control the schema using migrations.
