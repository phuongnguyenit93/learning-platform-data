# Update and Delete Behavior: Restrict, Cascade, and Set NULL

An `orders` table stores `customer_id` pointing to the corresponding customer in a `customers` table. What happens if a customer is deleted? Should the database reject the operation, delete all related records as well, or keep the orders while removing the link to the customer? If a customer's identifier changes, should referencing records update accordingly?

These questions are addressed in part by **referential actions** of a foreign key (`FOREIGN KEY` — FK) constraint, primarily via two clauses: **`ON DELETE`** and **`ON UPDATE`**. Common options are **`RESTRICT`**, **`NO ACTION`**, **`CASCADE`**, **`SET NULL`**, and **`SET DEFAULT`**. They govern how the DBMS protects integrity when a **referenced row** is deleted or when a **target key value** is modified.

This lesson belongs to the **Integrity Constraints** chapter of the **DATABASE_FUNDAMENTALS** module. Beyond understanding keys and table structure, this topic connects directly to basic SQL, transactions, concurrent access, indexing, and managing data changes. Examples use **PostgreSQL**; when applying to another DBMS, check the syntax and semantics supported by that version.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain why deleting or updating a referenced row can violate **referential integrity**.
2. Accurately compare the effects of `RESTRICT`, `NO ACTION`, `CASCADE`, `SET NULL`, and `SET DEFAULT` on both event types.
3. Distinguish deleting a **parent row** from deleting a **child row**, and updating a **target key** from modifying ordinary attributes.
4. Declare and test `ON DELETE`/`ON UPDATE` constraints in PostgreSQL SQL.
5. Identify requirements around `NULL`/`NOT NULL`, default values, composite keys, transactions, and multi-level reference chains.
6. Select sensible policies based on business lifecycle, data retention, and operational cost.

## 2. Why Can Deleting or Updating a Key Break References?

Suppose a `departments` table has two departments, and an `employees` table stores the department ID each employee belongs to:

| departments.department_id (PK) | department_name |
|---:|---|
| 10 | Sales |
| 20 | Customer Care |

| employees.employee_id (PK) | full_name | department_id (FK) |
|---:|---|---:|
| 1 | Lan | 20 |
| 2 | Minh | 10 |

`employees.department_id` is a **foreign key** referencing `departments.department_id`. When the FK is enforced, non-`NULL` department values on employees must reference a real department.

If department `10` is deleted while employee Minh still holds `department_id = 10`, we get an **orphan reference**. If department ID `20 -> 21` is modified while employee Lan still holds `20`, the same issue occurs.

```mermaid
flowchart LR
    D["departments: id = 10"] -- "is referenced by" --> E["employees: department_id = 10"]
    D --> X{"Delete department 10?"}
    X --> R["RESTRICT / NO ACTION: reject if references remain"]
    X --> C["CASCADE: delete referencing employees"]
    X --> N["SET NULL: keep employees, clear department ID"]
```

In the diagram above, the three branches are **mutually exclusive configuration options**, not three actions occurring simultaneously. An FK can point to a PK or a suitable unique key per DBMS rules; the terms "parent table" and "child table" indicate **direction of reference**, and do not determine data ownership.

### 2.1. Distinguishing Where Events Originate

Suppose we have an FK:

```sql
FOREIGN KEY (department_id)
REFERENCES departments(department_id)
ON DELETE SET NULL
ON UPDATE CASCADE
```

This is a **declaration fragment inside CREATE TABLE/ALTER TABLE**, not a standalone SQL statement.

- `ON DELETE ...` applies when **a row in `departments` is DELETEd**.
- `ON UPDATE ...` applies when **the target key value `departments.department_id` is UPDATEd**.
- `UPDATE departments SET department_name = ...` does not change the referenced key, so it normally does not trigger FK update actions.
- `DELETE FROM employees ...` explicitly deletes a child row, and does not "reverse-delete" the parent department under that FK constraint.
- `UPDATE employees SET department_id = ...` directly changes the child row's FK value: the DBMS checks whether it points to a valid target key; **`ON UPDATE` does not mean auto-creating a missing parent row**.

This is an important distinction: referential actions describe how to handle **operations on the referenced side**, while the FK still validates values written directly by the application to the referencing side.

## 3. Comparison Table of Referential Actions

