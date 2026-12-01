# Configuring Referential Rules on Update or Delete

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, we manage schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and integration with Spring Boot or CI/CD. This lesson in the **Constraints and Indexes** chapter focuses on a critical **foreign key (FK)** design decision: when a referenced record is **deleted** or a referenced key is **updated**, how should the database handle related records?

These rules are declared through **ON DELETE** and **ON UPDATE** on the foreign key constraint. Liquibase lets us version-control them in changesets so environments consistently apply an explicit, auditable design. The objective of this lesson is to choose the right referential action, declare it in Liquibase, evaluate data impact, verify against a real database, and build a safe rollback plan.

## 1. What Relationship Does a Foreign Key Protect?

Suppose a sales system has two tables:

- **customer**: customers, with primary key **id**.
- **purchase_order**: orders, with **customer_id** pointing to **customer.id**.

The relationship can be visualized as:

~~~text
customer (parent table / referenced table)
+--------+----------------+
| id PK  | name           |
+--------+----------------+
     ^
     | purchase_order.customer_id -> customer.id
     |
purchase_order (child table / referencing table)
+--------+-----------------+-------------+
| id PK  | customer_id FK  | total       |
+--------+-----------------+-------------+
~~~

The foreign key ensures that a non-NULL **purchase_order.customer_id** value must reference a valid customer. If `customer_id` is allowed to be NULL, an order record can exist without being linked to a customer under standard nullable rules.

When creating a foreign key, we must define two directions of impact:

1. **ON DELETE**: what happens to orders when a **customer** is deleted?
2. **ON UPDATE**: what happens to orders if the referenced key value **customer.id** is changed?

Crucially: **ON UPDATE is not a rule triggered when updating any column in the parent table**. Modifying **customer.name** without changing the referenced key does not trigger the foreign key's ON UPDATE action. Likewise, deleting or modifying a **child** record does not cause the database to automatically delete the **parent** record under this relationship's ON DELETE rule.

In practice, primary keys are usually immutable. Therefore, the ON DELETE choice typically impacts business behavior more, whereas ON UPDATE matters when natural keys or mutable identifiers can change.

## 2. Five Common Referential Actions

When designing a foreign key, common options are **NO ACTION**, **RESTRICT**, **CASCADE**, **SET NULL**, and **SET DEFAULT**. Detailed support depends on the DBMS. Examples throughout use PostgreSQL, where both ON DELETE and ON UPDATE support these options.

| Action | When Deleting a Parent Row | When Changing a Parent Key Value | Notable Conditions/Risks |
|---|---|---|---|
| **NO ACTION** | Disallows leaving invalid references; checks constraint at the configured enforcement time | Same when the parent key changes | May differ from RESTRICT when the constraint is allowed to defer checking |
| **RESTRICT** | Rejects deletion while referencing child records exist | Rejects key change while references exist | Usually suited for data requiring mandatory link preservation |
| **CASCADE** | Automatically deletes related child records | Automatically updates the FK value in child records to the new key | Can affect large numbers of records and propagate across multiple levels |
| **SET NULL** | Sets the child's FK to NULL | Sets the child's FK to NULL | FK column must accept NULL, and business rules must permit unlinking |
| **SET DEFAULT** | Sets the child's FK to its default value | Sets the child's FK to its default value | Default must satisfy the FK constraint or be a valid NULL; support varies by DBMS |

**NO ACTION does not mean the database "does nothing and skips checking."** The database still enforces referential integrity. In PostgreSQL, a **NO ACTION** constraint can be declared **DEFERRABLE**, allowing the check to be deferred until the end of the transaction when configured and requested by the transaction. **RESTRICT** cannot defer its referential check in that same manner. For immediate constraints, the two options typically behave identically.

Do not assume every DBMS supports all five options for both ON DELETE and ON UPDATE. For example, MySQL/InnoDB does not support **SET DEFAULT** as a usable foreign key action; Oracle has differences and lacks PostgreSQL-equivalent ON UPDATE syntax for all actions; SQL Server uses its own set of options and **RESTRICT** is not an action keyword as in PostgreSQL. Always check the exact dialect/version of your target database.

## 3. Choosing ON DELETE Based on Data Lifecycle

### RESTRICT or NO ACTION: Keep Parent Records While Dependencies Exist

If every order must remain tied to a valid customer for auditing, deleting a customer who still has orders should be rejected. You can use:

~~~sql
FOREIGN KEY (customer_id)
REFERENCES customer(id)
ON DELETE RESTRICT
~~~

