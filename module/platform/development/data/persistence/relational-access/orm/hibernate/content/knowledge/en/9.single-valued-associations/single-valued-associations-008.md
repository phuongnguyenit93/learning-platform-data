# Bidirectional relationship synchronization with business methods in Hibernate

In Hibernate, a **bidirectional association** lets you navigate from object A to object B and back from B to A. For instance, an employee can be assigned a parking spot, and the parking spot can tell which employee uses it:

```java
employee.getParkingSpot();
parkingSpot.getEmployee();
```

Both calls must describe **the same business relationship**. If the application updates only one side, the in-memory object graph can contradict itself:

```java
employee.setParkingSpot(spotA);

// Without updating the reverse side:
employee.getParkingSpot() == spotA; // true
spotA.getEmployee() == employee;     // may be false
```

Meanwhile, Hibernate must rely on the **owning side** to decide which foreign key value gets written to the database. Therefore, two tasks must be distinguished:

- **Synchronizing the object graph in Java:** updating both references/collections completely so running code sees a consistent relationship.
- **Synchronizing data in the database:** updating the owning side so Hibernate generates SQL to alter the foreign key or join table at flush.

A common pattern is writing **business methods** (*helper methods*) on the entity, such as `assignParkingSpot(...)`, `releaseParkingSpot()`, or `moveToDepartment(...)`. Such a method executes one complete business operation: checking preconditions, detaching the old link, establishing the new link, and updating both sides in a controlled flow.

This lesson focuses on **single-valued associations** `@OneToOne` and `@ManyToOne` in Hibernate/Jakarta Persistence. With a bidirectional `@ManyToOne`, the opposite end is typically an `@OneToMany` collection; synchronization principles remain similar, with collection handling added.

## 1. One relationship, two navigation directions, and one owning side

### 1.1. What is a single-valued association?

On the Java side, a single-valued association (*to-one association*) is a property referencing **one other entity**:

```java
@ManyToOne
private Department department;

@OneToOne
private ParkingSpot parkingSpot;
```

- `@ManyToOne`: multiple entities can reference the same target entity—for example, many employees belong to one department.
- `@OneToOne`: each entity attaches to at most one entity on the other side—for example, each employee is assigned at most one parking spot, and each parking spot is assigned to at most one employee.

Relationships can be **unidirectional** or **bidirectional**. When bidirectional, the target side has a property or collection to navigate back to the source side.

One-to-one model example:

```mermaid
classDiagram
    class Employee {
      -Long id
      -ParkingSpot parkingSpot
      +assignParkingSpot(ParkingSpot)
      +releaseParkingSpot()
    }
    class ParkingSpot {
      -Long id
      -Employee employee
      +getEmployee()
    }
    Employee "0..1" -- "0..1" ParkingSpot : assigned spot
```

Java navigation arrows can exist in both directions, while the relationship record in the database typically needs only a single foreign key.

### 1.2. The owning side determines the foreign key written

Suppose the database has these tables:

```sql
CREATE TABLE parking_spots (
    id BIGINT PRIMARY KEY,
    code VARCHAR(30) NOT NULL UNIQUE
);

CREATE TABLE employees (
    id BIGINT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    parking_spot_id BIGINT UNIQUE,
    CONSTRAINT fk_employee_parking_spot
        FOREIGN KEY (parking_spot_id) REFERENCES parking_spots(id)
);
```

The foreign key `employees.parking_spot_id` represents which spot an employee uses; the `UNIQUE` constraint ensures no two employees use the same spot in database records. The column can be `NULL` when an employee has no spot assigned. `UNIQUE` semantics with `NULL` depend on the DBMS; the example primarily emphasizes forbidding two **non-null** foreign keys from duplicating.

Typical mapping:

```java
// Employee: owning side
@OneToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "parking_spot_id", unique = true)
private ParkingSpot parkingSpot;

// ParkingSpot: inverse side
@OneToOne(mappedBy = "parkingSpot", fetch = FetchType.LAZY)
private Employee employee;
```

- `Employee.parkingSpot` is the **owning side** because it declares `@JoinColumn` and the foreign key column resides in `employees`.
- `ParkingSpot.employee` is the **inverse side**, indicating via `mappedBy = "parkingSpot"` that the relationship is managed by the `parkingSpot` property on the `Employee` entity.
- `mappedBy` takes the **Java property name on the opposite entity**, not a column or table name.
- Every bidirectional relationship has a clearly defined owning side; adding `@JoinColumn` to both sides of the same relationship usually creates an invalid mapping or two distinct relationships.

**Modifying only the inverse side is not enough to write the foreign key.** Yet modifying only the owning side does not automatically keep both Java references consistent. That is why business methods update **both**.

## 2. What happens if only one side is modified?

Suppose the initial state is:

```text
Employee E1 -> ParkingSpot S1
ParkingSpot S1 -> Employee E1
```