| Option | `ON DELETE`: Deleting Parent Row | `ON UPDATE`: Updating Parent Key | When to Consider |
|---|---|---|---|
| **`NO ACTION`** | Does not auto-modify child rows; rejects if violating references remain at check time | Similarly, does not auto-modify child FKs | Safe default when there is no reason to auto-alter related data |
| **`RESTRICT`** | Prevents deleting a referenced parent key | Prevents changing a referenced parent key | Need strict protection and require handling child rows explicitly first |
| **`CASCADE`** | Deletes corresponding child rows | Updates child FKs to the new key value | Child lifecycle depends on parent, or key codes must stay synchronized |
| **`SET NULL`** | Sets FK to `NULL` on child rows | Sets FK to `NULL` on referencing child rows | Relationship may become optional while keeping child rows |
| **`SET DEFAULT`** | Sets child FK to its column default | Sets child FK to its column default | A meaningful, valid business replacement default exists |

There is no single "best" option for every case. Decisions must reflect data lifecycle, relationship mandatory status, and historical retention policies. A schema can use **different actions for UPDATE and DELETE**; for example, `ON UPDATE CASCADE ON DELETE RESTRICT`.

### 3.1. How Similar Are `NO ACTION` and `RESTRICT`?

Under normal check timing, both **prevent a change that leaves invalid references**. Notable difference in **PostgreSQL**:

- `NO ACTION` is the **default** option when no action is specified. When an FK is declared `DEFERRABLE`, `NO ACTION` violation checks can be **deferred until transaction end**.
- `RESTRICT` does not allow deferring that restriction check. A change to a still-referenced parent row is blocked immediately per DBMS processing rules.

Therefore, do not say "`NO ACTION` does nothing and always allows deletion." It merely **performs no automatic child-row modification/deletion**; the DBMS still enforces the referential constraint.

### 3.2. `CASCADE` Does Not Mean "Update All Columns"

With `ON UPDATE CASCADE`, only **the relevant FK values** are updated to follow the referenced key. If a user edits the department name, the FK does not need updating. With `ON DELETE CASCADE`, **referencing rows** are deleted, not just the FK value.

If a child row is itself the parent of another FK, a delete operation can trigger a **multi-level cascade chain**, depending on remaining constraints. Evaluate the entire dependency chain before using `CASCADE`.

### 3.3. Does `SET NULL` Keep All Information?

`SET NULL` retains the **child row** while removing the link by setting the FK to `NULL`. Other columns on the child row remain intact, though some `INNER JOIN` queries will no longer return that row because it no longer matches a parent row.

If the child column is declared `NOT NULL`, a `SET NULL` policy cannot complete validly: the DBMS will reject it due to constraint conflict. To allow a relationship to become optional, design column nullability and `NULL` semantics accordingly.

### 3.4. `SET DEFAULT` Requires a Valid Target

If `ON DELETE SET DEFAULT` sets an employee's `department_id = 0`, the value `0` must also satisfy the FK, such as having a department with ID `0` representing "Unassigned". If no valid target row exists (and the value is not a permitted `NULL`), the operation is still rejected.

Do not invent a fake "Default" record if the business rejects it. If the true meaning is "no department", `NULL` and an appropriate handling policy may be clearer.

## 4. PostgreSQL Example: Three Policies in One System

Consider a system managing departments, employees, projects, and tasks. Each relationship has its own lifecycle:

| Relationship | Business Need | Illustrative Policy |
|---|---|---|
| Employee -> Department | Keep employees when a department is dissolved | `ON DELETE SET NULL` |
| Project -> Department | Do not dissolve a department that still has active projects | `ON DELETE RESTRICT` |
| Task -> Project | Illustrative tasks only exist within the scope of a project | `ON DELETE CASCADE` |
| Employee -> Department | If department ID changes, employee link updates to match | `ON UPDATE CASCADE` |

These choices are **illustrative only**; real projects may require keeping task records even after a project closes. In that case, `CASCADE` on tasks would be unsuitable.

### 4.1. Creating the Test Schema and Tables

Run in a PostgreSQL learning database where you have schema creation privileges. Examples use a dedicated `training_fk_actions` schema to avoid colliding with business tables. Do not run scripts on a production database.