When the application attempts to delete a customer with orders, the database returns a foreign key violation error. The application must instead transition the customer to a deactivated status, anonymize personal information through an appropriate workflow, or handle dependent data before physical deletion.

This is typically the safe default for transactional data with historical value. It also forces business workflows to account for relationships rather than letting a `DELETE` accidentally wipe multiple tables.

### CASCADE: Delete Owned Objects Sharing the Same Lifecycle

For example, **purchase_order** has a **purchase_order_item** table where each line item only makes sense while the order exists. You can choose **ON DELETE CASCADE** from `order_item` to `purchase_order`:

~~~sql
FOREIGN KEY (order_id)
REFERENCES purchase_order(id)
ON DELETE CASCADE
~~~

Deleting a `purchase_order` causes the database to delete dependent `order_item` rows. However, do not deduce that deleting a customer will also delete orders if the foreign key from `purchase_order` to `customer` uses `RESTRICT`. Each relationship has an independent rule.

`CASCADE` is reasonable when child records truly belong to the parent record's ownership and lifecycle. For critical data, inspect multi-level cascading chains, trigger interactions, locking overhead, and transaction duration. A single parent `DELETE` can affect hundreds of thousands of child rows.

### SET NULL: Sever the Link When the Relationship Is Optional

A **support_ticket** record may link to an assigned employee **assignee_id**. When the employee account is deleted, the ticket must still be retained for reassignment. Option:

~~~sql
FOREIGN KEY (assignee_id)
REFERENCES employee(id)
ON DELETE SET NULL
~~~

A mandatory prerequisite is that **support_ticket.assignee_id** must be nullable, and the application must handle unassigned tickets. If the column is declared `NOT NULL`, `SET NULL` will conflict at execution time; merely declaring the FK action does not make the column nullable.

In some DBMSs, you can specify a subset of columns to apply `SET NULL` to in a multi-column constraint. Do not assume that additional syntax is identically supported by Liquibase and every DBMS.

### SET DEFAULT: Redirect References to a Fallback Object

`SET DEFAULT` can be used when you want child records to fall back to a designated value, such as setting **assignee_id** to a system account. However, a non-NULL default must still point to an existing parent record; otherwise, the constraint check will still fail.

You must control the lifecycle of the fallback record and clearly document its business meaning. Never use a dummy ID just to bypass referential integrity errors.

## 4. Choosing ON UPDATE When the Referenced Key Changes

If the **department** table has a natural key **code**, such as **SALES**, and the **employee** table stores **department_code**, changing **SALES** to **COMMERCIAL** can use:

- **ON UPDATE CASCADE:** automatically updates `employee.department_code` accordingly, preserving the link.
- **ON UPDATE RESTRICT/NO ACTION:** rejects changing the code while referencing employees exist, forcing the application to run a migration workflow.
- **ON UPDATE SET NULL:** clears the employee's department link, appropriate only when the relationship is optional.
- **ON UPDATE SET DEFAULT:** moves employees to a valid default department code if the database supports it.

Many systems use immutable primary keys like `BIGINT` or `UUID` and keep business codes in separate mutable columns. In that case, changing a business code does not touch the primary key, so `ON UPDATE` on an FK pointing to `ID` is rarely triggered.

**ON UPDATE CASCADE is not an automatic substitute for all kinds of identifier migrations.** If the new code collides with a unique constraint, data becomes invalid, or the column has complex triggers, the update can still fail. Test on sufficiently representative real data.

## 5. Declaring Foreign Keys with Liquibase

Liquibase supports the **addForeignKeyConstraint** change type. Below is a YAML changeset suitable for a changelog, assuming **customer(id)** and **purchase_order(id, customer_id)** already exist, the linked columns have compatible types, and the parent key is an appropriate PRIMARY KEY or UNIQUE constraint:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 003-order-customer-fk
      author: database-team
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            tableName: customer
        - tableExists:
            tableName: purchase_order
        - columnExists:
            tableName: purchase_order
            columnName: customer_id
        - not:
            - foreignKeyConstraintExists:
                foreignKeyName: fk_order_customer
                foreignKeyTableName: purchase_order
      changes:
        - addForeignKeyConstraint:
            constraintName: fk_order_customer
            baseTableName: purchase_order
            baseColumnNames: customer_id
            referencedTableName: customer
            referencedColumnNames: id
            onDelete: RESTRICT
            onUpdate: CASCADE
      rollback:
        - dropForeignKeyConstraint:
            baseTableName: purchase_order
            constraintName: fk_order_customer
