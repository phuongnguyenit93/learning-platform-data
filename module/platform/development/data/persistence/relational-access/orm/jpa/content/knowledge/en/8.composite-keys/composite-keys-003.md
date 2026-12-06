# Mapping Composite Keys with `@IdClass`

In a relational data model, not every row is identified by a single `id` column. For example, an employee may be uniquely identified by **company code + employee number**, or an order line by **order ID + line sequence number**. Only the two values combined form the primary key.

Jakarta Persistence (JPA) supports mapping this case with **`@IdClass`**: on the entity, multiple attributes are annotated with `@Id`; a standalone Java class describes the **composite identifier value** for JPA to use in operations such as `EntityManager.find`. This lesson focuses on how to declare it, perform lookups, manage key lifecycles, map foreign key relationships, and avoid common pitfalls when using `@IdClass` in Java applications.

## 1. Starting from the Composite Key in the Database

Suppose an enterprise has multiple member companies. Each company assigns its own employee numbers, so `employee_number = 1001` can appear in two different companies:

```text
employees
+--------------+-----------------+--------------------+
| company_code | employee_number | full_name          |
+--------------+-----------------+--------------------+
| HCM          |            1001 | Nguyen Minh Anh    |
| HCM          |            1002 | Tran Quoc Bao      |
| HN           |            1001 | Le Thu Ha          |
+--------------+-----------------+--------------------+

PRIMARY KEY (company_code, employee_number)
```

The `employee_number` column **is not unique across the entire table**; `company_code` is not unique either. However, the **pair** `(company_code, employee_number)` is unique. The SQL schema can declare:

```sql
CREATE TABLE employees (
    company_code VARCHAR(12) NOT NULL,
    employee_number BIGINT NOT NULL,
    full_name VARCHAR(150) NOT NULL,
    hired_at DATE,
    CONSTRAINT pk_employees
        PRIMARY KEY (company_code, employee_number)
);
```

A composite primary key in the database guarantees:

- No two rows share the **same pair of values**.
- None of the primary key components can be null.
- Other tables can reference the value pair via a composite foreign key.
- Looking up by the full key identifies at most one row.

**Do not confuse a composite key with two independent primary keys.** A table has *one primary key constraint*, but that constraint spans multiple columns. In JPA, we need an identifier with multiple corresponding attributes.

## 2. The Role of `@IdClass`

### 2.1. Two Places Describing One Key

With `@IdClass`, the identifier is described across **two classes with distinct roles**:

1. **Entity:** holds the attributes mapped to key columns, each marked with `@Id`; it also defines `@Column`, relationships, and business fields.
2. **Primary key class:** a Java class used as the **key value object** when calling `find`, `getReference`, or APIs requiring a composite ID.

```text
Entity: Employee                         Key class: EmployeeId
+---------------------------------+      +------------------------+
| @Id String companyCode          |<---->| String companyCode     |
| @Id Long employeeNumber         |<---->| Long employeeNumber    |
| String fullName                 |      | equals()/hashCode()    |
| LocalDate hiredAt               |      | Serializable           |
+---------------------------------+      +------------------------+
          |
          | @Table / @Column
          v
  employees(company_code, employee_number, full_name, hired_at)
            PRIMARY KEY (company_code, employee_number)
```

An important distinction: **the entity is not required to have a field named `id` holding `EmployeeId`**. The key parts reside directly on the entity, while `EmployeeId` describes how to group them into one logical identifier.

### 2.2. Requirements for the Primary Key Class

Under JPA's `@IdClass` model, the key class should satisfy all of the following conditions:

| Requirement | Why It Is Needed |
|---|---|
| Publicly accessible class implementing `Serializable` | Allows JPA to pass/represent identity in a standard way |
| Has a `public` no-arg constructor | Allows the provider to instantiate key objects |
| Has key components matching the **names** of `@Id` attributes on the entity | JPA matches by property name, not by SQL column name |
| Has data types matching the entity's key attributes | Enables the provider to assemble/extract ID components accurately |
| Overrides `equals(Object)` and `hashCode()` using **all** key components | Equal key values must compare equal and produce the same hash |
| Keeps ID components stable after creation | Prevents identity errors and hash-based collection bugs |

When an `@Id` attribute is a relationship to a parent entity under **derived identity**, the type in the key class follows a special rule: it corresponds to **the primary key type of the referenced entity**, rather than the entity class itself. Section 7 provides a concrete example.

The key class **is not an `@Entity`** and does not put `@Id` on its own fields. With `@IdClass`, column mapping metadata belongs primarily on the entity. Do not add `@Embeddable` just because the key class has multiple fields; that is a different model meant for `@EmbeddedId`.

## 3. Complete Example: `EmployeeId` and `Employee`

### 3.1. Creating the Key Class `EmployeeId`

**`src/main/java/com/example/company/domain/EmployeeId.java`**

