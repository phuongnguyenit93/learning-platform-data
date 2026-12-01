# Designing Changelogs for Multiple Database Management Systems

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, chapter **Multiple Databases**, an application may need to deploy the same data model across multiple DBMSs such as PostgreSQL, MySQL/MariaDB, Microsoft SQL Server, or Oracle. The usual goal is to maintain a **consistent schema contract and business behavior**, even though DDL syntax, data types, key generation mechanisms, indexes, transactions, and engine capabilities are not completely identical across DBMSs.

Liquibase helps describe changes using **changelogs** and **changesets**, generates SQL for the connected database, checks conditions using **preconditions**, records history in **DATABASECHANGELOG**, verifies **checksums**, and supports rollback. However, a multi-DBMS changelog does not work automatically just by swapping the JDBC URL. The designer must decide which parts can use common change types, which parts need DBMS-specific branches, and which parts must be written in custom SQL.

The goal of this lesson is to design clearly structured changelogs for multiple DBMSs, choose the **dbms** attribute properly, use portable changes where possible, isolate dialect differences, keep schema outcomes equivalent, and verify every DBMS in CI/CD. This is the foundation for managing traceable schema and data changes across environments.

## 1. What Does “Multiple DBMSs” Mean?

First, distinguish between two situations:

- **Multiple databases on the same DBMS**: for example, development, staging, and production all run PostgreSQL. Most of the changelog can be shared; differences are mainly in data, configuration, permissions, versions, and deployment state.
- **Multiple different DBMSs**: for example, the same application supports PostgreSQL for one customer, SQL Server for another customer, and MySQL for an integration environment. In this case, differences in syntax, data types, features, and database engine behavior must be handled.

This lesson focuses on the second situation. A good design does not necessarily make every DBMS execute the exact same SQL statement. What must stay consistent is the **meaning of the schema**: which tables exist, what types and constraints columns have, how data relationships are structured, and which behaviors the application can rely on.

Example of a shared business contract:

~~~text
Table customer
- id: primary key, NOT NULL, auto-generated value
- email: string up to 320 characters, nullable
- created_at: record creation timestamp
- status: business status, NOT NULL

Table sales_order
- id: primary key
- customer_id: references customer.id
- amount: decimal number with defined precision
~~~

PostgreSQL, MySQL, and SQL Server may represent certain details differently, but the application still needs to understand the same semantics for the columns and relationships.

## 2. Three Multi-DBMS Changelog Design Strategies

There are three main strategies. Real-world projects usually combine all three.

| Strategy | Approach | When Appropriate | Trade-off |
|---|---|---|---|
| **Portable changes** | Use Liquibase abstract change types and data types | Common DDL supported across target DBMSs | Does not cover engine-specific features |
| **DBMS-specific changesets** | Create separate changesets with the **dbms** attribute | Same intent, but different DDL/capabilities | Must test and maintain multiple branches |
| **Dialect-specific SQL** | Use sql/sqlFile or DBMS-specific extensions | Procedures, specialized indexes, JSON, partitioning, custom DDL | Increases DBMS coupling and reduces portability |

A practical rule of thumb:

1. Start with Liquibase common change types if they express the requirement accurately.
2. Only split into DBMS branches when there is a real difference in features or SQL.
3. Keep separate branches producing the **same schema outcome and data contract** if the application must support those DBMSs.
4. Isolate dialect-specific SQL in dedicated changesets/files so reviewers clearly see the scope.
5. Test on every DBMS that is actually supported; do not infer behavior from another DBMS.

Avoid creating DBMS branches merely out of habit or to rename syntax. Every branch increases the test matrix and can cause environments to drift over time.

## 3. Portable Change Types: Letting Liquibase Generate DBMS-Specific SQL

Common change types such as **createTable**, **addColumn**, **addPrimaryKey**, **addForeignKeyConstraint**, **createIndex**, **addNotNullConstraint**, and **dropNotNullConstraint** describe the change intent at a higher level than raw SQL.

Example of a shared table creation:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-001-create-customer"
      author: "platform"
      changes:
        - createTable:
            tableName: customer
            columns:
              - column:
                  name: id
                  type: BIGINT
                  autoIncrement: true
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: email
                  type: VARCHAR(320)
                  constraints:
                    nullable: true
              - column:
                  name: status
                  type: VARCHAR(24)
                  defaultValue: NEW
                  constraints:
                    nullable: false