~~~

Here:

- **baseTableName / baseColumnNames** identify the **child** table and column holding the FK.
- **referencedTableName / referencedColumnNames** identify the **parent** table and key.
- **constraintName** assigns a stable constraint name for tracing, modifying, or dropping later.
- **onDelete: RESTRICT** prevents deleting a customer while orders exist.
- **onUpdate: CASCADE** propagates customer key changes to the order's FK value.
- **preConditions** halt execution if underlying objects are missing or the FK name already exists. They do not prove data is free of orphan records or that an existing FK with the same name has the right definition.
- **rollback** drops the created constraint; it does not restore data updates or deletions caused by referential actions after the migration ran.

The attributes and behavior of **onDelete**, **onUpdate**, **deferrable**, and **initiallyDeferred** depend on the DBMS; do not take a PostgreSQL YAML snippet and apply it verbatim to every database.

### Example Using SET NULL

Suppose **support_ticket** has a nullable **assignee_id** column and **employee** has primary key `id`:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 004-ticket-assignee-fk
      author: database-team
      changes:
        - addForeignKeyConstraint:
            constraintName: fk_ticket_assignee
            baseTableName: support_ticket
            baseColumnNames: assignee_id
            referencedTableName: employee
            referencedColumnNames: id
            onDelete: SET NULL
            onUpdate: CASCADE
      rollback:
        - dropForeignKeyConstraint:
            baseTableName: support_ticket
            constraintName: fk_ticket_assignee
~~~

When an employee is deleted, the ticket remains while `assignee_id` becomes NULL. Before applying, verify the application does not assume this field is always populated; `INNER JOIN` queries may drop unassigned tickets from results, and application code may error when dereferencing `assignee`.

## 6. Mandatory Prerequisites Before Adding Constraints

Configuring the right action is not enough for a migration to succeed. Schema, data, and operational costs must all be considered together.

### Referenced Key and Column Types

The referenced parent column must have appropriate uniqueness (typically a PRIMARY KEY or UNIQUE constraint/index accepted by the DBMS). Data types between child and parent columns must be compatible per DBMS rules. For multi-column keys, **baseColumnNames** and **referencedColumnNames** must match in count and order:

~~~yaml
- addForeignKeyConstraint:
    constraintName: fk_order_line_tenant_order
    baseTableName: order_line
    baseColumnNames: tenant_id,order_id
    referencedTableName: tenant_order
    referencedColumnNames: tenant_id,id
    onDelete: CASCADE
~~~

This composite key example requires **tenant_order** to have an appropriate UNIQUE/PRIMARY KEY on **(tenant_id, id)**. With nullable columns in a composite foreign key, NULL checking depends on `MATCH` rules and the DBMS; do not assume they behave identically to single-column FKs.

### Checking for Orphan Child Records

Before adding an FK, determine whether any child records point to nonexistent parent keys. PostgreSQL example:

~~~sql
SELECT po.id, po.customer_id
FROM purchase_order AS po
LEFT JOIN customer AS c ON c.id = po.customer_id
WHERE po.customer_id IS NOT NULL
  AND c.id IS NULL;
~~~

If rows are returned, adding the FK typically fails when the database validates existing data. Handle each case per business rules: recreate valid parent records, fix references, set links to NULL if permitted, or clean up orphan records under an approved plan. Do not arbitrarily delete data just to make a migration "pass."

If preparing to use `SET NULL`, verify whether the child column has a `NOT NULL` constraint. If preparing to use `SET DEFAULT`, verify the default actually references a valid record. If choosing `CASCADE`, estimate the total number of records across child tables that could be deleted or updated when a parent operation occurs.

### Indexes and Performance

An FK is a data constraint; an index serves query performance and link checking. PostgreSQL does not automatically create an index on the **child column** merely because you add an FK. For **purchase_order.customer_id**, a dedicated index is usually worth considering:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 005-order-customer-index
      author: database-team
      changes:
        - createIndex:
            tableName: purchase_order
            indexName: idx_purchase_order_customer_id
            columns:
              - column:
                  name: customer_id
      rollback:
        - dropIndex:
            tableName: purchase_order
            indexName: idx_purchase_order_customer_id
~~~

Indexes help the database quickly locate child records during parent key deletion/updates and `JOIN` queries. However, indexes increase write cost and consume storage; for very large tables, evaluate online or concurrent index creation strategies per DBMS rather than blindly running DDL that holds prolonged table locks.

