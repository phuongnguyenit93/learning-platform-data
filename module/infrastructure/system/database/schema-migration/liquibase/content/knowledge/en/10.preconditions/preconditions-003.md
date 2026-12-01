# Checking Existing Tables, Columns, Keys, and Objects

In the **Preconditions** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, a common task is deciding whether a changeset should run based on the current state of the database. Liquibase provides **preConditions** to check whether a table already exists, whether a column is already present, whether primary/foreign keys have the expected names, or whether an index, view, or sequence exists. This is a useful protective layer when managing schema and data changes with changelogs, changesets, checksums, and deployment history, as well as when designing verified migrations, rollbacks, and promoting the same artifact across environments with Spring Boot or CI/CD.

A precondition does not modify the database itself. It evaluates to **pass**, **fail**, or **evaluation error**; Liquibase handles the outcome according to its onFail/onError policy. To use it safely, authors must know **which object, in which schema, using which attributes** they are checking, and accurately interpret whether an existing object truly equates to the desired state.

## 1. Why Check Existence Before a Migration?

Consider the following changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-001-create-customer"
      author: "team-db"
      changes:
        - createTable:
            tableName: customer
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
~~~

If the customer table already exists because of a previous script, the createTable operation can fail. Several scenarios may occur:

- Completely fresh database: the table does not exist yet, and the changeset needs to execute.
- Database already ran this exact changeset: Liquibase recognizes the history in **DATABASECHANGELOG** and normally does not re-run the changeset.
- Database has a customer table created outside Liquibase: the table exists, yet the changeset has not been recorded.
- Database has a table with the same name but a different structure than expected: checking only the table name will miss the difference.
- Database has multiple schemas/tenants: a customer table may exist in another schema while the target schema still lacks it.

Preconditions let developers express migration assumptions and choose intentional handling. However, existence checks do not replace reading **DATABASECHANGELOG**, do not prove the schema is completely valid, and do not automatically synchronize deployment history.

## 2. Where Are Preconditions Placed and How Are They Evaluated?

Preconditions can be placed at the **changelog** or **changeset** scope.

Changelog-level preconditions set shared conditions for processing the changelog. For example, preventing deployment on an incompatible DBMS:

~~~yaml
databaseChangeLog:
  - preConditions:
      - onFail: HALT
      - dbms:
          type: postgresql
  - changeSet:
      id: "20261119-001-create-customer"
      author: "team-db"
      changes:
        - createTable:
            tableName: customer
            columns:
              - column:
                  name: id
                  type: BIGINT
~~~

Changeset-level preconditions attach directly to a single change:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-002-add-customer-phone"
      author: "team-db"
      preConditions:
        - onFail: HALT
        - tableExists:
            tableName: customer
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: phone
                  type: VARCHAR(30)
~~~

In the second example, the condition confirms that the customer table exists before adding the column. If the table does not exist, the HALT policy tells Liquibase to stop instead of letting the SQL statement fail with a harder-to-diagnose error.

**Order of reasoning:** determine whether the changeset falls within the execution scope, check history to see if it is already recorded, and then evaluate preconditions for the run. For an ordinary changeset that is already recorded, Liquibase does not need to re-execute it just to evaluate preconditions. A precondition is not a continuous schema monitoring mechanism after every deployment.

Note that at the changelog level, options for handling failure are more restricted than at the changeset level. Behaviors like MARK_RAN or CONTINUE are meant for changeset-level preconditions; do not place them arbitrarily on global preconditions.

## 3. Built-in Existence Checks

Liquibase includes schema/object-style preconditions to inspect database metadata. Common types include:

| Precondition | Question to Answer | Typical Attributes |
|---|---|---|
| `tableExists` | Does the table already exist? | `tableName`, `schemaName` |
| `columnExists` | Does the column belong to the table? | `tableName`, `columnName`, `schemaName` |
| `primaryKeyExists` | Does the primary key already exist? | `tableName`, `primaryKeyName`, `schemaName` |
| `foreignKeyConstraintExists` | Does the foreign key already exist? | `foreignKeyName`, `foreignKeyTableName`, `schemaName` |
| `uniqueConstraintExists` | Does the unique constraint already exist? | `tableName`, `constraintName`, `schemaName` |
| `indexExists` | Does the index already exist? | `indexName`, `tableName`, `schemaName` |
| `viewExists` | Does the view already exist? | `viewName`, `schemaName` |
| `sequenceExists` | Does the sequence already exist? | `sequenceName`, `schemaName` |