Now E1 moves from S1 to S2. If the code only does:

```java
employee.setParkingSpot(spot2);
```

then in memory the state can become:

```text
Employee E1 -> ParkingSpot S2   (changed)
ParkingSpot S1 -> Employee E1   (stale reference)
ParkingSpot S2 -> null          (not updated yet)
```

Common consequences:

1. **Business code reads inconsistent data.** One view inspecting `Employee` says E1 has S2, while a view reading from `ParkingSpot` says S1 still has E1.
2. **Validation breaks.** A check `spot.getEmployee() == null` can conclude S2 is free even though an employee has already been assigned on the owning side.
3. **Serialization/APIs become misleading.** Returning entities directly via JSON can expose two branches of the graph with conflicting values, alongside cycle risks when serializing bidirectional relationships.
4. **Cascade, orphan removal, and collection logic may rely on unsynchronized state.** Outcomes at flush time can be hard to predict from reading the code.
5. **Reloading in another persistence context gives a different result.** The database may have saved the right foreign key via the owning side, while the current inverse object still holds stale state until refreshed/reloaded.

Conversely, if you only modify:

```java
spot2.setEmployee(employee);
```

when `ParkingSpot.employee` is the inverse side, the application **must not expect** Hibernate to update `employees.parking_spot_id` merely from changing this side.

A very useful rule:

> **The owning side governs relationship SQL; business methods govern object graph consistency.**

## 3. What must a business method do?

A method like `assignParkingSpot(next)` should clearly handle four responsibilities.

### 3.1. Check whether the operation actually changes the relationship

If the entity already points to the target object, return early:

```java
if (this.parkingSpot == next) {
    return;
}
```

This avoids redundant two-sided updates. Using `==` works when code operates on consistent managed entities within **the same persistence context**, because Hibernate maintains identity for them. When mixing detached entities, proxies, and separate contexts, establish a clear policy for identity and loading canonical entities; do not casually replace `==` with ID comparisons when IDs may be `null`.

### 3.2. Enforce business invariants

For example: one spot must not be assigned to two employees. Before assigning, check whether `next` is free or already assigned to the current employee.

```java
if (next != null
        && next.getEmployee() != null
        && next.getEmployee() != this) {
    throw new IllegalStateException(
        "Parking spot is assigned to another employee");
}
```

This checks **the current object graph**, catching mistakes in Java code. However, it **does not replace** database unique constraints and concurrency strategies when two transactions assign spots simultaneously.

### 3.3. Break the old link on both sides

Before connecting S2, clear S1's reverse reference:

```java
ParkingSpot previous = this.parkingSpot;

if (previous != null) {
    previous.clearEmployeeReference();
}
```

In complete code, clear S1's reference only if it still points to the current entity. This avoids accidentally clearing a relationship that was updated elsewhere in the same object graph.

### 3.4. Establish the new link on both sides

```java
this.parkingSpot = next;

if (next != null) {
    next.setEmployeeReference(this);
}
```

The helper method on the inverse side **only updates the internal field**; it does not call back into `assignParkingSpot`, preventing infinite mutual recursion.

Operation sequence diagram:

```mermaid
sequenceDiagram
    participant App as Application service
    participant E as Employee E1
    participant Old as ParkingSpot S1
    participant New as ParkingSpot S2
    participant ORM as Hibernate
    participant DB as Database

    App->>E: assignParkingSpot(S2)
    E->>E: Check invariants
    E->>Old: clearEmployeeReference(E1)
    E->>E: parkingSpot = S2
    E->>New: setEmployeeReference(E1)
    Note over E,New: Both Java sides are consistent
    App->>ORM: flush/commit
    ORM->>DB: UPDATE employees SET parking_spot_id = S2
    Note over DB: FK and UNIQUE are verified
```

No separate SQL is needed to update `ParkingSpot.employee` because the inverse side does not own another foreign key.

## 4. Complete example: Employee and ParkingSpot (@OneToOne)

The following example focuses on the relationship using Jakarta Persistence/Hibernate 6+. Entities can add other attributes and rules depending on the application.

### 4.1. Employee is the owning side

```java
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.OneToOne;
import jakarta.persistence.Table;

@Entity
@Table(name = "employees")
public class Employee {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @OneToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "parking_spot_id", unique = true)
    private ParkingSpot parkingSpot;

    protected Employee() {
        // Constructor for JPA.
    }

    public Long getId() {
        return id;
    }

    public ParkingSpot getParkingSpot() {
        return parkingSpot;
    }

    public void assignParkingSpot(ParkingSpot next) {
        if (parkingSpot == next) {
            return;
        }

        // Business rule: do not take a spot already
        // assigned to another employee.
        if (next != null
                && next.getEmployee() != null
                && next.getEmployee() != this) {
            throw new IllegalStateException(
                "Parking spot is already assigned");
        }

        ParkingSpot previous = this.parkingSpot;

        // Break old reverse link first.
        if (previous != null
                && previous.getEmployee() == this) {
            previous.setEmployeeReference(null);
        }

        // Update owning side -> Hibernate writes the foreign key.
        this.parkingSpot = next;

        // Update inverse side so Java object graph stays consistent.
        if (next != null) {
            next.setEmployeeReference(this);
        }
    }

    public void releaseParkingSpot() {
        assignParkingSpot(null);
    }
}
```