```java
package com.example.company.domain;

import java.io.Serializable;
import java.util.Objects;

public class EmployeeId implements Serializable {

    private static final long serialVersionUID = 1L;

    private String companyCode;
    private Long employeeNumber;

    public EmployeeId() {
        // No-arg constructor for JPA.
    }

    public EmployeeId(String companyCode, Long employeeNumber) {
        this.companyCode = Objects.requireNonNull(companyCode);
        this.employeeNumber = Objects.requireNonNull(employeeNumber);
    }

    public String getCompanyCode() {
        return companyCode;
    }

    public Long getEmployeeNumber() {
        return employeeNumber;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof EmployeeId that)) {
            return false;
        }
        return Objects.equals(companyCode, that.companyCode)
            && Objects.equals(employeeNumber, that.employeeNumber);
    }

    @Override
    public int hashCode() {
        return Objects.hash(companyCode, employeeNumber);
    }

    @Override
    public String toString() {
        return companyCode + "/" + employeeNumber;
    }
}
```

`equals` compares **both components**, because `(HCM, 1001)` and `(HN, 1001)` are two distinct keys. `hashCode` also uses both components following the same policy. If `equals` compares two fields while `hashCode` uses only one, Java still permits hash collisions, yet that hash design distributes poorly and masks bugs; most importantly, two objects considered equal must always have equal hash codes.

The no-arg constructor serves JPA; the parameterized constructor lets the application build a complete key and avoid `null` during lookups. The key class has private fields (`private`) and getters for its components; the provider maps them by matching property names.

Do not mutate `companyCode` or `employeeNumber` after using an `EmployeeId` as a `HashMap` key or `HashSet` element: changing the hash can make the collection unable to locate the element. A good usage convention is to **construct a complete key object and treat it as a behaviorally immutable value object**.

### 3.2. Creating the Entity Using `@IdClass`

**`src/main/java/com/example/company/domain/Employee.java`**

```java
package com.example.company.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.IdClass;
import jakarta.persistence.Table;

import java.time.LocalDate;
import java.util.Objects;

@Entity
@Table(name = "employees")
@IdClass(EmployeeId.class)
public class Employee {

    @Id
    @Column(name = "company_code",
            nullable = false, length = 12, updatable = false)
    private String companyCode;

    @Id
    @Column(name = "employee_number",
            nullable = false, updatable = false)
    private Long employeeNumber;

    @Column(name = "full_name", nullable = false, length = 150)
    private String fullName;

    @Column(name = "hired_at")
    private LocalDate hiredAt;

    protected Employee() {
        // JPA uses the no-arg constructor.
    }

    public Employee(
            String companyCode,
            Long employeeNumber,
            String fullName,
            LocalDate hiredAt) {

        this.companyCode = Objects.requireNonNull(companyCode);
        this.employeeNumber = Objects.requireNonNull(employeeNumber);
        this.fullName = Objects.requireNonNull(fullName);
        this.hiredAt = hiredAt;
    }

    public String getCompanyCode() {
        return companyCode;
    }

    public Long getEmployeeNumber() {
        return employeeNumber;
    }

    public String getFullName() {
        return fullName;
    }

    public LocalDate getHiredAt() {
        return hiredAt;
    }

    public void rename(String newName) {
        this.fullName = Objects.requireNonNull(newName);
    }
}
```

Look closely at the four lines mapping identity:

```java
@IdClass(EmployeeId.class)   // Declares the class representing the composite key.
public class Employee {
    @Id                       // First key component.
    private String companyCode;

    @Id                       // Second key component.
    private Long employeeNumber;
}
```

The two fields on the entity are named **`companyCode`** and **`employeeNumber`**, matching the fields in `EmployeeId` exactly. The SQL column names are `company_code` and `employee_number`; the difference in camelCase/snake_case spelling is completely normal because `@Column(name=...)` performs column mapping.

The `fullName` and `hiredAt` attributes are **not** part of the key, because editing an employee's name or hire date must not change the employee's identity.

### 3.3. Why Is `@IdClass` Placed on the Entity Rather Than the Key Class?

`@IdClass(EmployeeId.class)` tells the provider that when determining the identity of `Employee`, the `@Id`-annotated fields must be combined into a key of type `EmployeeId`. The `EmployeeId` class is ID data; it has no persistence lifecycle of its own, no separate table, and is not managed as an entity.

Example:

```java
EmployeeId id = new EmployeeId("HCM", 1001L);
Employee employee = entityManager.find(Employee.class, id);
```

JPA unpacks `id` into an equivalent predicate:

```sql
SELECT company_code, employee_number, full_name, hired_at
FROM employees
WHERE company_code = ?
  AND employee_number = ?;
```

Exact SQL, column ordering, aliases, and cache access depend on the provider; the example simply illustrates querying by the full key.

## 4. Field Access, Property Access, and Name Matching

JPA can map attributes through **fields** or through **getters/setters**. With `@IdClass`, the choice of access type must be consistent because **key attribute names are determined by the entity's access model**.

### 4.1. Field Access