Support, required attributes, and how Liquibase queries metadata can vary by Liquibase version and DBMS. Verify against your project's version when configuring; some preconditions may take a database snapshot to determine the result, making checks costly on large schemas.

For objects without an appropriate built-in precondition—such as a specific trigger, function property, or partition—you can use **sqlCheck** with a DBMS-specific metadata query, or use another verification mechanism supported by the project. Do not assume every object type has a built-in `xxxExists` precondition.

## 4. Checking Tables with tableExists

### Allow Creating a Table Only When It Does Not Yet Exist

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-003-create-invoice"
      author: "team-db"
      preConditions:
        - onFail: MARK_RAN
        - not:
            - tableExists:
                schemaName: app
                tableName: invoice
      changes:
        - createTable:
            schemaName: app
            tableName: invoice
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
~~~

Here, `not` inverts the result: if the table does not exist, the precondition passes and the changeset runs; if the table already exists, the precondition fails. With `onFail: MARK_RAN`, Liquibase **records the changeset as ran without executing** createTable. In DATABASECHANGELOG, you will see `EXECTYPE=MARK_RAN`.

The MARK_RAN policy is only sensible when a verification process has confirmed that the existing table matches the structure expected by the changeset. If the table merely shares a name while missing columns, missing keys, or using wrong data types, marking it ran masks **schema drift**. Whenever strict schema correctness is required, prefer `HALT` and investigate first.

### Require a Table to Exist Before Modifying It

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-004-add-invoice-status"
      author: "team-db"
      preConditions:
        - onFail: HALT
        - tableExists:
            schemaName: app
            tableName: invoice
      changes:
        - addColumn:
            schemaName: app
            tableName: invoice
            columns:
              - column:
                  name: status
                  type: VARCHAR(20)
~~~

In this example, a missing table is **a dependency error** and must not mark the change as complete. HALT prevents the pipeline from continuing with an unready schema.

## 5. Checking Columns with columnExists

The existence of a table does not prove that the column to be added is absent. Combine both checks:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-005-add-customer-phone"
      author: "team-db"
      preConditions:
        - onFail: HALT
        - and:
            - tableExists:
                schemaName: app
                tableName: customer
            - not:
                - columnExists:
                    schemaName: app
                    tableName: customer
                    columnName: phone
      changes:
        - addColumn:
            schemaName: app
            tableName: customer
            columns:
              - column:
                  name: phone
                  type: VARCHAR(30)
      rollback:
        - dropColumn:
            schemaName: app
            tableName: customer
            columnName: phone
~~~

The condition allows execution when **the customer table exists** and **the phone column does not yet exist**. If the table is missing or the column already exists, onFail: HALT clearly flags the violated assumption.

Contrast this with:

~~~yaml
preConditions:
  - onFail: MARK_RAN
  - and:
      - tableExists:
          tableName: customer
      - not:
          - columnExists:
              tableName: customer
              columnName: phone
~~~

In the second example, if **the customer table does not exist**, the entire condition fails and MARK_RAN still records the changeset as ran, even though the column does not exist either. This pattern easily corrupts history. When different outcomes are required for distinct cases, design an explicit check flow or split changesets/conditions clearly rather than applying one MARK_RAN policy to every failure reason.

**columnExists only confirms presence**; it does not check VARCHAR(30) type, length, NULL/NOT NULL, default value, or collation. If the migration depends on those properties, perform additional verification via snapshot/diff, metadata SQL, or appropriate application checks.

## 6. Checking Primary Keys and Unique Constraints

### Primary Keys with primaryKeyExists

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-006-add-order-pk"
      author: "team-db"
      preConditions:
        - onFail: HALT
        - and:
            - tableExists:
                schemaName: app
                tableName: purchase_order
            - not:
                - primaryKeyExists:
                    schemaName: app
                    tableName: purchase_order
      changes:
        - addPrimaryKey:
            schemaName: app
            tableName: purchase_order
            columnNames: id
            constraintName: pk_purchase_order
      rollback:
        - dropPrimaryKey:
            schemaName: app
            tableName: purchase_order
            constraintName: pk_purchase_order