`assignParkingSpot` is the central business entry point:

- Reassigning the same instance performs no redundant work.
- Prevents assigning one spot to a second person in current Java state.
- Detaches the old link so two spots do not appear to point to one employee.
- Updates `Employee.parkingSpot` as the owning side.
- Updates `ParkingSpot.employee` as the inverse side.
- Allows `null` to represent an employee without a spot, matching the nullable foreign key column in this example.

### 4.2. ParkingSpot is the inverse side

```java
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.OneToOne;
import jakarta.persistence.Table;

@Entity
@Table(name = "parking_spots")
public class ParkingSpot {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @OneToOne(mappedBy = "parkingSpot", fetch = FetchType.LAZY)
    private Employee employee;

    protected ParkingSpot() {
        // Constructor for JPA.
    }

    public Long getId() {
        return id;
    }

    public Employee getEmployee() {
        return employee;
    }

    // Internal helper: prevent external callers from changing
    // one side without updating the owning side.
    void setEmployeeReference(Employee employee) {
        this.employee = employee;
    }

    public void release() {
        if (employee != null) {
            employee.releaseParkingSpot();
        }
    }

    public void assignTo(Employee target) {
        target.assignParkingSpot(this);
    }
}
```

Both public methods `release()` and `assignTo(...)` **delegate to a single coordination point** on `Employee`. They do not modify the inverse field on their own. `setEmployeeReference(...)` is package-private so only internal relationship-management code uses it.

In a multi-package or multi-module project, package-private helpers can be replaced with an appropriate aggregate/service design. What matters is **not exposing two independent public setters that allow callers to create contradictory state**.

This example assumes a shared persistence context; the application service is responsible for loading proper managed entities. Real code may also need policies for detached/proxy entities, assignment permissions, and transfer history auditing.

### 4.3. Usage from an application service

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import java.util.NoSuchElementException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ParkingAssignmentService {
    @PersistenceContext
    private EntityManager entityManager;

    @Transactional
    public void assign(Long employeeId, Long spotId) {
        Employee employee =
            entityManager.find(Employee.class, employeeId);

        ParkingSpot spot =
            entityManager.find(ParkingSpot.class, spotId);

        if (employee == null || spot == null) {
            throw new NoSuchElementException(
                "Employee or parking spot not found");
        }

        // Add system-specific authorization checks here.
        employee.assignParkingSpot(spot);

        // No need to update both entities with two SQL statements.
        // Hibernate will synchronize the owning side on flush.
    }

    @Transactional
    public void release(Long employeeId) {
        Employee employee =
            entityManager.find(Employee.class, employeeId);

        if (employee == null) {
            throw new NoSuchElementException(
                "Employee not found");
        }

        employee.releaseParkingSpot();
    }
}
```

Inside the transaction, Hibernate tracks the managed `Employee`. When `parkingSpot` changes, it can generate SQL equivalent to:

```sql
UPDATE employees
SET parking_spot_id = ?
WHERE id = ?;
```

If `@Version`, dynamic updates, or other mappings are used, the actual SQL may include extra columns and predicates. **There is no second SQL statement just to save the inverse `ParkingSpot.employee` field.**

For one-to-one relationships, the inverse side may require a query to determine the linked object; setting `fetch = LAZY` does not guarantee Hibernate defers all queries across every mapping/version. Measure the actual SQL.

## 5. Progression through business states

Let us trace the same example through several scenarios.

### 5.1. Initial assignment

Initially:

```text
E1.parkingSpot = null
S1.employee    = null
```

After:

```java
e1.assignParkingSpot(s1);
```

State in Java:

```text
E1.parkingSpot = S1
S1.employee    = E1
```

The owning side can flush to the foreign key `employees.parking_spot_id = S1.id`.

### 5.2. Reassigning from S1 to S2

Initially:

```text
E1.parkingSpot = S1
S1.employee    = E1
S2.employee    = null
```

After `e1.assignParkingSpot(s2)`:

```text
E1.parkingSpot = S2
S1.employee    = null
S2.employee    = E1
```

Notice we must not connect S2 and forget to disconnect S1. A well-named business method ensures every caller follows the complete sequence.

### 5.3. Releasing a parking spot

```java
e1.releaseParkingSpot();
```

State:

```text
E1.parkingSpot = null
S2.employee    = null
```

Hibernate will need to update the FK to `NULL` when the managed entity flushes. This is valid only because `parking_spot_id` is nullable. If the schema declared `NOT NULL`, the release method would violate the constraint; domain and database must agree on the model.

### 5.4. Assigning a spot that belongs to someone else

Suppose S2 currently belongs to E2:

```text
E2.parkingSpot = S2
S2.employee    = E2
```

When `e1.assignParkingSpot(s2)` runs, the method rejects it. That is a **business decision**, not a fixed JPA requirement. Another domain might allow "transferring a spot" and would write an explicit method to unassign E2 before assigning E1.

Implicitly "taking over" an occupied spot should not happen inside a single-valued setter.

## 6. Why not write two mutually calling setters?

An error-prone design:

```java
// Illustrative WRONG code.
class Employee {
    void setParkingSpot(ParkingSpot spot) {
        this.parkingSpot = spot;
        spot.setEmployee(this);
    }
}