In the `Employee` example, `@Id` is placed on the field:

```java
@Id
@Column(name = "company_code")
private String companyCode;
```

Therefore, the entity uses default field access in the relevant scope. The key class has a corresponding component named `companyCode`. `Employee` does not need a `getId()` method.

### 4.2. Property Access

Another entity may place `@Id` on getters:

```java
@Entity
@IdClass(ZoneId.class)
public class Zone {

    private String region;
    private String code;

    protected Zone() {}

    @Id
    public String getRegion() {
        return region;
    }

    protected void setRegion(String region) {
        this.region = region;
    }

    @Id
    public String getCode() {
        return code;
    }

    protected void setCode(String code) {
        this.code = code;
    }
}
```

`ZoneId` must then have components named `region` and `code`, both of type `String`. The getter `getRegion()` yields property name `region`, not `getRegion`. Setters are needed for JPA to populate values under property access, with visibility accessible to the provider.

**Avoid mixing `@Id` on fields with other mapping annotations on getters unintentionally.** If a design requires mixing them, use `@Access(AccessType.FIELD)` or `@Access(AccessType.PROPERTY)` appropriately and follow JPA metadata rules.

### 4.3. Mismatched Names and Types

The following declaration pairs **do not match**:

```java
// On the entity:
@Id
private Long employeeNumber;

// In the IdClass:
private Integer employeeNumber;  // Type mismatch: Integer differs from Long.
```

```java
// On the entity:
@Id
private String companyCode;

// In the IdClass:
private String company_code;     // Property name mismatch.
```

JPA does not use `@Column(name="company_code")` to infer a key-class field named `company_code`. It matches by **Java property name**, then checks the corresponding type.

Even `long` and `Long` should not be mixed casually between entity and key class. Keeping the exact same declared type avoids reflection and metadata differences across providers.

## 5. Creating, Reading, Updating, and Deleting an `@IdClass` Entity

### 5.1. Inserting a Record

In a Java SE application using a `RESOURCE_LOCAL` persistence unit, assuming an open `EntityManager em`:

```java
Employee employee = new Employee(
    "HCM",
    1001L,
    "Nguyen Minh Anh",
    LocalDate.of(2026, 1, 10)
);

EntityTransaction tx = em.getTransaction();
tx.begin();
try {
    em.persist(employee);
    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
}
```

The example requires appropriate imports, including `EntityTransaction` and `LocalDate`. In Jakarta EE or Spring managing JTA/transactions, do not manually invoke `getTransaction()` in this `RESOURCE_LOCAL` pattern.

Because both key components are application-assigned, the object must have valid **`companyCode` and `employeeNumber` before `persist`**. With assigned keys, JPA does not automatically look up an available employee number or generate a company code.

### 5.2. Looking Up with `EntityManager.find`

`find` takes **one `EmployeeId` object**, not two separate key parameters:

```java
EmployeeId key = new EmployeeId("HCM", 1001L);

Employee employee = em.find(Employee.class, key);

if (employee != null) {
    System.out.println(employee.getFullName());
}
```

If not found, `find` returns `null` when the query is valid and no other errors occur. You can also use `getReference` when you only need a provider-managed reference; handling of non-existent entities and lazy proxies depends on access time.

There is no standard JPA API like:

```java
// Not a standard EntityManager.find invocation:
em.find(Employee.class, "HCM", 1001L);
```

### 5.3. JPQL Queries

A common point of confusion with `@EmbeddedId`: the key parts live **directly on the entity**, so JPQL accesses them as:

```java
List<Employee> employees = em.createQuery(
        "select e from Employee e " +
        "where e.companyCode = :code " +
        "order by e.employeeNumber",
        Employee.class)
    .setParameter("code", "HCM")
    .getResultList();
```

Finding one exact key:

```java
Employee employee = em.createQuery(
        "select e from Employee e " +
        "where e.companyCode = :code " +
        "and e.employeeNumber = :number",
        Employee.class)
    .setParameter("code", "HCM")
    .setParameter("number", 1001L)
    .getSingleResult();
```

`getSingleResult()` can throw `NoResultException` if nothing matches; `find` is usually more convenient when you already have the full key. In JPQL, `e.companyCode` is the standard Java property path—**do not use the SQL name `company_code`**.

Because the sample entity has no `id` field, `e.id.companyCode` is not a valid property path on it. That access style belongs to `@EmbeddedId`, not the default `@IdClass` structure.

### 5.4. Updating Non-Key Fields

After reading the entity inside a transaction:

```java
Employee employee = em.find(
    Employee.class,
    new EmployeeId("HCM", 1001L)
);

if (employee == null) {
    throw new IllegalArgumentException("Employee not found");
}
employee.rename("Nguyen Minh Anh Updated");
```

If `employee` is managed, JPA detects the change to `fullName` and synchronizes a SQL `UPDATE` on flush/commit. The WHERE clause uses **all key components**. There is no need to create a new ID merely because an employee's name changed.