~~~

The condition aims to avoid adding a primary key when the table already has one. If you need to check a **specific key name** such as pk_purchase_order, you can use the `primaryKeyName` attribute as supported by your DBMS/Liquibase, while still verifying whether that key applies to the expected columns and order.

Before adding a primary key, always check the data: do key columns contain NULLs or duplicates? A precondition checking key **existence** does not verify data cleanliness for adding a new key.

### Unique Constraints with uniqueConstraintExists

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-007-unique-customer-email"
      author: "team-db"
      preConditions:
        - onFail: HALT
        - not:
            - uniqueConstraintExists:
                schemaName: app
                tableName: customer
                constraintName: uq_customer_email
      changes:
        - addUniqueConstraint:
            schemaName: app
            tableName: customer
            columnNames: email
            constraintName: uq_customer_email
      rollback:
        - dropUniqueConstraint:
            schemaName: app
            tableName: customer
            constraintName: uq_customer_email
~~~

Here, the condition verifies that **the constraint named uq_customer_email** does not yet exist. It does not prove the email data has no duplicates; addUniqueConstraint can still fail if violating data exists. A **unique index** and a **unique constraint** may be represented or checked differently depending on the DBMS. Do not confuse `indexExists` with `uniqueConstraintExists` and assume they are always equivalent.

Also keep in mind that constraint names can be auto-generated by the DBMS, case-folded, or placed in a different schema. When precision matters, query database metadata to find the exact actual name before writing the precondition.

## 7. Checking Foreign Keys with foreignKeyConstraintExists

Example: the invoice table has a customer_id column and needs a foreign key referencing the customer table:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-008-add-invoice-customer-fk"
      author: "team-db"
      preConditions:
        - onFail: HALT
        - and:
            - tableExists:
                schemaName: app
                tableName: invoice
            - tableExists:
                schemaName: app
                tableName: customer
            - columnExists:
                schemaName: app
                tableName: invoice
                columnName: customer_id
            - not:
                - foreignKeyConstraintExists:
                    schemaName: app
                    foreignKeyTableName: invoice
                    foreignKeyName: fk_invoice_customer
      changes:
        - addForeignKeyConstraint:
            baseTableSchemaName: app
            baseTableName: invoice
            baseColumnNames: customer_id
            referencedTableSchemaName: app
            referencedTableName: customer
            referencedColumnNames: id
            constraintName: fk_invoice_customer
      rollback:
        - dropForeignKeyConstraint:
            baseTableSchemaName: app
            baseTableName: invoice
            constraintName: fk_invoice_customer
~~~

Points to read carefully:

- `foreignKeyTableName` specifies **the table holding the foreign key column**, here invoice; it is not the referenced parent table.
- `foreignKeyName` is the name of the constraint to check, not the customer_id column name.
- Checking the participating tables and columns helps surface errors earlier, yet is insufficient on its own: the customer table must have a valid referenced key.
- Existing invoice.customer_id values must match valid customer.id values; if orphaned values exist, adding the foreign key will fail.

When an equivalent FK already exists under a different name, a precondition checking a **specific name** may still pass, leading to functionally duplicate constraints or DBMS errors. For sensitive migrations, check both constraint names and actual definitions via metadata or diff.

## 8. Checking Indexes with indexExists

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-009-index-customer-email"
      author: "team-db"
      preConditions:
        - onFail: HALT
        - and:
            - tableExists:
                schemaName: app
                tableName: customer
            - not:
                - indexExists:
                    schemaName: app
                    tableName: customer
                    indexName: ix_customer_email
      changes:
        - createIndex:
            schemaName: app
            tableName: customer
            indexName: ix_customer_email
            columns:
              - column:
                  name: email
      rollback:
        - dropIndex:
            schemaName: app
            tableName: customer
            indexName: ix_customer_email
~~~

`indexExists` helps avoid creating an index whose name is already taken. Yet the presence of an index does not guarantee it was created on the right columns, in the right order, with UNIQUE, or with the expected WHERE predicate. Some DBMSs automatically create indexes for primary/unique keys; metadata representation also varies.