class ParkingSpot {
    void setEmployee(Employee employee) {
        this.employee = employee;
        employee.setParkingSpot(this);
    }
}
```

`setParkingSpot` calls `setEmployee`, which calls `setParkingSpot` back, causing infinite recursion or `StackOverflowError`. Even with loop guards on both methods, detaching old links and handling nulls are still easily missed.

A simpler pattern:

- **One coordinating public method**: `Employee.assignParkingSpot`.
- **Internal helper on the inverse side**: updates only the reference, never calling back into the public method.
- **Public entry point on the inverse side, if needed**: simply delegates to the coordinating method, e.g. `ParkingSpot.assignTo(employee)`.
- **Prevent callers from mutating references directly** from multiple places.

Business methods usually carry names expressing intent and invariants more clearly than `setX`: `assign`, `transfer`, `release`, `attach`, `detach`. That separates business behavior from raw field assignment.

## 7. When must both old and new sides be handled?

Many bugs arise not from setting the new link, but from **forgetting to clean up the old link**.

Suppose an employee already had spot S1 and moves to S2. Doing only:

```java
employee.parkingSpot = s2;
s2.employee = employee;
```

leaves S1 still pointing to E1. A complete algorithm requires:

1. Read the old link.
2. Validate that the new link is allowed.
3. Clear the reverse reference on the old object.
4. Assign the owning side to the new object.
5. Set the reverse reference on the new object.
6. Let Hibernate flush in an appropriate transaction.

For `null`, skip setting the new reverse reference. For reassigning the same object, skip all modifications to avoid redundant work.

### 7.1. Do not silently drop another employee's relationship

Code like:

```java
if (next.getEmployee() != null) {
    next.setEmployeeReference(null);
}
```

clears only the **inverse reference** on S2 without clearing the owning side of the Employee currently holding S2. Java state becomes inconsistent; the database still holds the old employee's FK and can throw a unique constraint error when assigning the new employee.

If business logic allows transferring a spot from E2 to E1, execute the full action through E2's owning side, for example:

```java
Employee previousOwner = next.getEmployee();

if (previousOwner != null && previousOwner != this) {
    previousOwner.releaseParkingSpot();
}

this.assignParkingSpot(next);
```

This is just an outline for a **transfer-allowed** policy. Under concurrency and a DB unique constraint, you must also address flush/lock ordering, permissions, and transfer auditing. Do not use this pattern if business rules forbid taking an already assigned spot.

## 8. Extension: @ManyToOne and @OneToMany also need bidirectional synchronization

A single-valued association even more common than `@OneToOne` is `@ManyToOne`. For example, each employee belongs to one department, while a department has many employees:

```mermaid
classDiagram
    class Department {
      -Long id
      -Set~Employee~ employees
    }
    class Employee {
      -Long id
      -Department department
      +moveToDepartment(Department)
    }
    Department "1" -- "0..*" Employee : employees belong to department
```

In the database, the foreign key resides in `employees.department_id`. Hence:

- `Employee.department` with `@ManyToOne` + `@JoinColumn` is the owning side.
- `Department.employees` with `@OneToMany(mappedBy = "department")` is the inverse side.
- Hibernate only knows to update the FK properly when `Employee.department` changes.
- The `Department.employees` collection still must be updated in Java to keep the graph consistent.

### 8.1. Department protects its collection

```java
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.OneToMany;
import java.util.Collections;
import java.util.HashSet;
import java.util.Set;

@Entity
public class Department {
    @Id
    @GeneratedValue
    private Long id;

    @OneToMany(mappedBy = "department")
    private Set<Employee> employees = new HashSet<>();

    protected Department() {}

    public Set<Employee> getEmployees() {
        return Collections.unmodifiableSet(employees);
    }

    // Used only by relationship-management helpers.
    void addEmployeeReference(Employee employee) {
        employees.add(employee);
    }