~~~

This declaration has relatively high portability, but that does not mean every DBMS/version will generate identical DDL or support every attribute in the same way. For instance, **autoIncrement**, defaults, identity columns, string types, and constraint naming may be mapped differently.

Liquibase acts as the generator of SQL tailored to the connected database. Always verify using **update-sql** on each DBMS, then test actual execution. If a change type is unsupported or behaves differently from what is required, create a branch or use custom SQL rather than assuming the engine will resolve all differences automatically.

### 3.1. Abstract vs. Concrete Data Types

Types such as **BIGINT**, **VARCHAR(320)**, **DECIMAL(18,2)**, **DATE**, **TIMESTAMP**, **BOOLEAN**, **CLOB**, or **BLOB** express data meaning. Liquibase and the DBMS can map them to appropriate physical types.

However, consider the following:

- **BOOLEAN**: some DBMSs have a native boolean type; others may use numeric types or different representations.
- **TIMESTAMP**: differences in timezone handling, fractional-second precision, and semantics between timestamp with/without time zone.
- **CLOB/BLOB**: storage mechanisms, size limits, and driver behavior may differ.
- **UUID**: a DBMS may have a native type or store it as a string/binary value.
- **JSON**: PostgreSQL has JSON/JSONB; other DBMSs may support JSON via different types or mechanisms.
- **DECIMAL/NUMERIC**: precision and scale must remain consistent to avoid rounding or overflow.

Do not choose a type just because its name looks similar. Define the **data contract the application requires**, then test reads/writes and compare behavior on the target DBMSs.

### 3.2. Auto-Increment, Identity, and Sequences

Key generation mechanisms differ significantly: identity columns, auto_increment, sequences combined with defaults, or custom mechanisms. Liquibase's **autoIncrement** attribute can express a common intent across multiple DBMSs, but you must check the generated SQL, start value, increment, and compatibility with existing data.

If specific sequence control is needed, use the corresponding sequence change types or a DBMS-specific branch. Do not create a manual sequence alongside an identity/auto-increment column without a clear design, as that can cause key collisions or out-of-sync next values.

## 4. The dbms Attribute on a Changeset

When a changeset applies only to one or a subset of DBMSs, you can use the **dbms** attribute at the changeset level.

Example for PostgreSQL using the JSONB type:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-010-add-customer-metadata-postgresql"
      author: "platform"
      dbms: postgresql
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: metadata
                  type: JSONB
~~~

Example for SQL Server storing JSON in NVARCHAR with separate JSON validation if needed:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-011-add-customer-metadata-mssql"
      author: "platform"
      dbms: mssql
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: metadata
                  type: NVARCHAR(MAX)
~~~

Both changesets express the same application-level goal with different physical types. If the application queries metadata, the repository/DAO layer must also handle the differences between JSONB and NVARCHAR/JSON functions. Keeping the same column name alone does not guarantee an identical database API.

### 4.1. Multiple dbms Values

The dbms attribute can restrict a changeset to multiple DBMSs using Liquibase-supported syntax, such as a comma-separated list of DBMSs. Negation can also be used according to the corresponding version's dbms syntax, though exact interpretation should be verified.

Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-020-create-common-audit"
      author: "platform"
      dbms: postgresql,mysql
      changes:
        - createTable:
            tableName: audit_event
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: event_name
                  type: VARCHAR(120)
                  constraints:
                    nullable: false
~~~

If a DBMS does not match the dbms filter, that changeset is not executed on that DBMS. Verify how Liquibase records/displays non-applicable changesets in your exact version and do not confuse **DBMS mismatch** with **already executed**.

**The DBMS identifier must match the exact name Liquibase recognizes**, such as postgresql, mysql, mariadb, mssql, oracle, db2, or h2 depending on the database implementation/version. Do not guess from product names or JDBC URLs. Confirm the actual DBMS identifier in runtime logs and version documentation.

## 5. Same Goal, Multiple DBMS-Specific Changesets

When a requirement has different implementations, create separate changesets with distinct IDs and clearly scoped branches.