### 5.5. Deleting and Checking Existence

```java
EmployeeId key = new EmployeeId("HCM", 1001L);
Employee employee = em.find(Employee.class, key);

if (employee != null) {
    em.remove(employee);
}
```

This must run inside an appropriate write transaction. If other tables reference the composite key, the database may reject the delete due to foreign keys. Cascading and deletion policies are business decisions, not resolved automatically by `@IdClass` alone.

## 6. `@IdClass` and Identifier Lifecycle

### 6.1. Composite Keys Should Have All Values Before Saving

In the `EmployeeId(companyCode, employeeNumber)` example, both components are **assigned** before `persist`. Placing `@GeneratedValue` on one component of a composite key is **not guaranteed to be portable** across JPA providers: the specification does not require supporting automatic key generation for all composite ID structures as it does for single keys.

An example not to treat as portable JPA configuration:

```java
@Id
private String companyCode;

@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long employeeNumber;
```

A specific provider might support a variant, but you must rely on that provider's documentation, schema, and INSERT behavior rather than assuming it is a universal rule.

If you need keys generated at save time, consider:

- Pre-allocating all key components via a controlled numbering service.
- Using a **single surrogate ID** generated by the database and placing a unique constraint on the business attribute tuple.
- If the key includes an association to a parent entity with a generated ID, ensuring the parent has a valid key before persisting the child and choosing the appropriate derived identity mapping.

### 6.2. Do Not Mutate `@Id` Components of a Managed Entity

The following is a dangerous mutation:

```java
Employee employee = em.find(
    Employee.class,
    new EmployeeId("HCM", 1001L)
);

// Do not do this:
employee.setCompanyCode("HN");
```

If you change `companyCode` on a managed object, the identity tracked by the persistence context no longer matches. The provider may fail on flush or exhibit unexpected behavior. In the database, child rows referencing the old key can also be affected.

For this reason, the `Employee` example does not expose setters for `companyCode` and `employeeNumber`. Moving an employee between companies requires a clear business model: changing a non-identifying attribute, creating a new record, or using a surrogate primary key independent of company code, depending on data requirements.

### 6.3. Managed, Detached, and Merged

`@IdClass` does not alter JPA lifecycle rules:

```text
new Employee(...): transient, pre-assigned key
       |
       | persist()
       v
managed in persistence context
       |
       | detach()/close()
       v
detached, still retaining companyCode and employeeNumber
       |
       | merge()
       v
managed instance is returned
```

`merge(detachedEmployee)` returns a managed instance; the passed-in object does not itself become managed. Both may share the same key pair yet remain two distinct Java objects.

`@IdClass` describes how JPA identifies an entity; **it does not automatically generate `equals`/`hashCode` on the entity**. Comparing two entity instances across multiple persistence contexts requires its own equality policy. The mandatory `equals`/`hashCode` contract on the **`EmployeeId` key class** does not mean the `Employee` entity automatically compares equal by those two fields.

## 7. `@IdClass` Combined with Associations: Derived Identity

A very common scenario is a child entity's key consisting of **the parent entity's key + a sequence number within the parent**. For instance, each order has lines 1, 2, 3...:

```text
purchase_orders
+----+------------+
| id | status     |
+----+------------+
| 42 | CREATED    |
+----+------------+
    |
    | FK: purchase_order_id
    v
purchase_order_lines
+-------------------+---------+----------+
| purchase_order_id | line_no | quantity |
+-------------------+---------+----------+
|                42 |       1 |        2 |
|                42 |       2 |        1 |
+-------------------+---------+----------+

PRIMARY KEY (purchase_order_id, line_no)
FOREIGN KEY (purchase_order_id) REFERENCES purchase_orders(id)
```

### 7.1. Parent Entity with a Single Key

```java
package com.example.shop.domain;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    private Long id;

    private String status;

    protected PurchaseOrder() {
    }

    public PurchaseOrder(Long id, String status) {
        this.id = id;
        this.status = status;
    }

    public Long getId() {
        return id;
    }
}
```

To keep focus on `@IdClass`, this example assumes the order ID is assigned before adding lines.

### 7.2. Order Line Key Class

**`PurchaseOrderLineId.java`**

```java
package com.example.shop.domain;

import java.io.Serializable;
import java.util.Objects;

public class PurchaseOrderLineId implements Serializable {

    private static final long serialVersionUID = 1L;

    // Name "order" matches the @Id property in the child entity.
    // Type Long matches the primary key type of PurchaseOrder.
    private Long order;

    private Integer lineNo;

    public PurchaseOrderLineId() {
    }

    public PurchaseOrderLineId(Long order, Integer lineNo) {
        this.order = Objects.requireNonNull(order);
        this.lineNo = Objects.requireNonNull(lineNo);
    }

    public Long getOrder() {
        return order;
    }

    public Integer getLineNo() {
        return lineNo;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof PurchaseOrderLineId that)) return false;

        return Objects.equals(order, that.order)
            && Objects.equals(lineNo, that.lineNo);
    }

    @Override
    public int hashCode() {
        return Objects.hash(order, lineNo);
    }
}
```