    void removeEmployeeReference(Employee employee) {
        employees.remove(employee);
    }
}
```

Returning an `unmodifiableSet` view prevents external callers from writing `department.getEmployees().add(employee)` and forgetting to update `employee.department`. Note that an unmodifiable view does not make child entities immutable; callers can still invoke valid APIs on the child objects themselves.

### 8.2. Employee coordinates department transfer

```java
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import java.util.Objects;

@Entity
public class Employee {
    @Id
    @GeneratedValue
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "department_id", nullable = false)
    private Department department;

    protected Employee() {}

    public Department getDepartment() {
        return department;
    }

    public void moveToDepartment(Department next) {
        Objects.requireNonNull(next, "department");

        if (department == next) {
            return;
        }

        Department previous = department;
        if (previous != null) {
            previous.removeEmployeeReference(this);
        }

        department = next;
        next.addEmployeeReference(this);
    }
}
```

The method above fits a model supporting hiring/transferring departments. Because the foreign key is declared `nullable = false`, the method disallows `null` as a target department. For new employees, the application calls `moveToDepartment` before persisting to ensure the required association is set.

From an application service:

```java
@Transactional
public void transfer(Long employeeId, Long departmentId) {
    Employee employee =
        entityManager.find(Employee.class, employeeId);
    Department target =
        entityManager.find(Department.class, departmentId);

    if (employee == null || target == null) {
        throw new NoSuchElementException(
            "Employee or department not found");
    }

    employee.moveToDepartment(target);
}
```

After the call, in Java:

```text
employee.getDepartment() == target                -> true
target.getEmployees().contains(employee)          -> true
oldDepartment.getEmployees().contains(employee)   -> false
```

Hibernate will update `employees.department_id` via `@ManyToOne` ownership. Adding/removing from the inverse `Set` only keeps the Java graph consistent; it does not emit two extra SQL statements to modify the foreign key.

### 8.3. Collection characteristics to watch out for

The example uses a simple `HashSet<Employee>` for illustration, yet JPA entities can be proxied, detached, lack generated IDs initially, or override `equals/hashCode`. If `hashCode` changes after an entity is added to a `HashSet`, `remove` can fail.

Therefore, design entity identity/equality carefully for the entity lifecycle. Do not use an unassigned ID in a time-varying `hashCode` without considering the consequences. For managed entities in one persistence context, reference identity often avoids certain pitfalls, though detached and managed instances from different contexts should not be mixed casually.

Reading `getEmployees()` on a lazy collection can cause Hibernate to load data; helpers calling `add/remove` can also trigger queries or record changes via Hibernate's collection wrappers depending on the mapping. For very large collections, do not assume "always keeping the inverse collection synchronized in Java" is free. When bidirectional collection management is unnecessary for the use case, consider unidirectional mappings or alternative query designs for large sets.

## 9. Bidirectional relationships and persistence context lifecycles

### 9.1. Both entities should be loaded and used in the right state

In the typical flow, the application service loads both Employee and ParkingSpot via the same `EntityManager` inside a transaction and then invokes the helper:

```java
Employee employee = entityManager.find(Employee.class, employeeId);
ParkingSpot spot = entityManager.find(ParkingSpot.class, spotId);

employee.assignParkingSpot(spot);
```

Both are **managed entities** in the same persistence context. That ensures references on both sides represent the same managed instances at that time.

If one side is a detached entity coming from a request, `==` comparisons may not align with the same database identity. Reload managed references by ID or use `getReference` where appropriate, check existence/permissions where needed, and then operate on the consistently managed model.

Never pass objects deserialized directly from JSON into relationships as if they were managed entities.

### 9.2. Calling a helper does not run SQL immediately

```java
employee.assignParkingSpot(spot);

// Java references update immediately in RAM.
// SQL UPDATE may appear only at flush/commit.
```

Hibernate dirty checking relies on managed entity state and syncs with the database at flush time. SQL may execute before commit depending on flush mode, queries, and transaction conditions. `flush` **is not commit**: a transaction can still roll back.

If code calls helpers on detached entities and never merges or reloads managed entities, you cannot expect Hibernate to persist the relationship.

### 9.3. Re-reading the same entity in a single persistence context

```java
Employee again = entityManager.find(
    Employee.class, employeeId);
```

Within the same persistence context, `find` usually returns the exact same managed entity instance already held, without necessarily reloading from the DB. Therefore, if the object graph was updated on only one side, calling `find` again is not a reliable fix.

Synchronizing both sides **at the moment the relationship changes** avoids needing later refreshes to resolve in-memory contradictions.

## 10. Cascade and orphanRemoval do not replace synchronization helpers

Two annotations are often confused with "Hibernate automatically fixes bidirectional relationships."

### 10.1. Cascade propagates lifecycle operations

Example:

```java
@OneToOne(mappedBy = "employee",
          cascade = CascadeType.PERSIST)