## 7. Changing ON DELETE/ON UPDATE on an Existing FK

In many DBMSs, you cannot universally "modify in place" the ON DELETE/ON UPDATE behavior of an existing FK constraint with a single portable operation. The standard approach is to **drop the old FK and create a new FK** with the same column set and updated rules. Put both steps inside a **new changeset**, with a new identifier and a rollback that restores the previous policy if feasible.

Suppose FK **fk_ticket_assignee** previously used **ON DELETE RESTRICT**, and now needs **SET NULL**. Prerequisite: **support_ticket.assignee_id** is nullable, and both data and application handle unassigned tickets.

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 006-ticket-assignee-set-null
      author: database-team
      dbms: postgresql
      preConditions:
        - onFail: HALT
        - onError: HALT
        - foreignKeyConstraintExists:
            foreignKeyName: fk_ticket_assignee
            foreignKeyTableName: support_ticket
      changes:
        - dropForeignKeyConstraint:
            baseTableName: support_ticket
            constraintName: fk_ticket_assignee
        - addForeignKeyConstraint:
            constraintName: fk_ticket_assignee
            baseTableName: support_ticket
            baseColumnNames: assignee_id
            referencedTableName: employee
            referencedColumnNames: id
            onDelete: SET NULL
            onUpdate: CASCADE
      rollback:
        - dropForeignKeyConstraint:
            baseTableName: support_ticket
            constraintName: fk_ticket_assignee
        - addForeignKeyConstraint:
            constraintName: fk_ticket_assignee
            baseTableName: support_ticket
            baseColumnNames: assignee_id
            referencedTableName: employee
            referencedColumnNames: id
            onDelete: RESTRICT
            onUpdate: CASCADE
~~~

This example assumes the prior rules really were **RESTRICT** for DELETE and **CASCADE** for UPDATE. The precondition checks that the FK exists; it does **not** verify the current FK's action behavior. Before running in production, inspect the actual definition and ensure the rollback restores the exact prior rule.

PostgreSQL supports transactional DDL for these operations in typical cases, though adding the constraint and validating data can lock the table. Do not assume every DBMS rolls back atomically if creating the new FK fails: many engines auto-commit DDL. For large tables or high-SLA systems, evaluate lock duration, creating the constraint unvalidated if the DBMS supports it, and validating afterward in a separate workflow; this is a DBMS-specific decision.

**Do not edit old changesets** just to change ON DELETE. Already-executed changesets have their own checksums and history in `DATABASECHANGELOG`; editing old content creates drift across environments and can cause Liquibase to reject execution due to a checksum mismatch.

## 8. Verifying Behavior with SQL in a Test Environment

After Liquibase applies an FK, verify not only that the constraint exists, but also its actual runtime behavior.

### Inspecting Rules Stored in the Database

In PostgreSQL, query standard metadata:

~~~sql
SELECT
    rc.constraint_name,
    rc.update_rule,
    rc.delete_rule
FROM information_schema.referential_constraints AS rc
WHERE rc.constraint_name = 'fk_order_customer';
~~~

The expected result for the first example is **update_rule = CASCADE** and **delete_rule = RESTRICT**. If multiple schemas exist, add a **constraint_schema** filter to pinpoint the exact constraint.

### Testing DELETE and UPDATE in a Controlled Manner

In a **test database with sample data**, create corresponding `customer` and `purchase_order` records. Then verify:

1. **ON DELETE RESTRICT:** deleting a `customer` with existing `purchase_order` records must be rejected; the orders still remain.
2. **ON UPDATE CASCADE:** changing `customer.id` via a test procedure; `purchase_order.customer_id` must update accordingly.
3. **ON DELETE SET NULL:** in the `support_ticket`–`employee` relationship, delete the employee and confirm the ticket remains with `assignee_id = NULL`.
4. **ON DELETE CASCADE:** in the `purchase_order_item`–`purchase_order` relationship, delete the order and confirm dependent items are deleted while verifying no other tables are unexpectedly affected.

To avoid unintended changes to test data, use isolated data and rollbackable transactions where supported by the DBMS for test commands. When a `DELETE` intentionally triggers an error, PostgreSQL places the current transaction in an aborted state; `ROLLBACK` that transaction or use `SAVEPOINT` and `ROLLBACK TO SAVEPOINT` before running the next test.

Avoid testing `CASCADE` behavior by deleting real rows in production. Do not rely solely on a statement succeeding; verify **affected row counts**, remaining relationships, dependent objects, and performance.