### 7.3. Child Entity with an Association Participating in the Key

**`PurchaseOrderLine.java`**

```java
package com.example.shop.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.Id;
import jakarta.persistence.IdClass;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

@Entity
@Table(name = "purchase_order_lines")
@IdClass(PurchaseOrderLineId.class)
public class PurchaseOrderLine {

    @Id
    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(
        name = "purchase_order_id",
        referencedColumnName = "id",
        nullable = false
    )
    private PurchaseOrder order;

    @Id
    @Column(name = "line_no", nullable = false, updatable = false)
    private Integer lineNo;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    protected PurchaseOrderLine() {
    }

    public PurchaseOrderLine(
            PurchaseOrder order, Integer lineNo, int quantity) {
        this.order = order;
        this.lineNo = lineNo;
        this.quantity = quantity;
    }

    public PurchaseOrder getOrder() {
        return order;
    }

    public Integer getLineNo() {
        return lineNo;
    }
}
```

**Important distinction:** in the child entity, the `order` attribute has type `PurchaseOrder` because it is a `@ManyToOne` association. However, in `PurchaseOrderLineId`, the attribute **with the same name `order`** has type **`Long`**, which is the primary key type of `PurchaseOrder`.

This is a key exception to the rule that "`@Id` names and types must match identically between entity and IdClass": when an `@Id` attribute is a relationship to a parent entity in a **derived identity** setup, the corresponding field in the key class takes the ID type of the parent entity. Do not change it to `private PurchaseOrder order` in the key class just because the entity uses `PurchaseOrder`; that violates the standard derived-identity key class model.

### 7.4. Corresponding SQL Schema

```sql
CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    status VARCHAR(40) NOT NULL
);

CREATE TABLE purchase_order_lines (
    purchase_order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL,
    quantity INTEGER NOT NULL,
    CONSTRAINT pk_purchase_order_lines
        PRIMARY KEY (purchase_order_id, line_no),
    CONSTRAINT fk_line_order
        FOREIGN KEY (purchase_order_id)
        REFERENCES purchase_orders(id)
);
```

We can look up line 2 of order 42:

```java
PurchaseOrderLineId key =
    new PurchaseOrderLineId(42L, 2);

PurchaseOrderLine line =
    entityManager.find(PurchaseOrderLine.class, key);
```

From JPA's perspective, the key is still `PurchaseOrderLineId`. From SQL's perspective, the lookup predicate uses both `purchase_order_id` and `line_no`.

### 7.5. Order of Saving Parent and Child

When a child's key depends on the parent's key, the parent entity must have a valid identifier before JPA needs to write the child record. If the parent uses `@GeneratedValue(IDENTITY)` and does not yet have an ID, how you persist the parent, cascade, and flush affects when the ID becomes available.

Do not assume that creating `new PurchaseOrderLine(new PurchaseOrder(...), 1, ...)` automatically saves both parent and child. If you want `PERSIST` cascading, declare it and understand the aggregate boundary. For this lesson, examples use an existing or already-persisted parent to keep the model transparent.

## 8. `@IdClass` vs. `@EmbeddedId`

JPA has two standard ways to represent a composite key. The same two-column key can use either:

### 8.1. With `@IdClass`

```java
@Entity
@IdClass(EmployeeId.class)
public class Employee {

    @Id
    private String companyCode;

    @Id
    private Long employeeNumber;

    private String fullName;
}
```

JPQL accesses key parts directly:

```jpql
select e
from Employee e
where e.companyCode = :code
  and e.employeeNumber = :number
```

### 8.2. With `@EmbeddedId`

```java
@Embeddable
public class EmployeeKey implements Serializable {

    private String companyCode;
    private Long employeeNumber;

    public EmployeeKey() {
    }

    // Constructors, getters, equals, and hashCode...
}

@Entity
public class Employee {

    @EmbeddedId
    private EmployeeKey id;

    private String fullName;
}
```

JPQL traverses through the ID object:

```jpql
select e
from Employee e
where e.id.companyCode = :code
  and e.id.employeeNumber = :number
```

Comparison table:

| Criterion | `@IdClass` | `@EmbeddedId` |
|---|---|---|
| Location of identifier attributes in entity | Multiple `@Id` fields/properties directly on the entity | One `@EmbeddedId` field/property holding the key object |
| ID class | Java class with matching component names/types; `Serializable` and equality/hash | `@Embeddable` class with value-object equality/hash and mappings |
| JPQL path | `e.companyCode`, `e.employeeNumber` | `e.id.companyCode`, `e.id.employeeNumber` |
| Accessing key parts in Java | `employee.getCompanyCode()` | `employee.getId().getCompanyCode()` |
| Metadata on entity | `@Id` declared on each attribute | `@EmbeddedId` declared on a single attribute |
| When an association is part of the ID | Can use `@Id @ManyToOne` under derived identity rules | Typically uses `@MapsId` linking the association to the embedded key |
| Key passed to `find` | An instance of the IdClass | An instance of the embedded ID class |
| Domain value | Fits when the app frequently works directly with key fields on the entity | Fits when grouping the key as an explicit value object |