private EmployeeBadge badge;
```

`cascade = PERSIST` means that when persisting the parent entity, Hibernate can propagate persist to the related entity according to the mapping. It **does not** deduce that if `employee.badge = badge`, then `badge.employee` has already been set in Java.

**Cascade and bidirectional synchronization are two different mechanisms:**

- Cascade determines which entities receive propagated `persist`, `merge`, `remove`, `refresh`, or `detach` operations.
- Helpers determine how references/collections in the Java object graph are updated.
- The owning side determines where the DB link is written.

Avoid applying `CascadeType.ALL` out of habit, especially across entities with independent lifecycles like Employee and ParkingSpot. Deleting an employee **should not automatically delete a parking spot from the system** merely because it had been assigned to that person.

### 10.2. orphanRemoval expresses a child deletion policy

For example, `@OneToOne(orphanRemoval = true)` can fit a child entity with tightly coupled lifecycle ownership, such as a non-shared configuration record. When unlinked, Hibernate may schedule deleting the child entity rather than merely setting its foreign key to null.

Do not enable orphan removal for an independent `ParkingSpot` that can be reassigned to another employee. When moving or replacing a child entity within the same transaction under a unique FK, consider **SQL ordering**: inserts/updates might temporarily violate the unique constraint before the old row is deleted. Choose an appropriate replacement strategy, intentional intermediate flushes where necessary, or a different schema design.

**Correctly synchronizing the graph does not guarantee every SQL execution order is valid.** Transactions, cascade, orphan removal, and database constraints still require coordinated design.

## 11. Special notes on @OneToOne and UNIQUE foreign keys

One-to-one can be stored in multiple ways:

1. **Foreign key + unique constraint:** one table holds a foreign key to the other, like `employees.parking_spot_id`. The owning side is where `@JoinColumn` sits.
2. **Shared primary key with `@MapsId`:** the secondary entity shares the same identifier as the primary entity. Helpers and persist timing must honor this identity constraint.
3. **Join table:** the relationship is stored via a link table with appropriate unique constraints; the owning side follows the join table mapping.

Do not assume every `@OneToOne` uses the same layout. Still, the principle holds: **there is one owning side, one inverse side if bidirectional**, and a business method capable of updating the full Java graph.

### 11.1. UNIQUE constraints prevent invalid states under concurrent transactions

Suppose two concurrent requests arrive:

```text
T1: reads S1 as available
T2: reads S1 as available
T1: assigns E1 -> S1
T2: assigns E2 -> S1
```

Both helpers in separate persistence contexts can pass the Java check because neither sees the other's work yet. On commit, the `UNIQUE` constraint on `employees.parking_spot_id` lets the database reject having two employees point to S1.

The application must catch the constraint error appropriately to return "spot already assigned," or choose locking/transaction strategies under high concurrency. Depending on the case, you might use pessimistic locking on the `ParkingSpot` row when assigning, optimistic locking where suitable, and carefully designed retries. Adding `@Version` to one entity alone does not protect all cross-row invariants.

### 11.2. A single transaction may not run SQL in field-assignment order

Hibernate reorders SQL statements when flushing. If the application releases S1 on E1 and assigns S1 to E2 in the same transaction, SQL execution order decides whether an intermediate step hits the unique constraint.

Example:

```java
e1.releaseParkingSpot();
e2.assignParkingSpot(s1);
```

In the Java graph, the final state is consistent. Yet do not assume Hibernate will execute two UPDATEs in the exact order of those two calls. When order matters for constraints, design transactions explicitly, test against a real DB, and only use intermediate flushes when you understand the performance and consistency implications.

## 12. Which side should hold business methods?

There are three common choices:

| Organization style | Best suited when | Points to watch |
|---|---|---|
| Helper on the owning side, e.g. `Employee.assignParkingSpot` | The relationship has one primary subject driving behavior | Easy to remember to update FK and inverse side |
| Helper on the aggregate root | One root manages the lifecycle and invariants of related parts | Keep aggregate boundaries clear; avoid uncontrolled cross-aggregate calls |
| Domain/application service coordinating entities | Operation requires permissions, lookups, locks, or cross-entity rules | Service decides *when* to act; entity helpers remain useful for graph consistency |

There is no rule forcing helpers to live on the owning side. What matters is that **every path modifying the relationship passes through the same synchronization rules**, and at least one place takes responsibility for updating the owning side.

For instance, `ParkingSpot.assignTo(employee)` can be a convenient API as long as it delegates to `Employee.assignParkingSpot(this)`. Avoid having two parallel, diverging rule sets across the two entities.

### 12.1. Method names express behavior

Compare:

```java
employee.setParkingSpot(spot);
employee.assignParkingSpot(spot);
employee.releaseParkingSpot();
```

`setParkingSpot` sounds like raw field assignment, whereas `assignParkingSpot`/`releaseParkingSpot` conveys business behavior with invariant checks and cleanup of old links. When audits, permissions, and conflicts apply, business-oriented naming improves readability.

### 12.2. Do not put arbitrary database access inside entity helpers

An entity helper should generally operate on already supplied state, rather than looking up repositories or opening transactions itself. The application service is responsible for:

- Loading appropriate managed entities.
- Verifying caller authorization.
- Defining transaction boundaries and concurrency strategies.
- Invoking business methods.
- Emitting audits/events via reliable mechanisms when required.

That keeps relationship consistency logic inside the entity without coupling it to controllers, repositories, or the Spring container.

## 13. Consequences of lazy loading and accessing the reverse side

### 13.1. The inverse side of @OneToOne may incur loading cost

On `ParkingSpot`, `@OneToOne(mappedBy = "parkingSpot", fetch = LAZY)` may require a query to find out whether an Employee is linked, especially since the inverse side does not hold the FK directly. Hibernate may use bytecode enhancement or other mechanisms depending on version and mapping, so never assume every inverse one-to-one will always stay lazy as hoped.

Because `assignParkingSpot` checks `next.getEmployee()`, if the inverse side is unloaded, code may trigger a query. Measure this cost and either accept it or optimize for the use case.

### 13.2. Accessing outside the persistence context

```java
Employee employee = repository.findById(id).orElseThrow();