```sql
CREATE SCHEMA training_fk_actions;

CREATE TABLE training_fk_actions.departments (
    department_id BIGINT PRIMARY KEY,
    department_name TEXT NOT NULL UNIQUE
);

CREATE TABLE training_fk_actions.employees (
    employee_id BIGINT PRIMARY KEY,
    full_name TEXT NOT NULL,
    department_id BIGINT NULL,
    CONSTRAINT fk_employee_department
        FOREIGN KEY (department_id)
        REFERENCES training_fk_actions.departments (department_id)
        ON DELETE SET NULL
        ON UPDATE CASCADE
);

CREATE TABLE training_fk_actions.projects (
    project_id BIGINT PRIMARY KEY,
    project_name TEXT NOT NULL,
    department_id BIGINT NOT NULL,
    CONSTRAINT fk_project_department
        FOREIGN KEY (department_id)
        REFERENCES training_fk_actions.departments (department_id)
        ON DELETE RESTRICT
        ON UPDATE RESTRICT
);

CREATE TABLE training_fk_actions.project_tasks (
    task_id BIGINT PRIMARY KEY,
    project_id BIGINT NOT NULL,
    task_title TEXT NOT NULL,
    CONSTRAINT fk_task_project
        FOREIGN KEY (project_id)
        REFERENCES training_fk_actions.projects (project_id)
        ON DELETE CASCADE
        ON UPDATE CASCADE
);
```

Relationship diagram:

```mermaid
erDiagram
    DEPARTMENTS o|--o{ EMPLOYEES : "SET NULL on delete"
    DEPARTMENTS ||--o{ PROJECTS : "RESTRICT on delete"
    PROJECTS ||--o{ PROJECT_TASKS : "CASCADE on delete"
    DEPARTMENTS {
        bigint department_id PK
        text department_name
    }
    EMPLOYEES {
        bigint employee_id PK
        bigint department_id FK
    }
    PROJECTS {
        bigint project_id PK
        bigint department_id FK
    }
    PROJECT_TASKS {
        bigint task_id PK
        bigint project_id FK
    }
```

Diagram notation shows keys and cardinality; **the DDL itself determines UPDATE/DELETE behavior**. Diagrams do not replace inspecting actual nullability or constraints in the DBMS.

### 4.2. Insert Test Data

```sql
INSERT INTO training_fk_actions.departments
    (department_id, department_name)
VALUES
    (10, 'Kinh doanh'),
    (20, 'Chăm sóc khách hàng');

INSERT INTO training_fk_actions.employees
    (employee_id, full_name, department_id)
VALUES
    (1, 'Lan', 20),
    (2, 'Minh', 10);

INSERT INTO training_fk_actions.projects
    (project_id, project_name, department_id)
VALUES (100, 'CRM nội bộ', 10);

INSERT INTO training_fk_actions.project_tasks
    (task_id, project_id, task_title)
VALUES
    (1001, 100, 'Khảo sát yêu cầu'),
    (1002, 100, 'Kiểm thử');
```

At this point, department `10` has one employee and one project; department `20` has one employee and **no projects**.

### 4.3. Test `RESTRICT`: Cannot Delete a Department That Still Has Projects

```sql
DELETE FROM training_fk_actions.departments
WHERE department_id = 10;
```

**Expected result: FK violation error.** Because project `100` still references department `10` via `fk_project_department ... ON DELETE RESTRICT`, the DBMS must block the delete. When the statement is rejected, **department `10` still exists, employee Minh still belongs to that department**, and no partial `SET NULL` side-effect was committed.

If running the failing statement **inside a PostgreSQL transaction**, the transaction enters an aborted state and requires `ROLLBACK` before executing further commands. To follow subsequent steps, run each test separately and handle errors appropriately in your SQL client.

### 4.4. Test `CASCADE`: Deleting a Project Deletes Related Tasks

```sql
DELETE FROM training_fk_actions.projects
WHERE project_id = 100;

SELECT task_id, project_id
FROM training_fk_actions.project_tasks
ORDER BY task_id;
```

Because of `fk_task_project ON DELETE CASCADE`, tasks `1001` and `1002` are deleted as well. The `project_tasks` table no longer has rows linked to project `100`. Deleting the project **does not delete department `10`**, because `fk_project_department` points in the opposite direction: the project is a child row of the department.

If task history must be kept for auditing or analytics, do not mechanically copy this example's `CASCADE` policy into a real production system.

### 4.5. Test `SET NULL`: Keep Employee When Deleting Department

After deleting project `100`, department `10` has no referencing project rows left. Now:

```sql
DELETE FROM training_fk_actions.departments
WHERE department_id = 10;

SELECT employee_id, full_name, department_id
FROM training_fk_actions.employees
ORDER BY employee_id;
```