Do not use **both `@IdClass` and `@EmbeddedId` simultaneously for the same entity key** without a specific, clearly supported reason and model. Choose one primary representation to avoid conflicting metadata and confusing code.

### 8.3. When to Choose `@IdClass`?

`@IdClass` is often convenient when:

- The entity already has individual key attributes and queries frequently filter on them.
- You want to keep getters for the ID components directly on the entity.
- A legacy model already uses multiple fields marked with `@Id`.
- One of the key components is an association expressed via `@Id @ManyToOne` under derived identity.

`@EmbeddedId` can be convenient when the domain wants the key object as **a value object passed around and reused frequently**, or when organizing all key component metadata inside a single embeddable class. Performance should not be judged by annotation alone: SQL, schema, indexes, queries, and the provider determine actual cost.

## 9. `equals` and `hashCode`: Key Class vs. Entity

### 9.1. Why Must a Key Class Have Value Equality?

Two separately created key objects:

```java
EmployeeId left = new EmployeeId("HCM", 1001L);
EmployeeId right = new EmployeeId("HCM", 1001L);

System.out.println(left == right);      // false
System.out.println(left.equals(right)); // true
```

`left` and `right` are two distinct Java objects representing **the same database key**. JPA requires the key class to implement value-based equality because APIs, caches, and internal Java structures may need to recognize them as the same identifier.

The attributes used in `equals` must include all key components. Using only `employeeNumber`, for instance, would treat `(HCM,1001)` and `(HN,1001)` as equal, breaking the meaning of the composite key.

### 9.2. Java Contract and Immutability

Core contract:

- `a.equals(a)` is true.
- `equals` must be symmetric, transitive, and consistent when compared values do not change.
- If `a.equals(b)` is true, `a.hashCode() == b.hashCode()` must hold.
- Key values used in `HashMap`/`HashSet` must not change while stored in the collection.

Incorrect example:

```java
@Override
public boolean equals(Object other) {
    if (!(other instanceof EmployeeId that)) return false;
    return Objects.equals(employeeNumber, that.employeeNumber);
    // Omits companyCode => two companies could collide on the same employeeNumber.
}
```

Another incorrect example:

```java
@Override
public int hashCode() {
    return Objects.hash(companyCode, employeeNumber, System.nanoTime());
    // Unstable hash even for the exact same key.
}
```

`hashCode` must never use clocks, mutable non-key state, lazy associations, or random values. For keys with two strings, define string normalization rules (casing, whitespace, Unicode) before creating and storing keys; if the database uses a case-insensitive collation while Java compares case-sensitively, the two layers can disagree on uniqueness.

### 9.3. Does the `Employee` Entity Need to Override Equality?

`@IdClass` **does not force the entity to override `equals`/`hashCode`**. If the application only works with entities inside a single persistence context, reference equality may suffice. If you need to compare managed and detached instances across different contexts, choose an entity equality policy carefully considering proxies, inheritance, null IDs, and multi-tenancy.

Do not blindly copy `equals` from `EmployeeId` onto the entity and tack on all business fields. Changing `fullName` does not change identity, so equality involving mutable fields easily becomes inconsistent.

## 10. Composite Keys with Multi-Tenancy, Relationships, and Indexes

### 10.1. Multi-Tenancy and Uniqueness Scope

A common scenario: a key consisting of `tenant_id` + `record_no`. Two tenants can both have record number 17 without colliding:

```sql
CREATE TABLE tenant_documents (
    tenant_id VARCHAR(36) NOT NULL,
    record_no BIGINT NOT NULL,
    title VARCHAR(255) NOT NULL,
    PRIMARY KEY (tenant_id, record_no)
);
```

The application must **always pass the right tenant** when calling `find` or writing queries. Having a composite key does not enforce authorization: a user from tenant A must not access tenant B's data simply by knowing a `(tenant_id, record_no)` pair.

If tenants are actually isolated into separate databases, the same `record_no` in two databases still represents two entities in two distinct storage scopes. When aggregating objects across multiple sources, the key class may need to include scope info or objects must not be mixed as if they shared one identity space.

### 10.2. Composite Foreign Keys Must Include All Components

Suppose `employee_assignments` references `employees`:

```sql
CREATE TABLE employee_assignments (
    assignment_id BIGINT PRIMARY KEY,
    company_code VARCHAR(12) NOT NULL,
    employee_number BIGINT NOT NULL,
    project_code VARCHAR(24) NOT NULL,
    CONSTRAINT fk_assignment_employee
        FOREIGN KEY (company_code, employee_number)
        REFERENCES employees(company_code, employee_number)
);
```