// After transaction/context closes:
employee.getParkingSpot().getCode();
```

If `parkingSpot` is an uninitialized proxy, accessing it can throw `LazyInitializationException`. That is a fetch-plan and lifecycle issue, separate from the helper having synchronized both sides in RAM.

Design DTOs/projections, join fetches, or entity graphs inside appropriate transactions instead of "fixing" it by switching every relationship to `EAGER`.

### 13.3. Do not serialize bidirectional graphs directly without intent

`Employee.parkingSpot` and `ParkingSpot.employee` form a cycle:

```text
Employee -> ParkingSpot -> Employee -> ...
```

A JSON serializer can enter infinite loops, produce oversized payloads, or trigger lazy loads. Design DTOs returning only the attributes needed by the API, such as `EmployeeDetails(id, parkingSpotCode)`. Configuring serializer annotations does not replace helpers that synchronize the graph.

## 14. Designing tests for helper behavior

A relationship business method should be verified across concrete scenarios. The following table captures expected states:

| Operation | Owning side after operation | Inverse side after operation | DB outcome at flush |
|---|---|---|---|
| Initial assign E1 → S1 | E1 points to S1 | S1 points to E1 | E1's FK points to S1 |
| Reassign E1 → S1 | Unchanged | Unchanged | No UPDATE needed solely for this call |
| Switch E1 from S1 to S2 | E1 points to S2 | S1 becomes null; S2 points to E1 | E1's FK points to S2 |
| Release E1 | E1 becomes null | Old spot becomes null | E1's FK becomes null |
| E1 assigns S2 owned by E2 | Unchanged; throws business error | Unchanged | No changes if transaction handles error properly |
| Transfer employee to another Department | `Employee.department` points to new dept | Removed from old collection; added to new | `department_id` FK changes |

Example testing the object graph in a transaction:

```java
Employee employee = entityManager.find(
        Employee.class, employeeId);
ParkingSpot s1 = entityManager.find(
        ParkingSpot.class, spot1Id);
ParkingSpot s2 = entityManager.find(
        ParkingSpot.class, spot2Id);

employee.assignParkingSpot(s1);
assertSame(s1, employee.getParkingSpot());
assertSame(employee, s1.getEmployee());

employee.assignParkingSpot(s2);
assertSame(s2, employee.getParkingSpot());
assertNull(s1.getEmployee());
assertSame(employee, s2.getEmployee());

employee.releaseParkingSpot();
assertNull(employee.getParkingSpot());
assertNull(s2.getEmployee());
```

To verify the database, flush, clear the persistence context, and reload in an integration transaction:

```java
employee.assignParkingSpot(s2);
entityManager.flush();
entityManager.clear();

Employee reloaded =
        entityManager.find(Employee.class, employeeId);
ParkingSpot reloadedSpot = reloaded.getParkingSpot();