**Expected result:** employee Minh (`employee_id = 2`) remains, with `department_id = NULL`. This is possible because `employees.department_id` allows `NULL`. Employee Lan still references department `20`.

Query to find unassigned employees:

```sql
SELECT employee_id, full_name
FROM training_fk_actions.employees
WHERE department_id IS NULL;
```

Do not use `WHERE department_id = NULL`, because equality comparison with `NULL` does not return `TRUE` in SQL; use `IS NULL`.

### 4.6. Test `ON UPDATE CASCADE`: Changing a Department Key

Department `20` has no projects (avoiding `ON UPDATE RESTRICT`), so its ID can be updated:

```sql
UPDATE training_fk_actions.departments
SET department_id = 21
WHERE department_id = 20;

SELECT employee_id, full_name, department_id
FROM training_fk_actions.employees
ORDER BY employee_id;
```

**Expected result:** Lan's `employees.department_id` automatically changes from `20` to `21`, because `fk_employee_department` is configured with `ON UPDATE CASCADE`. Minh still has `department_id = NULL`.

This behavior only triggers when **the referenced key changes**. In most applications, surrogate identifiers stay immutable; editing a department's name does not require changing `department_id`.

### 4.7. Inspecting Constraints to Verify Configuration

```sql
SELECT
    con.conname AS constraint_name,
    con.conrelid::regclass AS referencing_table,
    con.confrelid::regclass AS referenced_table,
    pg_get_constraintdef(con.oid) AS constraint_definition
FROM pg_catalog.pg_constraint AS con
WHERE con.contype = 'f'
  AND con.connamespace = 'training_fk_actions'::regnamespace
ORDER BY con.conrelid::regclass::text, con.conname;
```

This query uses **PostgreSQL catalog** tables. It verifies the declared FK actions; other DBMSs expose metadata through `information_schema` or system-specific tables/views.

## 5. The `NO ACTION` Case: Checks Can Be Deferred in a Transaction

Consider an FK declared as follows:

```sql
CREATE TABLE training_fk_actions.parent_demo (
    id BIGINT PRIMARY KEY
);

CREATE TABLE training_fk_actions.child_demo (
    id BIGINT PRIMARY KEY,
    parent_id BIGINT NOT NULL,
    CONSTRAINT fk_child_parent_demo
        FOREIGN KEY (parent_id)
        REFERENCES training_fk_actions.parent_demo (id)
        ON DELETE NO ACTION
        DEFERRABLE INITIALLY IMMEDIATE
);

INSERT INTO training_fk_actions.parent_demo (id) VALUES (100);
INSERT INTO training_fk_actions.child_demo (id, parent_id)
VALUES (1, 100);
```

If `DELETE FROM ...parent_demo WHERE id = 100` runs normally while a referencing child row exists, the statement fails. However, when the FK **is declared `DEFERRABLE`**, a transaction can postpone `NO ACTION` violation checks until commit:

```sql
BEGIN;

SET CONSTRAINTS training_fk_actions.fk_child_parent_demo DEFERRED;

DELETE FROM training_fk_actions.parent_demo
WHERE id = 100;

-- Restore reference validity before COMMIT:
INSERT INTO training_fk_actions.parent_demo (id) VALUES (100);

COMMIT;
```

Between the two operations, the child row temporarily lacks a target inside the transaction state, yet at the final check point `parent_demo.id = 100` exists again. Therefore, the transaction can commit successfully.

**Remember:** `DEFERRABLE` does not allow committing final data that violates the FK. If the target is not restored or child references are not deleted/updated, `COMMIT` fails. With `ON DELETE RESTRICT`, PostgreSQL does not allow deferring the restriction check in the same way.

Do not use "delete and re-insert the same key" as a default business workflow: this is strictly an example illustrating **check timing**. In multi-user databases, modifying keys and relationships can cause lock waits, transaction conflicts, and side effects on other triggers.

## 6. `SET NULL`, `NOT NULL`, and Composite Foreign Keys

### 6.1. Condition for `SET NULL` to Be Valid

These two settings are incompatible on deletion when child rows remain:

```sql
-- Shown only to illustrate a design conflict:
department_id BIGINT NOT NULL
    REFERENCES departments(department_id)
    ON DELETE SET NULL
```

If a department with employees is deleted, the DBMS attempts to set `department_id = NULL` per the FK and immediately hits `NOT NULL`, forcing the operation to fail. The business decision is one of two options:

- If employees **must** have a department: keep `NOT NULL` and typically use `RESTRICT`/`NO ACTION`, or explicitly reassign employees to a valid department before deleting.
- If employees **are allowed** to await assignment: allow `NULL` on the column and use `SET NULL` when you want to retain employee rows.

### 6.2. Composite Keys in Multi-Tenant Systems

Suppose an owner's key is `(tenant_id, user_id)`, and documents must preserve `tenant_id` even if the owner user is deleted. PostgreSQL supports specifying **a subset of columns to set to NULL** in `ON DELETE SET NULL`:

```sql
CREATE TABLE training_fk_actions.tenant_users (
    tenant_id BIGINT NOT NULL,
    user_id BIGINT NOT NULL,
    full_name TEXT NOT NULL,
    PRIMARY KEY (tenant_id, user_id)
);

CREATE TABLE training_fk_actions.documents (
    document_id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    owner_user_id BIGINT NULL,
    title TEXT NOT NULL,
    CONSTRAINT fk_document_owner
        FOREIGN KEY (tenant_id, owner_user_id)
        REFERENCES training_fk_actions.tenant_users (tenant_id, user_id)
        ON DELETE SET NULL (owner_user_id)
);
```

In this example, when deleting an owner, only `owner_user_id` is set to `NULL`; `tenant_id` is preserved. This design relies on default **`MATCH SIMPLE` behavior**: if one component of a composite FK is `NULL`, the composite FK does not require a full target row match. It also **does not guarantee the document always has a valid tenant** without a separate FK from `documents.tenant_id` to a tenants table.

Note the specificity: the column-list syntax after `ON DELETE SET NULL`/`SET DEFAULT` is a PostgreSQL feature, and **does not apply to `ON UPDATE`**. Do not assume all DBMSs support partial-column setting like this.

If `MATCH FULL` is used on the composite FK, having one `NULL` component and one non-`NULL` component is rejected; you must rethink the design instead of copying the pattern above verbatim.

## 7. Cascading Actions and Transactions

A cascading delete operation can touch many tables:

```mermaid
flowchart TD
    P["Delete project"] --> A["Delete project_tasks (CASCADE)"]
    A --> B["Delete other child records if downstream FKs also CASCADE"]
    P --> C["Another relationship may RESTRICT"]
    C --> D{"Are all constraints valid?"}
    D -- "Yes" --> E["Complete operation inside transaction"]
    D -- "No" --> F["Statement fails; no partial delete kept"]
```

### 7.1. `CASCADE` Does Not Bypass Other Constraints

Suppose a task also has child records protected by `ON DELETE RESTRICT`. When deleting a project, the DBMS may initiate cascading deletes, yet if deleting a task violates another constraint, **the entire delete statement fails**. There is no valid partial outcome such as "deleted the project but left orphaned tasks".

In relational DBMSs like PostgreSQL, these actions participate in transaction semantics. When an operation fails, handle rollback per transaction state; when commit succeeds, active constraints must be satisfied.

### 7.2. Concurrent Transactions Still Require Control

If one transaction inserts a child row referencing department `10` while another transaction deletes that department, the DBMS must coordinate locks/constraint checks to prevent committed states violating integrity. Applications can still encounter **lock waits, conflict errors, or deadlocks**, and require an appropriate retry strategy for retryable errors.

Do not implement "`SELECT` to see if child rows exist, then `DELETE` parent row" as a replacement for an FK: between the check and delete steps, another transaction can insert a reference. DBMS-enforced constraints preserve invariants in concurrent environments.

### 7.3. Triggers and Side Effects

Child-row modifications caused by `CASCADE` or `SET NULL` can interact with triggers, other constraints, and auditing/CDC mechanisms supported by the DBMS. Therefore, before executing an operation that can affect many rows, inspect the dependency graph, triggers, retention rules, and estimated affected record counts.

## 8. Performance, Indexing, and Migration Planning

Referential actions are primarily **data correctness rules**, yet checking or modifying child rows can consume resources:

- When deleting or updating a parent key, the DBMS needs to find **referencing child rows** to decide whether to reject or execute the action.
- `ON DELETE CASCADE` can delete far more child rows than the parent rows targeted by the `DELETE` statement.
- `ON UPDATE CASCADE` can rewrite FK values across many rows and cause additional WAL/log writes, index updates, lock contention, or latency spikes.
- `SET NULL` can alter data used by applications in `JOIN`s and reports, even though child rows remain.