For example, suppose a conditional index is needed on PostgreSQL, while another DBMS lacks the same capability or syntax:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-030-index-customer-active-postgresql"
      author: "platform"
      dbms: postgresql
      changes:
        - sql:
            sql: |
              CREATE INDEX ix_customer_active_email
              ON customer (email)
              WHERE status = 'ACTIVE';

  - changeSet:
      id: "20261119-031-index-customer-active-mysql"
      author: "platform"
      dbms: mysql
      changes:
        - createIndex:
            tableName: customer
            indexName: ix_customer_email
            columns:
              - column:
                  name: email
~~~

Here, the two branches do not create identical physical indexes: PostgreSQL uses a partial index, whereas MySQL uses a standard index in this example. Reviewers must confirm the **performance contract**: are queries adequately supported on both DBMSs, are the storage and write costs of a full index acceptable, and does index naming need to be consistent?

Do not assign the same ID/author to two different dialect changesets in the same file assuming the dbms attribute makes them the same changeset. Changeset identity and history must be designed explicitly. Separate branches should have distinct IDs, names describing the DBMS, and be tested together across the DBMS matrix.

### 5.1. Every DBMS Must Meet the Same Contract

A table may have different index names on PostgreSQL and SQL Server without the application caring about the index name. However, properties such as uniqueness, indexed columns, column order, and query effectiveness can directly affect system behavior.

During review, clearly state:

- What must remain identical across DBMSs?
- What is allowed to differ in implementation?
- Do differences alter data semantics?
- Is a separate data migration required for parity?
- Which queries/checks prove each branch achieves the same goal?

## 6. modifySql: Adjusting Liquibase-Generated SQL per DBMS

Liquibase provides the **modifySql** mechanism to adjust SQL generated from a change type. This is an option when the change structure is shared, yet part of the SQL statement needs transformation for a specific dialect.

Illustrative example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-040-create-customer-index"
      author: "platform"
      changes:
        - createIndex:
            tableName: customer
            indexName: ix_customer_status
            columns:
              - column:
                  name: status
      modifySql:
        - dbms: postgresql
          append:
            value: " USING btree"
~~~

This snippet only illustrates the placement and concept of modifySql; **do not copy it verbatim to execute** without verifying the exact SQL generated by Liquibase and whether the appended clause is valid at that position in the CREATE INDEX syntax of the specific DBMS/version. Some dialects already default to B-tree; appending this clause may be redundant or syntactically invalid depending on the generated SQL.

Common modifySql operations include:

- **append**: add text to the end of the SQL.
- **prepend**: add text to the beginning of the SQL.
- **replace**: replace a specific string.
- **regExpReplace**: replace using a regular expression.
- **dbms**: restrict the SQL modification to the matching DBMS.

Use modifySql when the adjustment is small and easily verified on the generated SQL. If the entire syntax must change or logic diverges substantially, a dbms-specific changeset or custom SQL is usually easier to review.

**modifySql is not a general-purpose SQL translator.** It transforms generated SQL strings; it does not fully understand semantics, constraints, transactions, or dependencies. Incorrect string modifications can produce textually valid SQL that is logically wrong or misplaced.

## 7. Custom SQL and sqlFile per DBMS

Some features do not have suitable portable change types, such as:

- Partial/filtered indexes.
- Functions, procedures, triggers, or packages.
- Partitioning and storage options.
- JSON expression indexes.
- Engine-specific DDL.
- Specific locking behavior or online DDL.

In these cases, you can use **sql** or **sqlFile** inside a changeset scoped by dbms.

Example using custom SQL for PostgreSQL:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-050-create-customer-json-index-postgresql"
      author: "platform"
      dbms: postgresql
      changes:
        - sql:
            sql: |
              CREATE INDEX ix_customer_metadata_type
              ON customer ((metadata ->> 'type'));
      rollback:
        - sql:
            sql: |
              DROP INDEX IF EXISTS ix_customer_metadata_type;
~~~

This example applies only to PostgreSQL because the **->>** operator and expression index syntax are dialect-specific. If another database requires an equivalent index, a separate branch must be designed using supported functionality. The rollback SQL must also be checked for permissions, schema qualification, and IF EXISTS support on the target version.

### 7.1. sqlFile

SQL can be stored in separate files:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-051-create-customer-function-postgresql"
      author: "platform"
      dbms: postgresql
      changes:
        - sqlFile:
            path: sql/postgresql/create_customer_function.sql
            relativeToChangelogFile: true
            splitStatements: false
            stripComments: false
      rollback:
        - sqlFile:
            path: sql/postgresql/drop_customer_function.sql
            relativeToChangelogFile: true
            splitStatements: false
            stripComments: false