If you store only `employee_number` as the foreign key, the record cannot identify which company the employee belongs to. This can corrupt data even if Java has all ID fields.

Mapping example:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumns({
    @JoinColumn(
        name = "company_code",
        referencedColumnName = "company_code"
    ),
    @JoinColumn(
        name = "employee_number",
        referencedColumnName = "employee_number"
    )
})
private Employee employee;
```

When using this, import `jakarta.persistence.JoinColumns` and `JoinColumn`. Here `EmployeeAssignment` can have its own single key `assignmentId`; a composite foreign key to `Employee` does not require `EmployeeAssignment` itself to use a composite primary key.

### 10.3. Column Order in Indexes

A B-tree index on `(company_code, employee_number)` usually supports queries filtering on both components and many queries filtering on the leading `company_code` component well. Queries filtering solely on `employee_number` may not utilize that index as effectively as one with a suitable prefix, depending on the database and execution plan.

Therefore, **column order in the primary key/index and actual query patterns** must be weighed during schema design. The `@IdClass` annotation does not automatically optimize SQL predicates or decide secondary indexes.

## 11. Common Configuration Mistakes

| Symptom / Mistake | Cause | Resolution |
|---|---|---|
| Provider reports primary-key class mismatch with entity | Field name in IdClass differs from `@Id` property name | Match Java names identically; do not substitute SQL column names |
| ID component type mismatch | Entity uses `Long`, IdClass uses `Integer` or another type | Match types; mind the derived identity exception |
| Error instantiating key class | Missing `public` no-arg constructor or inaccessible class | Add a public no-arg constructor and proper visibility |
| Cannot use key as Serializable | IdClass does not implement `Serializable` | Implement `Serializable` and define key values cleanly |
| `find` rejects key object | Passed entity object, a String, or only one component | Pass a proper IdClass instance containing all values |
| Two distinct keys compare equal | `equals` omits a component or inconsistent normalization | Compare all components with accurate semantics |
| `HashSet.contains` fails to find key | Mutated a key component after inserting into collection | Treat keys as immutable once created/added to collections |
| Persist fails due to null key | One or more `@Id` fields unassigned | Assign all key components before persist; check parent association if using derived identity |
| PRIMARY KEY violation on insert | Key pair already exists | Handle duplicates in business logic and let DB enforce uniqueness |
| Error updating entity key | Code attempts to mutate `@Id` on a managed entity | Keep identity stable; use another model if business codes must change |
| SQL foreign key error to composite-key table | Child table references only part of key or wrong column/order | Define `@JoinColumns` and FKs with all components |
| Wrong derived-identity key type | IdClass declares parent entity type instead of parent PK type | Declare the parent's ID type in IdClass |
| Arbitrary mixing of `@EmbeddedId` and `@IdClass` | Overlapping composite key models | Pick one consistent mapping model |
| JPQL path error `e.id.x` | `@IdClass` entity has no embeddable `id` field | Access `e.companyCode`, `e.employeeNumber` directly |

### 11.1. Specific Mistake: Using SQL Column Names in IdClass

Incorrect example:

```java
@Entity
@IdClass(EmployeeId.class)
class Employee {
    @Id
    @Column(name = "company_code")
    private String companyCode;
}

// Wrong if EmployeeId writes:
private String company_code;
```

JPA expects `EmployeeId.companyCode`, because mapping metadata is **property-based**. `company_code` belongs solely to the SQL schema world.

### 11.2. Specific Mistake: Annotating Only Part of the Key with `@Id`

```java
@IdClass(EmployeeId.class)
class Employee {
    @Id
    private String companyCode;