## 9. Preconditions, Checksums, and Deployment History

Liquibase lets you use **preConditions** to check whether tables/columns/FKs exist and **sqlCheck** to evaluate specific data conditions. When adding an FK, keep in mind:

- **onFail: HALT** is appropriate when mandatory conditions are unmet, such as a missing parent table or orphan data.
- **onError: HALT** is appropriate when metadata or data conditions cannot be queried; never treat evaluation errors as grounds to skip automatically.
- **MARK_RAN** should only be used if you have proven the database is already in a state equivalent to the marked changeset; matching FK name existence alone does not prove ON DELETE/ON UPDATE rules match.
- **sqlCheck** is commonly used for data counts; SQL statements, schema scope, and query cost must suit the actual database.

Example precondition checking for zero orphan records in PostgreSQL:

~~~yaml
preConditions:
  - onFail: HALT
  - onError: HALT
  - sqlCheck:
      expectedResult: "0"
      sql: |
        SELECT COUNT(*)
        FROM purchase_order po
        LEFT JOIN customer c ON c.id = po.customer_id
        WHERE po.customer_id IS NOT NULL
          AND c.id IS NULL
~~~

This YAML snippet is **the preConditions block to place inside a changeset**, not a complete standalone changelog. On large tables, counting can be expensive; estimate and test in an equivalent environment. Moreover, pre-checks do not eliminate concurrent writes occurring between the check step and constraint creation; DDL can still fail, so a handling plan is required.

Upon successful update, Liquibase records the changeset in **DATABASECHANGELOG** with its identifier and checksum to avoid re-running structural migrations. If FK behavior changes in the future, create a new changeset and keep old changesets immutable. **DATABASECHANGELOGLOCK** prevents multiple Liquibase processes from updating the schema simultaneously, but does not substitute for testing how `CASCADE` impacts application data.

## 10. Coordinating with Spring Boot/JPA

In Java applications, ORM/JPA manages object relationships and can configure entity deletion behaviors. However, keep them distinct:

| Mechanism | Who Executes It? | Meaning |
|---|---|---|
| FK **ON DELETE CASCADE** | Database | Deletes child rows when the parent row is deleted per the constraint |
| FK **ON UPDATE CASCADE** | Database | Updates child FK values when the parent key changes |
| JPA **CascadeType.REMOVE** | ORM/persistence context | Propagates remove operations to related entities per mapping |
| JPA **orphanRemoval=true** | ORM | Deletes child entities when removed from an ORM-managed relationship |
| Hibernate **@OnDelete** (if used) | ORM declaration that may influence Hibernate-generated DDL | Does not automatically alter existing Liquibase changelogs |

These mechanisms can produce similar data effects yet differ in trigger points and observability. For instance, deleting a customer via direct SQL triggers database cascade if the FK has `ON DELETE CASCADE`, but **does not** run JPA entity cascade logic. Conversely, the ORM may emit multiple `DELETE` statements per mapping-configured cascades even if the FK uses `RESTRICT`.

When Liquibase owns the schema, Hibernate configuration should avoid altering DDL automatically, e.g., using **spring.jpa.hibernate.ddl-auto=validate** or **none** depending on workflow. When changing FK rules, review JPA mappings, transaction lifecycles, and entity events/callbacks; ORM callbacks are not necessarily invoked for records deleted via database cascade.

A Spring Boot configuration illustrating changelog path setup:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
  jpa:
    hibernate:
      ddl-auto: validate
~~~

If migrations run in a separate CI/CD job, explicitly decide which party executes Liquibase. Avoid configurations where both the pipeline and multiple application replicas own migrations without coordination.

## 11. CI/CD, Rollback, and Multi-Environment Deployment

Changing referential rules must be treated as a business behavior change: the same `DELETE` that was previously rejected may after migration automatically delete or unlink many records. Therefore, the release process must verify it before applying.

A recommended deployment flow:

1. **Business specification:** do child records share the parent's lifecycle, is history retention required, can the FK become NULL?
2. **Schema/data verification:** parent key is UNIQUE, column types compatible, no orphan data, suitable defaults/nullability; quantify data that could be cascaded.
3. **Author new changeset:** give the constraint a clear name, declare ON DELETE/ON UPDATE, and add appropriate preconditions and rollback.
4. **Test environment verification:** run **liquibase validate**, inspect SQL with **liquibase update-sql**, run **update** on a representative database, and test real `INSERT`/`UPDATE`/`DELETE` flows.
5. **Performance and lock assessment:** measure constraint alteration duration, verify child-column indexes, and test key deletion/change scenarios involving many related records.
6. **Promote same changelog across staging/production:** use the exact reviewed changeset without editing already-executed migrations; schedule appropriately if long table locks are needed.
7. **Monitor and verify:** check `DATABASECHANGELOG`, FK metadata, application logs, foreign key errors, dependent record counts, and query impact.