~~~

Options such as **splitStatements**, **stripComments**, **endDelimiter**, and the execution method must match the SQL file, especially for functions/procedures containing multiple semicolons. Specific options and executor behavior depend on the DBMS type, driver, and Liquibase version. Test the actual file along with SQL preview; never assume splitStatements=false or true is correct for every script.

### 7.2. Do Not Share One SQL File Across Dialects with Different Syntax

A clear directory layout:

~~~text
db/changelog/
├── db.changelog-master.yaml
├── common/
│   └── customer-table.yaml
└── sql/
    ├── postgresql/
    │   ├── create_customer_function.sql
    │   └── drop_customer_function.sql
    ├── mssql/
    │   ├── create_customer_function.sql
    │   └── drop_customer_function.sql
    └── mysql/
        ├── create_customer_trigger.sql
        └── drop_customer_trigger.sql
~~~

An SQL file written for PostgreSQL should not be referenced by a changeset running on SQL Server. Assign the dbms filter to the changeset and organize SQL files by dialect to prevent confusion.

## 8. Preconditions: Guarding Conditions by DBMS and Schema

**dbms** at the changeset level restricts which platforms are eligible to run the changeset. A **dbms precondition** checks the database condition inside the precondition tree. Both serve different configuration roles and must be used with proper syntax.

Precondition example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-060-add-postgresql-feature"
      author: "platform"
      preConditions:
        - onFail: HALT
        - dbms:
            type: postgresql
      changes:
        - sql:
            sql: |
              CREATE INDEX ix_customer_status
              ON customer (status);
~~~

A precondition can halt execution if the DBMS does not match the checked condition. However, when a changeset can only run on PostgreSQL, the changeset-level **dbms attribute** usually expresses scope intent more directly and is easier to review. Avoid using a precondition alone to hide a changeset containing non-portable SQL without clear explanation.

It can be combined with other preconditions:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-061-add-customer-region-postgresql"
      author: "platform"
      dbms: postgresql
      preConditions:
        - onFail: HALT
        - tableExists:
            tableName: customer
        - not:
            columnExists:
              tableName: customer
              columnName: region
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: region
                  type: VARCHAR(40)
~~~

This example checks that the table exists and the column does not yet exist before adding it. Preconditions do not replace cross-DBMS schema verification; they only evaluate the explicitly declared conditions. If using **MARK_RAN**, ensure the target state already exists and has been verified; otherwise, history may record the changeset while the schema remains incomplete.

## 9. Separating Common and DBMS-Specific Changelogs

As a project grows, keeping every changeset in a single file becomes hard to review. You can separate files by responsibility:

~~~text
db/changelog/
├── db.changelog-master.yaml
├── common/
│   ├── 001-create-customer.yaml
│   ├── 002-create-sales-order.yaml
│   └── 003-add-customer-status.yaml
└── dbms/
    ├── postgresql/
    │   ├── 101-customer-json-index.yaml
    │   └── 102-customer-function.yaml
    ├── mssql/
    │   ├── 201-customer-json-index.yaml
    │   └── 202-customer-function.yaml
    └── mysql/
        └── 301-customer-trigger.yaml
~~~

The master changelog can include both common and dialect files:

~~~yaml
databaseChangeLog:
  - include:
      file: common/001-create-customer.yaml
      relativeToChangelogFile: true
  - include:
      file: common/002-create-sales-order.yaml
      relativeToChangelogFile: true
  - include:
      file: common/003-add-customer-status.yaml
      relativeToChangelogFile: true
  - include:
      file: dbms/postgresql/101-customer-json-index.yaml
      relativeToChangelogFile: true
  - include:
      file: dbms/mssql/201-customer-json-index.yaml
      relativeToChangelogFile: true
  - include:
      file: dbms/mysql/301-customer-trigger.yaml
      relativeToChangelogFile: true
~~~

In this example, each DBMS file must contain changesets with the appropriate **dbms** attribute. Including a file does not restrict the DBMS on its own; without a filter, changesets inside can still be evaluated by the parser. Do not assume that naming a directory **postgresql** automatically causes Liquibase to run that file only on PostgreSQL.