In PostgreSQL, creating a foreign key **does not automatically create an index on the child table's FK column**. On large tables, evaluate adding appropriate indexes on referencing columns to support lookups and FK checks:

```sql
CREATE INDEX idx_projects_department
ON training_fk_actions.projects (department_id);

CREATE INDEX idx_employees_department
ON training_fk_actions.employees (department_id);

CREATE INDEX idx_project_tasks_project
ON training_fk_actions.project_tasks (project_id);
```

Indexes consume storage and add write maintenance overhead. Do not create indexes blindly without considering table size, query patterns, and execution plans. On small tables, sequential scans may be more efficient.

### 8.1. Changing an Active FK Policy

Changing from `RESTRICT` to `CASCADE` or `SET NULL` is a **data behavior change** and must be treated as part of a migration. A design-safe workflow typically includes:

1. Identify child tables, affected row counts, and FKs that could form multi-level action chains.
2. Confirm business rules: is bulk history deletion, unlinking, or key rewriting permitted?
3. Check `NOT NULL`, defaults, `UNIQUE`, other FKs, triggers, and permissions.
4. Assess impacts on queries, APIs, reports, and compliance/retention requirements.
5. Plan a DBMS-appropriate migration and test on representative data before deployment; define rollback and monitoring steps.

Do not merely edit a SQL snippet and assume existing tables automatically switch to the new policy. How existing constraints are changed depends on the DBMS; in PostgreSQL, changing FK actions usually involves replacing the constraint using appropriate `ALTER TABLE` statements.

## 9. Hard Delete, Soft Delete, and History Management

**Hard delete** is a `DELETE` removing a row from the table, where `ON DELETE` applies. **Soft delete** is typically an `UPDATE deleted_at = ...` or changing a `status` column to mark inactivity while the row remains.

| Scenario | Impact on Standard FK | Additional Work Needed |
|---|---|---|
| Hard delete a customer | Triggers `ON DELETE` per related FKs | Consider retention of orders, vouchers, and personal data |
| Mark a customer inactive | Parent row still exists, so FK remains valid | Business/application rules to prevent creating orders for inactive customers, if needed |
| Rename a customer | PK unchanged, does not trigger FK `ON UPDATE` | Check display, caches, or replicated data |
| Change customer PK | Triggers `ON UPDATE` on referencing FKs | Evaluate identifier stability, conflicts, and broad impact |

Soft delete **does not automatically invalidate references**. If business rules state "orders can only be created for active customers", a plain FK only checks customer existence, not this status condition. Business logic, transactions, or additional constraint designs may be required.

For invoices, payments, enrollments, and records with retention mandates, many systems choose to **block deletion** or perform **controlled archiving/anonymization** instead of cascading deletes. Suitability depends on the organization's actual policies and obligations.

## 10. Rules for Choosing Business-Aligned Policies

Ask about the **child row's right to exist independently**, not just relationship cardinality:

| Business Question | Action Worth Considering | Illustrative Example |
|---|---|---|
| May the child row exist when the parent row is deleted? | If not: `CASCADE` or `RESTRICT` depending on deletion ownership | Line links that lose meaning once the linked entity disappears |
| Must child rows be kept for history, audit, or analytics? | Usually `RESTRICT`/`NO ACTION`; or separate archive design | Orders and financial vouchers |
| Does the child row remain meaningful with an empty link? | `SET NULL` with a nullable column | Employee without an assigned department |
| Is there a business-valid "default" entity? | Can consider `SET DEFAULT` | Item categorized under an "Unassigned" group, with a valid group row |
| Must a parent identifier occasionally change while preserving links? | `ON UPDATE CASCADE` if costs and impact are controlled | Renaming identifiers within a governed scope |
| Automatic child-row modification unacceptable? | `RESTRICT`/`NO ACTION` and handle explicitly in application | Reference keys requiring formal approval |

Do not use `CASCADE` simply because it reduces SQL statements. It encodes a **data lifecycle decision**, and a single mistake can affect multiple tables in one operation.