You can consider **rollback** by dropping the new FK and recreating the old FK, but rolling back **constraint rules** does not resurrect records deleted by `CASCADE` or restore links cleared by `SET NULL`. Data recovery requires backups, audit logs, or dedicated business procedures. In many cases, a forward-fix changeset is safer than attempting to revert to the previous state.

Also consider application version compatibility during rolling deployments: the old application might assume deleting a customer is rejected, whereas the new application allows deletion and expects cascading. Changing the FK before vs. after application deployment must be planned so both versions run safely during the transition window.

## 12. Common Mistakes

**Using CASCADE just to avoid foreign key errors.** This decision can wipe data in bulk. Prove that child records are allowed to disappear with the parent; otherwise use `RESTRICT` or an appropriate business mechanism.

**Declaring SET NULL when the column is NOT NULL.** When the parent is deleted, the database cannot write NULL into a required column. Design for nullability and update application logic before enabling the rule.

**Assuming SET DEFAULT automatically creates a fallback parent record.** Defaults do not create parents; the default value must satisfy the FK or be a valid NULL.

**Assuming NO ACTION skips referential integrity.** The database still checks; the difference from `RESTRICT` relates to check timing and deferrability, depending on the DBMS.

**Confusing ON UPDATE with normal data updates.** `ON UPDATE` only applies to changes to the referenced key value. Changing a customer's email or name does not trigger the rule if the FK points to `id`.

**Forgetting an index on the child column.** When deleting/changing a parent key, the database must locate related child rows; missing an index can slow operations and prolong lock duration.

**Adding an FK over dirty data.** Orphan records cause constraint validation to fail; do not fix this by arbitrarily skipping validation.

**Editing an already-deployed changeset.** Causes checksum mismatches or inconsistent definitions across environments. Create a new changeset and document the forward transition.

**Treating an FK rollback as a data rollback.** Changing a constraint does not undo previously deleted rows or updated values.

## 13. Self-Check Exercise

Consider the following three relationships:

1. **purchase_order → customer:** orders must be retained long-term for auditing even when the customer becomes inactive.
2. **purchase_order_item → purchase_order:** each line item exists solely with the order, and business rules genuinely permit physical order deletion in this environment.
3. **support_ticket → employee:** tickets must still be preserved when the assigned employee leaves the organization and may remain unassigned.

Propose an **ON DELETE** rule for each relationship and identify one pre-migration check.

Reference answers:

- **purchase_order → customer:** **RESTRICT** or **NO ACTION** with immediate checking; check how many dependent orders exist to design a deactivation flow instead of deleting customers.
- **purchase_order_item → purchase_order:** **CASCADE** when the child lifecycle is truly dependent; check how many item rows could be deleted with a single order and any downstream cascade chains.
- **support_ticket → employee:** **SET NULL** if `assignee_id` is nullable; verify the schema and that the application handles unassigned tickets.

For **ON UPDATE**, if primary key `id` is immutable, choosing **RESTRICT** or **NO ACTION** and disallowing ID edits in the application is usually clearer; if a business key is referenced and mutable, consider **CASCADE** alongside testing dependent data.

## 14. Principles to Remember

**ON DELETE** protects or transforms child data when **deleting a parent record**; **ON UPDATE** handles changes when **the referenced parent key value changes**. **RESTRICT/NO ACTION** preserves integrity by blocking invalid operations, **CASCADE** propagates the effect, **SET NULL** removes the link, and **SET DEFAULT** switches to a valid default value if supported by the DBMS. A foreign key only works properly when data, nullability/defaults, unique keys, indexes, and application logic all align.

In **DATABASE_SCHEMA_MIGRATION_LIQUIBASE**, these rules must be declared explicitly in **addForeignKeyConstraint** and managed via new changesets when modified. Combining preconditions, orphan data checks, `update-sql` reviews, `UPDATE`/`DELETE` testing, checksums, `DATABASECHANGELOG`, rollback or forward-fix plans, and CI/CD pipelines keeps referential behavior consistent across environments and prevents unintended data loss.