Another option is using includeAll per dialect directory, though file ordering and inclusion behavior must be controlled according to version, naming conventions, and configuration. For critical migrations, explicit includes are usually easier to review for ordering.

### 9.1. Changeset Identity Considerations When Splitting Files

The filename is part of changeset identity. Moving files after deployment can cause Liquibase to treat an existing changeset as a new change unless **logicalFilePath** is managed intentionally. Therefore:

- Choose the directory structure before releasing the baseline.
- Keep file paths stable.
- If a move is unavoidable, plan to preserve logical paths and test against a copy of a database with existing history.
- Do not arbitrarily rename IDs/authors/filenames just to "clean up" the repository after deployment.

## 10. Differences in Foreign Keys, Indexes, and Constraints

Common constraint change types can be shared, but DBMS capabilities and behavior still require verification.

### 10.1. Foreign Keys

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-070-fk-sales-order-customer"
      author: "platform"
      changes:
        - addForeignKeyConstraint:
            baseTableName: sales_order
            baseColumnNames: customer_id
            referencedTableName: customer
            referencedColumnNames: id
            constraintName: fk_sales_order_customer
            onDelete: RESTRICT
~~~

DBMSs may use different keywords or semantics for delete/update actions. **RESTRICT**, **NO ACTION**, **CASCADE**, and **SET NULL** should not be treated as interchangeable labels across every engine. Confirm actual behavior under real transactions and data.

### 10.2. Indexes

Standard indexes can use **createIndex**, whereas features like partial/filtered indexes, included columns, expression indexes, operator classes, clustering, or online/concurrent builds can be DBMS-specific.

Do not create an index with "the same name" and assume equivalence. Verify columns, ordering, uniqueness, predicates, expressions, and query impact.

### 10.3. Constraint Names

Some DBMSs auto-generate constraint names if unspecified; naming rules and length limits vary. Assign clear, stable names where the change type supports it, while ensuring they stay within the length limits of all target DBMSs.

Constraint names also matter for rollback: dropping a constraint usually requires the exact constraint name and table. If snapshots from legacy databases have different auto-generated names across environments, standardize them in a controlled manner or document the differences rather than assuming identical names.

## 11. Data and Default Expressions Can Differ by DBMS

Multi-DBMS schemas are not just about DDL. Expressions such as **CURRENT_TIMESTAMP**, sequences, UUID generators, JSON extraction, or string functions can have different syntax/semantics.

For example, a timestamp default:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-080-event-created-at-postgresql"
      author: "platform"
      dbms: postgresql
      changes:
        - addDefaultValue:
            tableName: event_log
            columnName: created_at
            columnDataType: TIMESTAMP WITH TIME ZONE
            defaultValueComputed: CURRENT_TIMESTAMP
~~~

This is a PostgreSQL example; the timestamp type and expression must be checked against the application's data contract. Other DBMSs may require a different type or expression. Do not assume that functions with the same name share identical timezone behavior, precision, and evaluation timing.

For UUIDs, you can use native types and DBMS-specific generator functions, or let the application generate UUIDs. Choose a consistent strategy: if the database generates keys, every target DBMS needs an equivalent mechanism; if the application generates keys, migrations must create suitable column types to store the values.

Reference data must also follow shared rules. Avoid letting each DBMS end up with different status codes due to improperly branched seed-data changesets.

## 12. Transactions and DDL: No Universal Assumption Across Engines

Liquibase typically runs a changeset inside a transaction when the database supports it. However, transactional DDL and implicit commits vary across DBMSs. This affects several areas:

- If a changeset contains multiple DDL statements and fails partway through, the resulting state can differ across engines.
- Rollback may not undo DDL that was implicitly committed.
- Locks from ALTER TABLE/CREATE INDEX can cause service disruption.
- Online/concurrent index builds may have special rules and cannot run inside a normal transaction.
- An SQL procedure or trigger may require a special delimiter/executor.

Do not bundle multiple high-risk changes into a single changeset just to make them "atomic". Understand whether the DBMS supports transactions for that DDL type. When steps must be separated, create single-purpose changesets with appropriate preconditions and recovery plans.

The **runInTransaction** attribute controls whether Liquibase attempts to run the changeset inside a transaction when supported. Disabling transactions is not a universal fix for multi-DBMS DDL; you must know exactly why it is disabled and how to recover if a statement fails mid-way.