## 11. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "`NO ACTION` means the DBMS checks nothing." | The DBMS still checks the FK; it errors if final data violates it. |
| "`RESTRICT` and `NO ACTION` are always completely identical." | In PostgreSQL, `NO ACTION` can be deferred if the constraint is `DEFERRABLE`; `RESTRICT` has no equivalent deferral behavior. |
| "`ON DELETE CASCADE` only clears the FK column." | It **deletes the corresponding child rows**; `SET NULL` is the action that sets the FK value to `NULL`. |
| "`ON UPDATE CASCADE` runs when any parent column is edited." | It only triggers when **the referenced key value changes**. |
| "Declaring `SET NULL` makes the DBMS auto-drop `NOT NULL`." | The `NOT NULL` constraint remains enforced; the delete operation will fail. |
| "`SET DEFAULT` is guaranteed to succeed." | The default value must also satisfy relevant constraints, including the FK. |
| "`CASCADE` requires no inspection of downstream tables." | FK chains, triggers, and other constraints can cause large blast radius or cause the operation to be rejected. |
| "Having an FK means an optimal index already exists on the child row." | In PostgreSQL, an FK does not auto-create a child-side index; evaluate separately. |
| "Soft delete triggers `ON DELETE`." | Soft delete is usually an `UPDATE` on a status column, not a row `DELETE`. |

## 12. Practice Exercise

**Scenario:** A learning platform has these data structures:

- `courses(course_id PK, title)`: list of courses;
- `enrollments(enrollment_id PK, course_id FK NOT NULL, student_id, enrolled_at)`: student enrollment history;
- `course_drafts(draft_id PK, course_id FK)`: drafts attached to a course;
- `course_reviews(review_id PK, course_id FK NULL, review_text)`: reviews that may be retained per business policy even if the course is removed.

Operations team requirements: do not allow deleting a course while enrollment history remains; deleting a course deletes its drafts; keep reviews while unlinking them if the course is deleted.

**Tasks:**

1. Choose appropriate `ON DELETE` actions for the three FKs above and explain.
2. For `course_reviews.course_id` using `ON DELETE SET NULL`, explain what happens if this column is `NOT NULL`.
3. If `course_id` in `courses` changes, weigh `ON UPDATE CASCADE` vs. `RESTRICT` based on identifier properties.
4. Suppose a course has both enrollments and drafts. Could a `DELETE` course statement "delete the drafts and then error on enrollments", leaving a partially deleted state?
5. Write a query to find reviews no longer linked to a course and explain why an `INNER JOIN` with `courses` will not display them.

<details>
<summary>Reference Hints</summary>

1. `enrollments.course_id -> courses.course_id`: use `RESTRICT` (or `NO ACTION` with appropriate check timing) to protect enrollment history. `course_drafts.course_id`: `ON DELETE CASCADE` if drafts need not exist independently. `course_reviews.course_id`: `ON DELETE SET NULL` if reviews are allowed to exist unattached to a course.
2. The DBMS must reject the delete operation when unable to assign `NULL` due to `NOT NULL`. Redesign or handle relationships first; do not expect the FK to override constraints.
3. If course IDs rarely change, restrict edits with `RESTRICT`; if real ID changes are needed while preserving links, `ON UPDATE CASCADE` is an option, though impact and concurrency must be verified. Better still, keep identifiers immutable if the model allows.
4. No. In PostgreSQL, statement failure due to one blocking FK does not leave partially committed cascading deletes. Downstream deletes take effect only if the statement/transaction succeeds.
5. Example:

```sql
SELECT review_id, review_text
FROM course_reviews
WHERE course_id IS NULL;
```

    `INNER JOIN` requires matching rows on both sides of the join condition; `NULL` does not match `course_id`, so unlinked reviews are excluded from this join output.

</details>

## 13. Summary

- `ON DELETE` decides what happens to **child rows** when a parent row is deleted; `ON UPDATE` decides how references are handled when the **target key** is updated.
- `RESTRICT` and `NO ACTION` protect references by blocking invalid states; in PostgreSQL, `NO ACTION` can be deferred on `DEFERRABLE` FKs.
- `CASCADE` deletes or updates child rows following operations on the parent row; effects can propagate across multiple relationship levels.
- `SET NULL` retains child rows and clears the link, succeeding only when column constraints permit; `SET DEFAULT` requires a valid replacement value.
- FKs operate alongside transactions, locking, indexes, and other constraints. Choosing an action must be grounded in data lifecycle, independent existence rights, business history, and operational requirements.

Understanding update and delete behaviors helps learners design tables with referential integrity, avoid unintended data loss, and build safer SQL/migration workflows as data and applications evolve.