If the change aims to optimize performance, beyond checking index existence you should inspect query plans, table size, write-locking risk, and DBMS online/concurrent index creation support. Existence preconditions do not solve those concerns.

## 9. Checking Views and Sequences

### Views with viewExists

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-010-create-customer-view"
      author: "team-db"
      preConditions:
        - onFail: HALT
        - not:
            - viewExists:
                schemaName: app
                viewName: v_customer_email
      changes:
        - createView:
            schemaName: app
            viewName: v_customer_email
            selectQuery: SELECT id, email FROM app.customer
      rollback:
        - dropView:
            schemaName: app
            viewName: v_customer_email
~~~

`viewExists` only confirms that the view name exists. If you need to update a view definition, options like replaceIfExists or a changeset configured with runOnChange can help, but must be verified against the DBMS. Never mark a changeset complete merely because a same-named view exists with a different SELECT query.

### Sequences with sequenceExists

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-011-create-event-sequence"
      author: "team-db"
      preConditions:
        - onFail: HALT
        - not:
            - sequenceExists:
                schemaName: app
                sequenceName: event_id_seq
      changes:
        - createSequence:
            schemaName: app
            sequenceName: event_id_seq
            startValue: 1
            incrementBy: 1
      rollback:
        - dropSequence:
            schemaName: app
            sequenceName: event_id_seq
~~~

Not every DBMS supports standalone sequences with identical syntax. If a module targets multiple database engines, combine `dbms` filters or separate DBMS-specific changesets. Sequence existence also does not prove it has the right increment, cache, owner, or current value.

## 10. Combining Conditions with and, or, and not

Existence conditions can be nested with logical operators:

~~~yaml
preConditions:
  - onFail: HALT
  - and:
      - tableExists:
          schemaName: app
          tableName: customer
      - columnExists:
          schemaName: app
          tableName: customer
          columnName: id
      - not:
          - indexExists:
              schemaName: app
              tableName: customer
              indexName: ix_customer_email
~~~

This means all three conditions must pass: customer table exists, id column exists, and ix_customer_email index does not exist yet.

The operators:

| Operator | Passes When | Use Case |
|---|---|---|
| `and` | All child conditions pass | Require multiple dependencies to hold together |
| `or` | At least one child condition passes | Accept any of several valid schema states |
| `not` | Child condition fails | Require an object not to exist yet |

Condition groups can also be nested. Liquibase evaluates logical conditions consistently with branch outcomes; however, never build logic that depends on **side effects** of a precondition. Checks must be read-only operations that do not mutate data.

When conditions become overly deep or require numerous environment-specific branches, revisit the migration design. A hard-to-read precondition can conceal schema drift and cause critical changesets to be skipped mistakenly.

## 11. Distinguishing onFail, onError, and Choosing Behavior

Preconditions have two key abnormal outcomes:

- **Fail:** the check executed, but the result failed the condition. For example, tableExists reports that customer does not exist yet.
- **Error:** the check itself encountered an error. For example, lost metadata permissions, connection failure, or invalid sqlCheck syntax.

Thus, `onFail` and `onError` are not synonymous. Example:

~~~yaml
preConditions:
  - onFail: HALT
  - onError: HALT
  - onFailMessage: "Schema does not yet meet conditions to add key"
  - onErrorMessage: "Unable to evaluate database metadata"
  - tableExists:
      schemaName: app
      tableName: invoice
~~~

Common behaviors at the **changeset level**:

| Policy | When Precondition Fails | When to Consider |
|---|---|---|
| `HALT` | Stops deployment with an error | When missing objects represent an invalid state or data risk |
| `WARN` | Logs a warning and continues per rules | When only visibility is needed; unsuitable for blocking dangerous DDL |
| `CONTINUE` | Skips the changeset on this run without marking it ran | When the change can be re-evaluated in a later run |
| `MARK_RAN` | Skips execution but records the changeset as ran | Only when you have verified the database truly matches the desired result |

`CONTINUE` and `MARK_RAN` are valid only for changeset-level preconditions; at the changelog level, normally use `HALT` or `WARN`. Behavior can vary depending on declared onFail or onError values, so always check the actual configuration.