    private Long employeeNumber; // Missing @Id.
}
```

The entity model no longer declares all components corresponding to `EmployeeId`. The provider may report a metadata error or fail to recognize the key as intended. If the key spans both, **both attributes must carry `@Id`**.

### 11.3. Specific Mistake: Putting Volatile Business Fields in the Key Improperly

An employee may change their name, team, or job title. Putting `fullName` in the primary key turns every name change into an identity, foreign key, and cache update, creating unnecessary complexity. Choosing a composite key must be justified by **stable identity rules**, not because a few fields look "characteristic."

### 11.4. Specific Mistake: Assuming a Key Component Auto-Generates Portably

In some Hibernate versions, you may encounter examples generating one component of a composite ID using vendor extensions. However, not every JPA provider or dialect supports this. For code that must be portable across providers, **do not rely on `@GeneratedValue` on part of a composite key as a standard-guaranteed feature**; choose pre-assigned keys or a single surrogate key.

## 12. Practical Rules for Choosing Composite Keys in Design

There are two separate questions:

1. **Should the database use a composite primary key?**
2. **If a composite key exists, should JPA use `@IdClass` or `@EmbeddedId`?**

Several scenarios:

| Scenario | Starting Decision | Considerations |
|---|---|---|
| Employee unique within company, company code and employee number immutable | Composite PK `(company_code, employee_number)` with `@IdClass` | Access control, foreign keys, company-scoped queries |
| Order line unique by parent order + line number | `@IdClass` with derived identity or `@EmbeddedId` + `@MapsId` | Parent ID lifecycle, delete/cascade, line reordering |
| External code may change multiple times | Single surrogate ID + unique constraint on business code | Avoids cascading identity changes across tables |
| Pure join table holding only two foreign keys | Composite PK fits; if using an association entity with extra attributes, pick a consistent mapping | Direct access needs, cascades, extra metadata |
| Shared-schema multi-tenant table | PK or unique constraint including tenant when appropriate | Does not replace authorization checks |
| Very large transaction table with multi-string wide key | Consider surrogate ID and unique index on code tuple | Index size, JOINs, foreign key width |

Depending on the application, a composite key accurately expresses data rules and lets the database enforce uniqueness. However, it also makes every related foreign key, join, and index wider. **Do not create a composite key simply because data has two unique fields**: often an internal single key combined with a unique constraint on the business pair scales better.

## 13. Practice Exercises: Configuring and Observing `@IdClass`

### Exercise 1 — Declaring an Entity with Two Key Fields

Create the `employees` table from the SQL at the beginning, then write `EmployeeId` and `Employee` with:

- `@IdClass(EmployeeId.class)` on the entity.
- Two `@Id` annotations placed properly with matching types in the key class.
- Complete `equals`/`hashCode` in `EmployeeId`.
- A non-key `fullName` field.

Use `EntityManager.persist` to save `(HCM,1001)` and `(HN,1001)`. Explain why the two records do not collide despite sharing the same `employee_number`.

### Exercise 2 — Looking Up by Composite Key

Use:

```java
EmployeeId key = new EmployeeId("HCM", 1001L);
Employee result = em.find(Employee.class, key);
```

Then try changing `"HCM"` to `"HN"` and compare the retrieved employee. Write an equivalent JPQL query filtering on both fields and compare the results.

### Exercise 3 — Observing Mapping Errors

In a learning environment, try each change one by one:

1. Rename `EmployeeId.employeeNumber` to `number`.
2. Change its type from `Long` to `Integer`.
3. Remove one `@Id` on `Employee`.
4. Remove the public no-arg constructor from `EmployeeId`.

Observe when the provider throws errors—at persistence unit bootstrap or during key operations. Restore the valid configuration before trying the next change.

### Exercise 4 — Key Values and `HashSet`

```java
EmployeeId a = new EmployeeId("HCM", 1001L);
EmployeeId b = new EmployeeId("HCM", 1001L);
EmployeeId c = new EmployeeId("HN", 1001L);

Set<EmployeeId> keys = new HashSet<>();
keys.add(a);
keys.add(b);
keys.add(c);

System.out.println(keys.size()); // 2
```

Explain why `a` and `b` are treated as the same key while `c` is distinct. Demonstrate the bug that occurs if `equals` ignores `companyCode`.

### Exercise 5 — Key Depending on a Parent Entity

Create `PurchaseOrder`, `PurchaseOrderLine`, and `PurchaseOrderLineId` as in section 7. Save lines 1 and 2 for order 42, then look up line 2 via `new PurchaseOrderLineId(42L, 2)`. Verify the schema has a **two-column PRIMARY KEY** and a **FOREIGN KEY from `purchase_order_id` to the parent order**.

Explain why in the entity, `order` has type `PurchaseOrder`, whereas in `PurchaseOrderLineId`, `order` has type `Long`.

### Exercise 6 — Comparing with `@EmbeddedId`

Rewrite `Employee` using `@EmbeddedId`. Compare the Java structure and JPQL between:

```jpql
-- IdClass: key resides directly on the entity
select e from Employee e where e.companyCode = :code
```

and:

```jpql
-- EmbeddedId: key resides inside the id attribute
select e from Employee e where e.id.companyCode = :code
```

Determine which style makes business code easier to understand for your problem, rather than judging solely by annotation count.

## 14. Core Takeaways

**`@IdClass` maps a multi-component primary key where `@Id` attributes remain directly on the entity.** A separate key class holds matching components, implements `Serializable`, provides a `public` no-arg constructor, and defines `equals`/`hashCode` over all key values.

With `@IdClass`, remember three key relationships:

1. **Java property names must match between entity and IdClass**; SQL column names may differ via `@Column`.
2. **Data types must also match**; the key exception is derived identity, where the entity puts `@Id` on a parent association while the IdClass stores the parent entity's ID type.
3. **Key lifecycles must stay stable**: supply all components before persist, never mutate identity on a managed entity, and let the database enforce actual PRIMARY KEY/FOREIGN KEY constraints.

For lookups, construct **a complete IdClass object** and pass it to `EntityManager.find`. In JPQL, access key fields **directly on the entity**. Choose `@IdClass` over `@EmbeddedId` when that layout suits your domain and queries; both require consistent schema, identity, and transaction design.