## 13. Multi-DBMS Rollbacks Must Be Tested per Branch

The same schema goal can have different rollback mechanisms. For example:

- PostgreSQL creates a partial index; rollback must drop the exact index/schema.
- SQL Server creates a filtered index or named constraint.
- Oracle uses sequences/defaults in its own way.
- MySQL creates a trigger with a dedicated body and delimiter.

If each DBMS uses a separate changeset, the corresponding rollback must also live in that branch or be declared via a supported change type.

Custom SQL example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: "20261119-090-create-pg-index"
      author: "platform"
      dbms: postgresql
      changes:
        - sql:
            sql: |
              CREATE INDEX ix_customer_active
              ON customer (email)
              WHERE status = 'ACTIVE';
      rollback:
        - sql:
            sql: DROP INDEX IF EXISTS ix_customer_active;

  - changeSet:
      id: "20261119-091-create-mysql-index"
      author: "platform"
      dbms: mysql
      changes:
        - createIndex:
            tableName: customer
            indexName: ix_customer_email
            columns:
              - column:
                  name: email
      rollback:
        - dropIndex:
            tableName: customer
            indexName: ix_customer_email
~~~

This example shows separate rollbacks per DBMS. Object names, schema qualification, and IF EXISTS syntax must be verified against the actual version. You cannot assume that one branch's rollback works for another branch.

**A successful DDL rollback does not necessarily restore data.** If a changeset transforms data, drops a column, or modifies defaults, evaluate data recovery separately. For multi-DBMS migrations, testing rollback on every engine and version is mandatory if the organization commits to supporting rollback.

## 14. Preconditions and dbms Do Not Replace Each Other

The two mechanisms are often used together but serve different purposes:

| Mechanism | Purpose | Example |
|---|---|---|
| **dbms on changeset** | Specify which DBMSs the changeset applies to | JSONB SQL runs only on PostgreSQL |
| **precondition dbms** | Verify the connected database is the expected DBMS | HALT if environment is not PostgreSQL |
| **tableExists/columnExists** | Check that required objects exist | Block addColumn if the table is missing |
| **sqlCheck** | Check a condition via SQL | Add NOT NULL only when no NULL rows remain |

If a changeset contains PostgreSQL SQL, attach dbms=postgresql to make its scope explicit. A dbms precondition can add a protective check, but do not rely on it alone when the changeset might be evaluated in another runtime.

Be careful with **onFail: MARK_RAN**. If the DBMS does not match or the object is in the wrong state and the changeset is marked as ran, history will no longer reflect the actual schema. For conditions required for a safe migration, **HALT** is usually more appropriate.

## 15. CI/CD Configuration with a DBMS Matrix

If an application supports PostgreSQL, MySQL, and SQL Server, the pipeline should run validation/tests against all three rather than relying on a single representative database.

Conceptual matrix example:

| Job | DBMS | Goal |
|---|---|---|
| liquibase-postgresql | Target PostgreSQL version | Validate, update-sql, update, rollback test |
| liquibase-mysql | Target MySQL version | Verify type mapping, DDL, FK, and indexes |
| liquibase-mssql | Target SQL Server version | Verify identity, constraints, indexes, and custom SQL |
| schema-contract | All | Compare schema invariants and run application tests |

A pipeline can execute:

1. Check out the changelog from the same commit/artifact.
2. Provision test databases matching the target DBMS/version.
3. Run **validate** using the exact Liquibase runtime.
4. Inspect **update-sql** for each DBMS.
5. Run **update** on a clean database.
6. Inspect schema/catalogs, constraints, indexes, and data behavior.
7. Run application tests or repository integration tests against each DBMS.
8. Test rollback if required for release.
9. Archive logs, generated SQL, Liquibase/driver/DBMS versions, and results.

A hypothetical pipeline workflow example:

~~~text
matrix:
  database:
    - postgresql
    - mysql
    - mssql

for each database:
    provision database
    configure JDBC URL and driver
    liquibase validate
    liquibase update-sql
    liquibase update
    verify schema contract
    run integration tests
    test rollback on disposable database
~~~

This is a workflow outline, not complete YAML syntax for any specific CI platform. It must be adapted into configuration suitable for GitHub Actions, GitLab CI, Jenkins, or your organization's CI system.