**Operational warning:** MARK_RAN runs no SQL; if a changeset contains multiple changes and only part of the schema exists, MARK_RAN will skip the missing changes too. Never use MARK_RAN indiscriminately just to make migrations "turn green" when an object already exists.

## 12. Deeper Checks Using sqlCheck

`...Exists` preconditions generally answer existence questions. When you need to check exact definitions or data, `sqlCheck` can return **a single scalar value** and compare it against expectedResult.

PostgreSQL example: before adding a unique constraint on email, confirm no duplicate email groups exist in the existing table:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-012-check-email-unique"
      author: "team-db"
      preConditions:
        - onFail: HALT
        - and:
            - tableExists:
                schemaName: app
                tableName: customer
            - columnExists:
                schemaName: app
                tableName: customer
                columnName: email
            - sqlCheck:
                expectedResult: "0"
                sql: |
                  SELECT COUNT(*)
                  FROM (
                    SELECT email
                    FROM app.customer
                    WHERE email IS NOT NULL
                    GROUP BY email
                    HAVING COUNT(*) > 1
                  ) duplicated;
      changes:
        - addUniqueConstraint:
            schemaName: app
            tableName: customer
            columnNames: email
            constraintName: uq_customer_email
      rollback:
        - dropUniqueConstraint:
            schemaName: app
            tableName: customer
            constraintName: uq_customer_email
~~~

If any non-NULL email is duplicated, the query returns a number greater than 0, the precondition fails, and Liquibase halts. The example excludes NULLs to match common UNIQUE interpretations; always verify UNIQUE and NULL semantics for your target DBMS. It also does not yet check whether a constraint named uq_customer_email already exists; add appropriate checks if the database may have experienced out-of-band changes.

Example checking column type via PostgreSQL metadata:

~~~sql
SELECT COUNT(*)
FROM information_schema.columns
WHERE table_schema = 'app'
  AND table_name = 'customer'
  AND column_name = 'email'
  AND data_type = 'character varying'
  AND character_maximum_length = 320;
~~~

That query works only when metadata views, schema names, and data types match the PostgreSQL target. MySQL, SQL Server, and Oracle require their own system queries. Never place DBMS-specific metadata SQL in a multi-DBMS migration without appropriate `dbms` filters or configuration branches.

A `sqlCheck` precondition is designed to **read** database state. Avoid INSERT, UPDATE, DELETE, or DDL inside preconditions: they can introduce side effects simply because Liquibase is checking deployment readiness.

## 13. Identifying Catalog, Schema, and Object Naming

A common mistake is omitting `schemaName` and assuming Liquibase will inspect the right schema. When multiple schemas coexist, results can differ from expectations.

Key points to remember:

- **catalogName** and **schemaName** are distinct concepts; catalog/schema organization depends on the DBMS.
- If schemaName is omitted, Liquibase usually falls back to the connection/configured default schema; verify that it matches the intended application schema.
- PostgreSQL uses `search_path`; unqualified SQL may resolve differently from how preconditions query metadata.
- Identifiers created with double quotes may be case-sensitive; unquoted identifiers are normalized according to each DBMS's rules.
- Some DBMSs impose name length limits and truncate or auto-generate constraint/index names.
- Checking an object name without matching table/schema can succeed in one location while failing in another.

When deploying the same changelog across multiple environments, changelog parameters can be used:

~~~yaml
preConditions:
  - onFail: HALT
  - tableExists:
      schemaName: "${appSchema}"
      tableName: customer
~~~

The appSchema value must come from a controlled configuration source and match the schemaName used in `changes` and `rollback`. Changing parameters after deployment does not move existing objects to a new schema. Before rolling back, reconfirm the exact value used during update.

## 14. Reading Preconditions Alongside DATABASECHANGELOG History

Preconditions and the DATABASECHANGELOG table answer different questions:

- **DATABASECHANGELOG:** Has Liquibase recorded the changeset (id, author, filename) in the target database?
- **Precondition:** Does the database currently hold the objects or data required for the change?
- **Actual schema inspection:** Do definitions, permissions, data, and dependencies match expectations?

For instance, if the invoice table exists with no matching row in DATABASECHANGELOG:

1. The table might have been created outside Liquibase.
2. A baseline/history synchronization process might be incomplete.
3. The changeset's filename, id, or author might have changed.
4. You might be connected to the wrong schema or database.

If a table-creation changeset is set to `onFail: MARK_RAN` when the table already exists, DATABASECHANGELOG may record EXECTYPE=MARK_RAN. This shows Liquibase **marked it**, not that it actually created the table.

Conversely, if a changeset was previously recorded as EXECUTED, subsequent out-of-band schema edits outside Liquibase are not detected automatically by preconditions on normal updates. Auditing schema drift requires snapshots/diffs, metadata queries, or dedicated checks rather than treating preconditions as continuous monitoring.

## 15. Testing and Rollback in Multi-Environment Workflows

Before promoting a changeset with preconditions to staging or production, verify in order:

1. Confirm JDBC URL, DBMS, database, schema, migration account, and Liquibase version.
2. Read the changelog and verify whether the changeset matches the current environment's context/label/dbms filters.
3. Check DATABASECHANGELOG to see if the id–author–filename identity is already recorded.
4. Use metadata SQL or snapshots to inspect existing tables/columns/keys, especially before considering MARK_RAN.
5. Run `liquibase validate` to catch structural changelog and configuration errors.
6. Run `liquibase status --verbose` and `liquibase update-sql` to review the execution plan. Note that precondition evaluation in SQL output mode depends on configuration/version; never treat generated SQL as final proof of live execution state.
7. Deploy using `liquibase update` inside a controlled orchestrated job.
8. Verify DATABASECHANGELOG, EXECTYPE, and actual post-deployment schema/data.

Preconditions guarding the **forward deployment** path are not automatically sufficient protection for the **rollback** path. For example, dropColumn in rollback can erase data added after addColumn. Before rolling back, inspect rollback SQL, target objects, foreign key dependencies, and backups/recovery options. If an existing object differs in structure, automated rollback may not safely restore the original state.

In CI/CD or Spring Boot, the same changelog may run against multiple databases and see preconditions produce different results. That is normal if environments differ in schema; any discrepancy must be explained before letting the pipeline pass. Never alter id/author just to force a changeset to re-run, and never manually edit DATABASECHANGELOG to turn a mismatch into "done."

## 16. Diagnosing Common Errors

| Symptom | Possible Cause | Remediation |
|---|---|---|
| tableExists fails even though table is visible | Wrong schema/catalog checked or case mismatch | Verify schemaName, default schema, quoted identifiers, and connection |
| columnExists passes yet addColumn still fails | Column is in another schema, condition did not require absence, or change happened between check and run | Re-check tableExists + not columnExists combination, SQL, and history |
| MARK_RAN applied yet columns/keys are missing | Checked table name only and marked the entire changeset | Compare full state; design verified supplemental changesets |
| Foreign key exists yet precondition misses it | Wrong foreignKeyName or foreignKeyTableName; DBMS auto-generated name | Query constraint metadata and confirm FK base table |
| indexExists passes yet index fails query needs | Same name but wrong columns, order, or predicate | Inspect index definition, EXPLAIN, and optimization plan |
| primaryKeyExists fails | Wrong schemaName, tableName, or key name; table uses another key | Compare primary key metadata and actual constraint name |
| Adding UNIQUE fails despite uniqueConstraintExists passing | Duplicate data exists or equivalent constraint/index exists under another name | Inspect data, constraint names, and object types |
| sqlCheck errors in one environment | DBMS-dependent metadata query or missing permissions | Fix SQL for the DBMS, check privileges, or use built-in precondition |
| validate succeeds yet update fails | Validate does not prove live data or DDL validity | Test on representative DB, review SQL, metadata, and transactions |
| Precondition misses post-deployment schema drift | Already ran changesets are not checked as continuous rules | Use diff/snapshot, schema audits, and new forward-fix changesets |

If you suspect a metadata issue, run read-only queries against **the exact database** Liquibase connects to. Never infer production state from development or staging results.

## 17. Hands-On Lab: Adding a Column and Creating an Index Safely