assertNotNull(reloadedSpot);
assertEquals(spot2Id, reloadedSpot.getId());
```

The snippet illustrates assertions, assuming test fixtures prepared valid employee/spot rows, an active transaction, and JUnit/JPA imports. Do not treat a consistent pre-flush object graph as sole proof that the database saved properly. Verify constraints and real mappings against an integration database.

## 15. Common misconceptions

### "Hibernate has mappedBy, so it synchronizes both objects automatically"

`mappedBy` defines the inverse side of a relationship mapping; it **is not a promise** that Hibernate will invoke the reverse setter when Java code changes the owning-side field. The application must maintain the object graph via helpers or an explicit model mechanism.

### "Updating only the inverse side is enough because that side holds the collection"

With `@OneToMany(mappedBy = "department")`, adding to `department.getEmployees()` does not update `employee.department`. The owning side in the example is `Employee.department`. If the FK column does not change, the DB relationship does not change merely from editing the inverse collection.

### "To be safe, put @JoinColumn on both sides"

Two sides of a standard bidirectional relationship **do not each declare their own foreign key**. One side owns it, and the inverse side uses `mappedBy`. Declaring both sides as owners can make the ORM treat them as two separate relationships and generate unintended schema/SQL.

### "Just call setA then setB and you are done"

Changing a relationship from an old object to a new object also requires **detaching the old side**. Skipping this leaves dangling references in the graph. Business method names help enforce all steps for every caller.

### "Two setters calling each other will always stay synchronized"

Without proper guards and delegation, mutual calls trigger infinite recursion. One coordinating method plus internal field-setting helpers is far easier to reason about.

### "CascadeType.ALL fixes all relationship issues"

Cascade only propagates lifecycle operations per mapping. It does not replace updating both sides and can accidentally delete entities with independent lifecycles.

### "UNIQUE is unnecessary because the helper blocks occupied spots"

A helper inspects local state inside one transaction, while another transaction can concurrently assign the same spot. Database constraints remain the final safeguard for uniqueness; the application also needs conflict handling.

### "Calling find again fixes a stale graph"

Inside the same persistence context, `find` can return the same managed instance and thus will not reload an improperly modified inverse relationship. Synchronizing at the moment the link changes is much easier to control.

### "One-to-one is always lazy once fetch = LAZY is declared"

The inverse side may require extra queries depending on mapping and enhancement capabilities. Observe real SQL; graph synchronization and fetch optimization are separate concerns.

### "Detached objects from requests can be assigned directly like managed ones"

Detached and managed instances may represent the same row while being two distinct Java objects. Mixing them in helpers breaks equality checks, dirty checking, and lazy loading. Application services should obtain canonical managed instances from the persistence context before operating.

### "If the helper works correctly, the transaction will always succeed"

Unique/FK/not-null constraints, optimistic locking, transaction isolation, and SQL execution order can still fail flush/commit. Helpers keep the Java graph consistent with business rules at call time; the database determines constraints and final transaction outcome.

## 16. Applying this to a new relationship

When designing a bidirectional relationship, follow these steps:

1. **Identify business invariants:** how many objects can one object link to? Are null, owner changes, releasing, or deleting links permitted?
2. **Choose the database structure:** which table holds the FK, what `UNIQUE`/`NOT NULL`/`FOREIGN KEY` constraints exist, and is a shared primary key needed?
3. **Identify the owning side:** use `@JoinColumn` or the appropriate owning mapping; the inverse side uses `mappedBy` with the exact Java property name.
4. **Pick one coordination point:** write business-named helpers and route every attach/change/remove operation through them.
5. **Synchronize completely:** validate preconditions, break old links, update the owning side, update the inverse side, and handle null/reassignment cases.
6. **Restrict dangerous setters:** do not expose one-sided mutation paths that allow external callers to create inconsistent graphs.
7. **Run inside appropriate transactions:** application services load managed entities, check permissions, and coordinate concurrency.
8. **Verify schema and behavior:** Java object graph, FK after flush/reload, constraints under contention, and lazy-loading query counts.

A method like `assignParkingSpot` should have **one clear responsibility**: when it completes successfully, the relationship's Java references match the business state the application just decided. Hibernate then uses the owning side to execute SQL per mapping, while the database enforces actual constraints.

## 17. Conclusion

In a bidirectional Hibernate relationship, **the owning side decides how foreign keys are written**, while **the inverse side provides reverse navigation in the object graph**. Modifying only one side can leave Java objects contradicting each other even when SQL writes via the owning side, or leave the database completely unchanged if only the inverse side was modified.

Business methods like `assignParkingSpot`, `releaseParkingSpot`, and `moveToDepartment` package a relationship change into one explicit behavior: **validate invariants → break old link → set owning side → update inverse side**. Combined with transactions, constraints, and suitable concurrency strategies, the model becomes clearer and far less error-prone than arbitrary per-side setters.

### References

- [Hibernate ORM User Guide](https://docs.hibernate.org/orm/current/userguide/html_single/Hibernate_User_Guide.html) — associations, bidirectional `@OneToOne`, `@ManyToOne`/`@OneToMany`, owning side, and cascade sections.
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/) — `mappedBy` rules, relationship mappings, entity lifecycles, and transactions.
- [Hibernate ORM Javadocs](https://docs.hibernate.org/orm/current/javadocs/) — association APIs and version-specific mapping attributes.

When applying these patterns in a project, verify them against your exact Hibernate version and database, especially regarding lazy inverse one-to-one behavior, uniqueness, cascade/orphan removal, and SQL ordering on flush.