### 15.1. Using Database Containers for Testing

Containers/test services matching each DBMS can be used, provided you use **versions close to the deployment environment**. H2 or another in-memory/mock database may be convenient for unit tests, but it does not replace real DDL testing on PostgreSQL/MySQL/SQL Server.

Running the entire matrix on every commit may not be necessary if the cost is too high, but all DBMS branches must pass mandatory quality gates before release. Fast smoke tests can run per commit while full matrix tests run on a schedule or before release.

## 16. Spring Boot Integration When Supporting Multiple DBMSs

Spring Boot typically configures Liquibase via DataSource and changelog properties:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
~~~

When the same application artifact is deployed against different DBMSs, ensure:

- The appropriate JDBC driver for each DBMS is packaged or provided at runtime.
- DataSource connects to the intended database and schema.
- The Liquibase version supports all used change types and changelog syntax.
- The master changelog includes all required common and DBMS-specific branches.
- Incompatible changes are guarded using dbms/preconditions.
- Context/label configurations do not unintentionally produce different changeset sets across environments.

Do not rely on Spring profile names like **postgres** or **mysql** to make Liquibase automatically infer branches without explicit configuration. Liquibase detects the DBMS from the database connection/runtime; application profiles only take effect when deliberately mapped into configuration.

If multiple application instances start concurrently, Liquibase's locking mechanism coordinates updates, but it does not resolve schema drift or incompatible SQL. A dedicated migration job in the deployment pipeline can provide better control when running a changelog across each DBMS.

## 17. Controlling DBMS Version Differences

Different versions of the same DBMS can also support different features. For example, a newer version may support JSON functions, online DDL, or data types unavailable in an older version.

Do not simply set **dbms: postgresql** and assume all PostgreSQL versions are identical. You may need to:

- Define the minimum supported DBMS version.
- Verify server versions in the pipeline/preconditions or deployment system.
- Split changeset branches when version differences genuinely require it.
- Choose syntax compatible with the lowest version in the support range.
- Plan database upgrades separately if a new feature is mandatory.

A changelog may succeed on a newer version of DBMS A and fail on an older version. Document an **actual compatibility matrix** instead of relying on generic product names.

## 18. Checksums, History, and Modifying DBMS Branches

Liquibase tracks changesets in **DATABASECHANGELOG** by ID, author, and filename/logicalFilePath. Already-deployed changesets should not be modified arbitrarily.

Common pitfalls in multi-DBMS changelogs:

- Inserting a new DBMS branch before already-released changesets, altering execution order or identity.
- Renaming DBMS-specific files, changing the recorded filename.
- Editing SQL inside an already-executed changeset to add support for another DBMS.
- Reusing the same ID/author for different changes in different files.
- Changing the dbms filter of an already-executed changeset and expecting history to reconcile automatically across environments.
- Running **clear-checksums** to bypass mismatches without investigation.

The standard approach is to **keep deployed changesets intact and append new changesets**. If a DBMS is discovered to be missing a change because an older branch did not apply, add a supplemental changeset for that DBMS with a new ID, explicit conditions, and final schema verification. Never rewrite history to pretend every DBMS executed the exact same migration.

With dbms-specific changesets, each DBMS may have a different set of applied changesets while still satisfying the same schema contract. Therefore, do not compare just row counts in DATABASECHANGELOG across DBMSs; compare **actual database objects and invariants**.

## 19. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Changelog runs on PostgreSQL but fails on MySQL | Dialect-specific SQL/data type not branched | Use portable change types or dbms-specific changesets |
| Changeset does not run on a DBMS | dbms filter does not match recognized DBMS name | Verify runtime DBMS identifier and dbms value |
| Two DBMSs have different schemas | Branch missing a change, MARK_RAN precondition, or divergent dialect logic | Compare schema contracts and history per environment |
| SQL preview differs from expectation | Liquibase mapping/modifySql/dialect generates different statement | Review generated SQL on the exact DBMS/version |
| Passes on H2 but fails in production | H2 does not fully emulate production dialect/DDL | Test on real DBMS or matching container version |
| Indexes/constraints have different names | Naming rules or DBMS identifier length limits | Specify explicit names and inspect catalog metadata |
| Timestamp default has wrong timezone | Timestamp/function semantics differ | Standardize timezone contract and test per engine |
| SQL procedure split incorrectly | Incorrect splitStatements/delimiter settings | Use sqlFile and configure executor/delimiter properly |
| Rollback fails on one DBMS | Reverse SQL or transaction/DDL semantics differ | Write DBMS-specific rollback and test per engine |
| Checksum mismatch after adding branch | Edited an executed changeset or renamed file | Preserve history, add a new changeset |
| Changelog has excessive conditions | Branching design lacks conventions | Separate common/dialect files and document invariants |
| Same artifact hits wrong DB | Wrong JDBC URL/driver or profile configuration | Log detected DBMS/version, verify secrets/config |