**Context:** A test database already has table app.customer(id, email). We need to add a phone column and a query index. Use two independent changesets:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-020-add-customer-phone"
      author: "team-db"
      preConditions:
        - onFail: HALT
        - and:
            - tableExists:
                schemaName: app
                tableName: customer
            - not:
                - columnExists:
                    schemaName: app
                    tableName: customer
                    columnName: phone
      changes:
        - addColumn:
            schemaName: app
            tableName: customer
            columns:
              - column:
                  name: phone
                  type: VARCHAR(30)
      rollback:
        - dropColumn:
            schemaName: app
            tableName: customer
            columnName: phone

  - changeSet:
      id: "20261119-021-index-customer-phone"
      author: "team-db"
      preConditions:
        - onFail: HALT
        - and:
            - columnExists:
                schemaName: app
                tableName: customer
                columnName: phone
            - not:
                - indexExists:
                    schemaName: app
                    tableName: customer
                    indexName: ix_customer_phone
      changes:
        - createIndex:
            schemaName: app
            tableName: customer
            indexName: ix_customer_phone
            columns:
              - column:
                  name: phone
      rollback:
        - dropIndex:
            schemaName: app
            tableName: customer
            indexName: ix_customer_phone
~~~

**Execution steps:**

1. Prepare a test database containing schema app and table customer, without the phone column or ix_customer_phone index.
2. Run validate, status --verbose, and update-sql; observe which changesets will run and which schema the SQL targets.
3. Run update and confirm the phone column and ix_customer_phone index actually exist.
4. Query DATABASECHANGELOG; confirm both changesets are recorded and inspect EXECTYPE.
5. Re-run update; under normal rules, the two recorded changesets will be skipped.
6. On a **separate test database**, pre-create the phone column without Liquibase history; run status and observe the first changeset's HALT precondition failing during update.
7. Compare against assuming MARK_RAN: if you only marked the first changeset as ran, would the index and column definition be guaranteed correct? **No.** Both data types and dependencies must be verified.
8. Preview rollback SQL and execute rollback only in a test environment where data loss is acceptable, after assessing dropColumn impact.

**Self-check questions:**

- Need to run addColumn only when the column does not exist yet: what to use? **not + columnExists**, usually paired with tableExists.
- Want to avoid adding a duplicate-named FK: what to use? **foreignKeyConstraintExists**, verifying the exact FK table and constraint name.
- Does absence of a unique constraint prove data has no duplicates? **No**; data must be checked.
- Does MARK_RAN execute the createTable SQL? **No**, it only records the changeset per policy when the condition fails.
- If a changeset ran and the table was later manually dropped, will the precondition automatically recreate the table on the next update? **No** under standard changeset rules; drift must be identified and addressed via a dedicated remediation workflow.

## 18. Existence Precondition Review Checklist

- [ ] Selected the right precondition type for table, column, key, index, view, or sequence.
- [ ] Confirmed DBMS and Liquibase version support for the used preconditions and attributes.
- [ ] Specified schemaName/catalogName explicitly when environments have multiple schemas.
- [ ] Verified the exact FK base table, constraint/index name, and actual definition.
- [ ] Combined `and`, `or`, `not` according to business conditions without unexpected branches.
- [ ] Distinguished **object exists** from **object has correct structure**.
- [ ] Distinguished onFail from onError, choosing HALT/CONTINUE/MARK_RAN intentionally.
- [ ] Avoided using MARK_RAN to hide unverified schema drift.
- [ ] Preconditions only read database state; sqlCheck has no side effects.
- [ ] Verified constraints can actually be applied to existing data.
- [ ] Checked DATABASECHANGELOG and EXECTYPE alongside object state.
- [ ] Reviewed SQL and tested migrations on a representative database before production.
- [ ] Assessed rollback, data-loss risk, and dependencies when dropping objects.
- [ ] Confirmed changelog parameters/schema values match between verification and deployment steps.
- [ ] Retained deployment logs and post-update actual schema verification evidence.

Preconditions checking existing tables, columns, keys, and objects are tools for **explicitly expressing migration assumptions**. Their strength lies in intentionally stopping or handling a changeset when database state is unsuitable. To deploy Liquibase safely across environments, always pair preconditions with changeset identity, DATABASECHANGELOG history, actual metadata/definition checks, rollback testing, and verified CI/CD pipelines.