## 20. Hands-On Exercise: One Schema Running on PostgreSQL and MySQL

**Problem:** A customer management application supports both PostgreSQL and MySQL. You need a customer table with an auto-generated ID, email, status, created_at, and an index supporting active-customer queries.

### Step 1 — Define the Shared Contract

Explicitly document:

- id is the primary key, auto-generated, NOT NULL.
- email is a string with an agreed maximum length.
- status is a status string, NOT NULL, with a business default if appropriate.
- created_at represents creation time with a clear timezone convention.
- Queries filtering by status must achieve acceptable performance.

### Step 2 — Use Portable Change Types for the Table

Use **createTable** and appropriate abstract data types. Inspect update-sql on both PostgreSQL and MySQL to compare identity, default, timestamp, and column types.

### Step 3 — Design the Index

If PostgreSQL uses a partial index while MySQL uses a standard index, create two separate dbms-specific changesets. Confirm target queries produce acceptable execution plans on both engines.

### Step 4 — Test the Migration

- Provision a PostgreSQL database matching the target version.
- Provision a MySQL database matching the target version.
- Run validate/update-sql/update on each DB.
- Inspect schema, indexes, defaults, nullability, and primary keys.
- Run the same integration test suite through the repository/service layer on both DBMSs.

### Step 5 — Verify Data and Rollback

- Insert a customer without specifying status if a default is expected.
- Test valid/invalid status values according to application validation.
- Verify timestamps and timezones.
- Test rolling back the index and table on a disposable database.
- Compare schema results after rollback.

### Step 6 — Record the Compatibility Matrix

Document the Liquibase version, DBMS, driver, features, and outcomes. If a DBMS requires a separate branch or is not yet supported, state the limitation explicitly rather than claiming a generic “portable changelog”.

## 21. Multi-DBMS Changelog Review Checklist

Before merging or releasing:

- Have the genuinely supported DBMSs and server versions been identified?
- Have the shared schema contract, data types, timezone, identity, and default semantics been defined?
- Were portable change types prioritized where appropriate?
- Do changesets containing dialect-specific SQL have explicit dbms filters?
- Do DBMS identifiers match the values recognized by Liquibase?
- Do separate branches have distinct IDs and achieve the same schema invariants?
- Is modifySql used only for small transformations where before/after SQL can be verified?
- Does sqlFile have appropriate delimiter/splitStatements/executor settings?
- Are preconditions used properly and without MARK_RAN hiding missing schema objects?
- Does the master changelog include the right files with stable ordering?
- Are logicalFilePath/filename and changeset identities kept stable?
- Has SQL preview been reviewed on each DBMS/version?
- Have migration and rollback been tested on every target DBMS?
- Have transactions, locks, indexes, constraints, and engine-specific DDL been checked?
- Does CI/CD include a verification matrix covering all supported DBMSs?
- Does the Spring Boot runtime have the right driver, datasource, and Liquibase version?
- Are DATABASECHANGELOG and checksums verified without altering old history?
- Is there clear documentation for unsupported DBMSs/versions or dialect-only features?

**Conclusion:** Designing changelogs for multiple DBMSs begins with **a shared schema contract**, followed by choosing the right level of abstraction. Use portable change types for common structures, scope changesets with **dbms** when dialect differences are needed, and use custom SQL/modifySql only with clear justification. Every branch must be tested on its target DBMS/version, satisfy the same data invariants, and include an appropriate rollback. Combining a stable changelog structure with a CI/CD matrix, preconditions, checksums, and DATABASECHANGELOG verification enables Liquibase to manage multiple databases traceably while keeping application behavior consistent.
