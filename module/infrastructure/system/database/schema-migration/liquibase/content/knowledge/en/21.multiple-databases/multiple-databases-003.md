# Managing Different Data Types, Default Functions, and Object Names Across DBMSs

## 1. Why Can One Changelog Produce Different Schemas?

In the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module, learners manage schema and data changes with Liquibase via changelogs, changesets, preconditions, checksums, and deployment history; while practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. When a product supports multiple database management systems (DBMSs), the team must handle three common areas of divergence:

1. **Data types:** the same business meaning can be represented with different types or limits—for example, booleans, UUIDs, JSON, dates/times, exact decimals, and binary data.
2. **Default functions/expressions:** the same requirement “get current timestamp” might use `CURRENT_TIMESTAMP`, `NOW()`, `GETDATE()`, or `SYSTIMESTAMP`, with differing semantics and return types.
3. **Object names:** casing rules, quoted identifiers, name length limits, schemas/catalogs, reserved keywords, and constraint/index naming conventions are not identical.

Liquibase provides abstract change types and data types to reduce DBMS coupling. When insufficient, you can branch changesets with the `dbms` attribute, use `modifySql`, or write engine-specific SQL. **The goal is not to force identical DDL across every DBMS; the goal is to preserve identical business semantics and control differences explicitly.**

After this lesson, you should be able to:

- Choose generic Liquibase types when target DBMSs have compatible mappings.
- Recognize when DBMS-specific types or DDL are needed.
- Use `defaultValueComputed` for SQL default expressions and distinguish it from literal values.
- Manage schema, table, column, sequence, index, and constraint names consistently across DBMSs.
- Structure a multi-DBMS changelog that can be validated, previewed as SQL, tested via execution, rolled back, and released through CI/CD.

## 2. Start from the Data Contract, Not from Syntax

### 2.1. Define Business Semantics

Before choosing a datatype, lock down these invariants:

| Property | Question to Finalize | Example Decision |
|---|---|---|
| Identifier | Are arithmetic operations needed? Keep leading zeros? | External codes are strings; internal keys are numbers/UUIDs |
| Monetary amount | How many decimal digits of precision? Allow negatives? | Exact decimal, 2 or 4 fractional digits |
| Status flag | Strictly two states or also unknown? | Boolean or controlled status codes |
| JSON | Text storage only or structural querying/indexing? | JSON text or native JSON type |
| Timestamp | Calendar date, UTC instant, or local wall time? | Instants stored in UTC, or business dates without time |
| Default value | Applied when omitting the column or when source data is NULL? | Schema default, backfill, and NULL policy kept separate |
| Object names | Special casing or quoting required? | Lowercase ASCII names, avoiding reserved keywords |

A column mapped to different physical types can still fulfill the same contract, provided you verify precision, timezone, nullability, collation, length limits, and comparison behavior. If the business contract is unclear, a “portable” type will not rescue a flawed design.

### 2.2. Three Layers of Choice in Liquibase

| Layer | Approach | When to Use |
|---|---|---|
| Generic | Use DBMS-independent `type` and change types such as `addColumn`, `addDefaultValue`, `createIndex` | Types/DDL have compatible mappings across target DBMSs |
| Branched | Multiple changesets sharing one goal, each with its own `dbms` | Different datatypes, default expressions, or syntax required |
| Native SQL | `sql`, `sqlFile`, formatted SQL, or `modifySql` per DBMS | Generic change types cannot express required features/DDL |

Prefer the generic layer when semantics are preserved. When branching is necessary, keep branches small, easy to compare, and aligned on the same business goal. Never build a monolithic changelog packed with hard-to-verify conditional expressions.

## 3. Generic Data Types and DBMS Mappings

### 3.1. Liquibase's `type` Is Not Necessarily the Final Physical Type Name

~~~yaml
databaseChangeLog:
  - changeSet:
      id: customer-add-profile-fields
      author: database-team
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: external_id
                  type: VARCHAR(80)
              - column:
                  name: credit_limit
                  type: DECIMAL(19,4)
              - column:
                  name: created_at
                  type: TIMESTAMP
~~~

`VARCHAR`, `DECIMAL`, and `TIMESTAMP` are standard SQL types that Liquibase can pass to its SQL generator. Generated type names or syntax may be adjusted per DBMS. An engine might represent temporal types under a different name or apply distinct precision rules.

**This does not mean every generic type is uniformly supported on every DBMS.** Native types such as `JSONB`, `NVARCHAR2`, `DATETIME2`, `BYTEA`, `UNIQUEIDENTIFIER`, or `NUMBER` may require custom handling. Run `update-sql` on the exact DBMS/version and test actual migrations on the corresponding database.

### 3.2. Data Type Reference Guide

| Meaning | PostgreSQL | MySQL / InnoDB | SQL Server | Oracle |
|---|---|---|---|---|
| Variable-length string | `VARCHAR(n)` / `TEXT` | `VARCHAR(n)` / `TEXT` | `VARCHAR(n)` / `NVARCHAR(n)` | `VARCHAR2(n)` / `CLOB` |
| Exact numeric | `NUMERIC(p,s)` | `DECIMAL(p,s)` | `DECIMAL(p,s)` | `NUMBER(p,s)` |
| Boolean | `BOOLEAN` | `BOOLEAN` is an alias for a small integer type in MySQL | Commonly `BIT` | Pre-Oracle 23c typically modeled with `NUMBER(1)` or `CHAR(1)`; Oracle 23c+ has SQL `BOOLEAN` |
| Date | `DATE` | `DATE` | `DATE` | `DATE` |
| Timestamp | `TIMESTAMP` / `TIMESTAMPTZ` | `DATETIME` / `TIMESTAMP` | `DATETIME2` / `DATETIMEOFFSET` | `TIMESTAMP` / `TIMESTAMP WITH TIME ZONE` |
| UUID/GUID | `UUID` | Commonly `CHAR(36)` or `BINARY(16)` | `UNIQUEIDENTIFIER` | Can use `RAW(16)` |
| JSON | `JSON` / `JSONB` | `JSON` | Typically stored in `NVARCHAR` with JSON functions | Support depends on version, column type, and configuration |
| Binary data | `BYTEA` | `BLOB` | `VARBINARY` / `VARBINARY(MAX)` | `RAW` / `BLOB` |

This table is only a guide. Length limits, encoding, timezones, indexability, operators, and conversion behavior also depend on version/edition, configuration, and driver. Never treat this table as an automated schema translator.

### 3.3. Booleans and Three-Valued Logic

PostgreSQL has a native `BOOLEAN` type; MySQL accepts `BOOLEAN` as an alias for a tiny integer type in many contexts; SQL Server commonly uses `BIT`. For Oracle, versions prior to 23c typically model boolean flags with `NUMBER(1)` or `CHAR(1)`; Oracle 23c and later support SQL `BOOLEAN`. When supporting multiple Oracle versions, pick an appropriate branch or a verified common type. If the business domain has strictly two states, define the representation and constraint:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: customer-add-active-flag
      author: database-team
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: active
                  type: BOOLEAN
                  defaultValueBoolean: true
                  constraints:
                    nullable: false
~~~

This snippet fits when `BOOLEAN` and its default are supported by the generator for the target DBMS. If a branch requires `BIT` or `NUMBER(1)`, use a `dbms` branch. Remember that `NULL` introduces a third state in SQL logic; `NOT NULL` is right only when “unknown” is not a valid business state.

When using `NUMBER(1)` or `CHAR(1)` in Oracle, you may need `CHECK (active IN (0,1))` or `CHECK (active IN ('Y','N'))`. The column type alone does not guarantee only two values.

### 3.4. UUID/GUID and Compatibility

A UUID is a 128-bit identifier; storage representations can vary:

- PostgreSQL has a native `UUID` type.
- SQL Server has `UNIQUEIDENTIFIER`.
- MySQL commonly stores text `CHAR(36)` or binary `BINARY(16)`.
- Oracle can use `RAW(16)` or text representations depending on design.

If using text, standardize format, case, hyphens, and collation. If using binary, define byte ordering and consistent encode/decode logic across applications, drivers, and external systems. Never just change `type` and assume all applications serialize UUIDs identically.

Example of DBMS-specific branches:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: customer-add-uuid-postgresql
      author: database-team
      dbms: postgresql
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: public_id
                  type: UUID

  - changeSet:
      id: customer-add-uuid-mysql
      author: database-team
      dbms: mysql
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: public_id
                  type: BINARY(16)

  - changeSet:
      id: customer-add-uuid-mssql
      author: database-team
      dbms: mssql
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: public_id
                  type: UNIQUEIDENTIFIER
~~~

This example illustrates schema branches with different physical types; before using it in production, add rollbacks, verify version/driver behavior, and align how the application reads/writes UUIDs on each DBMS. Oracle is omitted here because the team must first finalize `RAW(16)` vs. text representation under its own contract.

### 3.5. JSON and Feature-Specific Data Types

`JSON` and `JSONB` in PostgreSQL are not fully equivalent: JSONB stores decomposed binary data and supports operators/indexes unavailable for plain JSON text. MySQL has its own JSON type. SQL Server provides JSON functions while typically storing text in string columns. Oracle JSON support varies by version and chosen column type.

If the application merely stores and returns payloads, a string type may suffice. If you need field-level queries, structural validation, path indexes, or JSON constraints, design per DBMS and test queries explicitly. Never swap JSONB for VARCHAR without auditing the features the application relies on.

## 4. Default Functions: Literals vs. SQL Expressions

### 4.1. `defaultValue` vs. `defaultValueComputed`

Liquibase distinguishes:

- `defaultValue`: a literal value used as default, such as the string `PENDING`.
- `defaultValueNumeric`: numeric literal.
- `defaultValueBoolean`: boolean literal.
- `defaultValueDate`: literal date/time value following Liquibase rules.
- `defaultValueComputed`: an SQL expression evaluated by the database when applying the default.

Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: order-add-created-at
      author: database-team
      changes:
        - addColumn:
            tableName: purchase_order
            columns:
              - column:
                  name: created_at
                  type: TIMESTAMP
                  defaultValueComputed: CURRENT_TIMESTAMP
~~~

`CURRENT_TIMESTAMP` is an SQL expression, not a literal string to store verbatim. If you write `defaultValue: CURRENT_TIMESTAMP`, the database might store the literal string or Liquibase may quote it as text rather than executing the function as intended. Use the right attribute for the intended semantics.

### 4.2. Common Temporal Functions

| Intent | PostgreSQL | MySQL | SQL Server | Oracle |
|---|---|---|---|---|
| Current timestamp | `CURRENT_TIMESTAMP` or `now()` | `CURRENT_TIMESTAMP` / `NOW()` | `CURRENT_TIMESTAMP` / `GETDATE()` | `CURRENT_TIMESTAMP` / `SYSTIMESTAMP` |
| Current date | `CURRENT_DATE` | `CURRENT_DATE` | Typically `CAST(GETDATE() AS date)` | `CURRENT_DATE` or `TRUNC(SYSDATE)` depending on semantics |
| System timestamp | `clock_timestamp()` differs from `now()` in evaluation time | `CURRENT_TIMESTAMP` per session/time zone | `SYSDATETIME()` / `SYSUTCDATETIME()` | `SYSTIMESTAMP` / `SYSDATE` |

These expressions are not completely interchangeable. For instance, PostgreSQL `now()`/`CURRENT_TIMESTAMP` reflects transaction start time, whereas `clock_timestamp()` returns the actual wall-clock time at invocation. SQL Server `GETDATE()` returns `datetime` in the instance's system time zone, while `SYSUTCDATETIME()` returns UTC with higher precision. Oracle `SYSDATE` and `SYSTIMESTAMP` also differ in return type and timezone information.

Hence, a requirement to “store current time” must be made concrete: UTC or local time; transaction start or invocation instant; whether offset/time zone is preserved; millisecond/microsecond/nanosecond precision; and whether the default applies only when an insert omits the column.

### 4.3. Literals, Computed Defaults, and Backfills Are Three Separate Operations

~~~yaml
databaseChangeLog:
  - changeSet:
      id: order-add-created-at
      author: database-team
      changes:
        - addColumn:
            tableName: purchase_order
            columns:
              - column:
                  name: created_at
                  type: TIMESTAMP
                  defaultValueComputed: CURRENT_TIMESTAMP
~~~

This defines a column default for future inserts under DBMS rules. It does not automatically decide what timestamp existing rows should receive. If a backfill is needed, create a separate data change with agreed semantics—for example, deriving creation time from another historical column or recording a migration milestone. Never assume CURRENT_TIMESTAMP is an accurate creation timestamp for all legacy records.

Normally, a default applies when an `INSERT` omits the column or explicitly specifies `DEFAULT`; it does not automatically override an explicit `NULL` sent by the application. If NULL values must become a concrete value, handle it via backfill/validation or application logic.

## 5. Declaring DBMS-Specific Default Functions

### 5.1. Multiple Changesets with `dbms`

When DBMSs need different functions or return types, use separate changesets:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: order-default-created-at-postgresql
      author: database-team
      dbms: postgresql
      changes:
        - addDefaultValue:
            tableName: purchase_order
            columnName: created_at
            columnDataType: TIMESTAMP
            defaultValueComputed: CURRENT_TIMESTAMP
      rollback:
        - dropDefaultValue:
            tableName: purchase_order
            columnName: created_at
            columnDataType: TIMESTAMP

  - changeSet:
      id: order-default-created-at-mssql
      author: database-team
      dbms: mssql
      changes:
        - addDefaultValue:
            tableName: purchase_order
            columnName: created_at
            columnDataType: DATETIME2
            defaultValueComputed: SYSUTCDATETIME()
      rollback:
        - dropDefaultValue:
            tableName: purchase_order
            columnName: created_at
            columnDataType: DATETIME2
~~~

This example illustrates the concept; the column must exist beforehand, and datatypes and expressions must be verified against your DBMS/Liquibase version. In SQL Server, defaults are typically managed as named default constraints; when dropping them, identifying the constraint may require an explicit name or metadata lookup depending on Liquibase version support. Do not treat the snippet above as a pre-tested portable script.

### 5.2. `modifySql` When Generated SQL Needs Adjustment

`modifySql` applies transformations to Liquibase-generated SQL per DBMS, such as appending a clause or tweaking syntax. Use it when a small adjustment suffices and has been verified on actual output. Avoid broad string replacements across all SQL that could inadvertently alter literals, object names, or unrelated statements.

Placement example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: create-audit-table
      author: database-team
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
      modifySql:
        - append:
            value: " ENGINE=InnoDB"
            dbms: mysql
~~~

This appends an engine option to table creation DDL on MySQL. Inspect the final SQL because engine syntax, default storage engines, and server capabilities vary by version/configuration. If the DBMS already defaults to the desired engine or a change type offers a cleaner option, skip `modifySql`.

### 5.3. When to Use Native SQL?

If a default expression requires a dialect-specific function or DDL unsupported by change types, create DBMS branches:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: add-order-default-postgresql
      author: database-team
      dbms: postgresql
      changes:
        - sql:
            sql: >
              ALTER TABLE purchase_order
              ALTER COLUMN created_at
              SET DEFAULT clock_timestamp()
      rollback:
        - sql:
            sql: >
              ALTER TABLE purchase_order
              ALTER COLUMN created_at DROP DEFAULT

  - changeSet:
      id: add-order-default-mysql
      author: database-team
      dbms: mysql
      changes:
        - sql:
            sql: >
              ALTER TABLE purchase_order
              ALTER COLUMN created_at SET DEFAULT CURRENT_TIMESTAMP
      rollback:
        - sql:
            sql: >
              ALTER TABLE purchase_order
              ALTER COLUMN created_at DROP DEFAULT
~~~

Native SQL statements must be tested on the exact DBMS version; MySQL imposes version- and datatype-dependent limits on default expressions. PostgreSQL and MySQL do not share identical ALTER COLUMN syntax. Never combine these two branches into one changeset without a `dbms` filter.

## 6. Object Names: Schema, Catalog, and Resolution Rules

### 6.1. Logical Names in Changelogs

Liquibase uses attributes such as `catalogName`, `schemaName`, `tableName`, `columnName`, `indexName`, `constraintName`, `sequenceName`, and object names per change type. When supporting multiple DBMSs, standardize logical naming conventions:

- Use readable ASCII names and avoid reserved keywords.
- Prefer lowercase with underscores unless a specific reason dictates otherwise.
- Avoid distinguishing names solely by letter case.
- Explicitly name constraints/indexes instead of relying on DBMS auto-generated names.
- Keep names shorter than the length limit of the oldest supported DBMS in your matrix.
- Separate application schema ownership from the Liquibase metadata schema.

Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: create-order-index
      author: database-team
      changes:
        - createIndex:
            indexName: idx_purchase_order_tenant_created
            schemaName: app
            tableName: purchase_order
            columns:
              - column:
                  name: tenant_id
              - column:
                  name: created_at
~~~

`app.purchase_order` resides in the application schema. Metadata tables `DATABASECHANGELOG`/`DATABASECHANGELOGLOCK` may live in a separate schema per Liquibase configuration; do not confuse the metadata schema with the application schema.

### 6.2. `defaultSchemaName` and `liquibaseSchemaName`

These two settings serve distinct purposes:

- `defaultSchemaName`: default schema Liquibase uses to resolve objects when a changeset omits an explicit schema.
- `liquibaseSchemaName`: schema holding Liquibase state-tracking tables such as `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK`.

Omitting these two values in a multi-schema environment can cause the same changelog to create tables in the wrong schema or fail to locate metadata tables. Define them explicitly in environment configuration or specify schemas on critical objects.

`catalogName` typically maps to catalog/database concepts in DBMSs like SQL Server/MySQL, whereas `schemaName` is a namespace inside a database. Mapping and qualifier rules differ across engines. Do not set `catalogName` out of PostgreSQL habits if the application has no equivalent concept.

## 7. Case Sensitivity, Quoted Identifiers, and Reserved Keywords

### 7.1. Unquoted Names Can Be Normalized Differently

DBMSs apply different rules when resolving unquoted identifiers:

- PostgreSQL generally folds unquoted identifiers to lowercase.
- Oracle generally folds unquoted identifiers to uppercase.
- SQL Server depends on collation and case-sensitivity settings.
- MySQL applies platform- and configuration-dependent rules for database/table names; column and alias names follow their own rules.

For example, `CustomerOrder`, `customerorder`, and `"CustomerOrder"` may not refer to the same object across every DBMS. A changelog mixing mixed-case names and quoted identifiers may pass in one environment and fail in another.

### 7.2. Safe Naming Strategy

~~~text
table:       purchase_order
column:      created_at
index:       idx_purchase_order_tenant_created
unique:      uk_customer_tenant_external
foreign key: fk_order_customer
sequence:    seq_purchase_order_id
view:        v_customer_summary
~~~

Avoid names like `Order`, `User`, `Group`, `Date`, or `Key` that can collide with DBMS keywords or built-in functions. If special identifiers are unavoidable, define a quoting strategy and test across all DBMSs.

Liquibase provides the `objectQuotingStrategy` configuration with version-dependent options. Quoting every identifier preserves mixed case, yet also makes object names strictly sensitive to exact casing and quotes. Never enable global quoting just to work around one table name; standardize your naming convention and inspect generated SQL.

### 7.3. Identifier Length Limits

Name limits vary by DBMS and version. Common examples to watch:

| DBMS | Common Limits to Watch |
|---|---|
| PostgreSQL | Default identifiers are typically byte-limited, commonly 63 bytes |
| MySQL | Object types such as database/table/column/index have distinct limits; tables/indexes are commonly 64 characters |
| SQL Server | Many common identifiers allow up to 128 characters |
| Oracle | Pre-12.2 commonly had a 30-byte limit; newer versions support longer limits, commonly 128 bytes, depending on object/compatibility |

These are directional figures; verify exact limits for the identifier type, encoding, and version. Vietnamese or Unicode characters can consume more bytes than visible characters. Auto-generated constraint names from Liquibase or the DBMS can also be truncated or collide if too long.

## 8. Naming Constraints and Indexes Consistently

### 8.1. Name Constraints Explicitly Whenever Possible

~~~yaml
databaseChangeLog:
  - changeSet:
      id: customer-tenant-external-unique
      author: database-team
      changes:
        - addUniqueConstraint:
            tableName: customer
            columnNames: tenant_id, external_id
            constraintName: uk_customer_tenant_external
        - addForeignKeyConstraint:
            baseTableName: purchase_order
            baseColumnNames: customer_id
            referencedTableName: customer
            referencedColumnNames: id
            constraintName: fk_order_customer
~~~

Clear names aid code review, troubleshooting, rollbacks, and environment parity. Leaving names auto-generated causes each engine to pick a different identifier, making future drop/modify operations non-portable.

### 8.2. Default Constraints on SQL Server

SQL Server typically stores defaults as named constraints. Without an explicit name, the engine generates unstable system names across databases. Knowing the constraint name becomes essential when changing or dropping a default. Some Liquibase versions support a default constraint name attribute in related change types; check your version's documentation. Otherwise, you may need native SQL querying system catalogs or explicitly naming the constraint at creation.

Never assume `dropDefaultValue` will always locate the right default constraint if it was created manually with an unusual name or if schema drift occurred. Inspect `update-sql` and test rollback on a real SQL Server instance.

### 8.3. Index Names and Uniqueness

Index names should describe their purpose and indexed keys rather than a single ad-hoc query. When an index enforces a unique constraint, distinguish standalone indexes from constraints. Some DBMSs automatically create or reuse an index for a unique constraint; adding a duplicate index on the same columns increases write amplification with no benefit.

## 9. Proper Changeset Branching with dbms

### 9.1. Every Branch Must Preserve Business Semantics

Suppose you need an `active` column defaulting to false. PostgreSQL uses boolean, SQL Server uses bit, and Oracle uses numeric 0/1:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: customer-active-postgresql
      author: database-team
      dbms: postgresql
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: active
                  type: BOOLEAN
                  defaultValueBoolean: false
                  constraints:
                    nullable: false

  - changeSet:
      id: customer-active-mssql
      author: database-team
      dbms: mssql
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: active
                  type: BIT
                  defaultValueNumeric: 0
                  constraints:
                    nullable: false

  - changeSet:
      id: customer-active-oracle
      author: database-team
      dbms: oracle
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: active
                  type: NUMBER(1)
                  defaultValueNumeric: 0
                  constraints:
                    nullable: false
~~~

This illustrates branching; in practice, add rollbacks and check impact on existing data. For Oracle, if `active` is `NUMBER(1)`, add a check constraint restricting values to 0/1. Test all branches to ensure they guarantee the “inactive” business meaning—not merely matching column names.

### 9.2. A DBMS Filter Is Not an Environment Filter

`dbms` selects the database engine, not the `dev`, `test`, or `production` environment. A changeset with `dbms: postgresql` can run across all matching PostgreSQL environments. Use contexts/labels to select environments or features; use `dbms` for SQL engine differences. Never use context `production` in place of `dbms: postgresql`.

### 9.3. Avoid Running Two Branches Simultaneously

If one piece of logic has three changesets with mutually exclusive `dbms` values, each database should select exactly one branch. Verify the short names Liquibase recognizes for each DBMS and run `status --verbose`/`update-sql` on each engine. A typo in the filter or an omitted `dbms` attribute can cause duplicate execution or missed migrations.

## 10. Managing Multiple Types and Names via a Structured Changelog

One organizational pattern keeps a shared master changelog while splitting DBMS branches into separate files included in a clear structure:

~~~yaml
databaseChangeLog:
  - include:
      file: common/001-create-customer.yaml
      relativeToChangelogFile: true
  - include:
      file: postgresql/010-customer-defaults.yaml
      relativeToChangelogFile: true
  - include:
      file: mysql/010-customer-defaults.yaml
      relativeToChangelogFile: true
  - include:
      file: mssql/010-customer-defaults.yaml
      relativeToChangelogFile: true
  - include:
      file: oracle/010-customer-defaults.yaml
      relativeToChangelogFile: true
~~~

Each branch file must contain changesets with the corresponding `dbms` filter. Even when including all files, Liquibase parses the changelog and applies filtering rules; include ordering must be controlled to prevent confusing dependencies. Never create changesets with the same purpose that could accidentally both run on a single DBMS.

Another option is placing branches side by side in the same file so reviewers can inspect variants together. Either way, keep `id` unique within the required scope and never alter deployed changeset identities.

## 11. Verifying SQL Across All Target DBMSs

### 11.1. Test Matrix

Suppose the product supports PostgreSQL, MySQL, SQL Server, and Oracle. The pipeline should run independent checks on every engine:

| Step | PostgreSQL | MySQL | SQL Server | Oracle |
|---|---|---|---|---|
| Validate changelog | Yes | Yes | Yes | Yes |
| Pending status | Yes | Yes | Yes | Yes |
| Generate update SQL | Yes | Yes | Yes | Yes |
| Apply on test DB | Yes | Yes | Yes | Yes |
| Verify types/defaults | Yes | Yes | Yes | Yes |
| Verify names/quoting/schema | Yes | Yes | Yes | Yes |
| Verify rollback/forward-fix | Yes | Yes | Yes | Yes |
| App/driver smoke test | Yes | Yes | Yes | Yes |

Never substitute H2 just for speed if the product ships on PostgreSQL/MySQL/SQL Server/Oracle. H2 is useful for bounded logic tests, but it does not fully emulate types, functions, identifiers, locking, and DDL of other DBMSs.

### 11.2. Sample CLI Commands

For each database configuration:

~~~bash
liquibase --defaults-file=config/postgresql.properties validate
liquibase --defaults-file=config/postgresql.properties status --verbose
liquibase --defaults-file=config/postgresql.properties update-sql
~~~

Repeat with dedicated properties for MySQL, SQL Server, and Oracle. Never reuse one URL/driver and swap only contexts to simulate another DBMS. Keep the exact Liquibase/extension versions matching production deployment configuration.

### 11.3. Inspecting Actual Schemas and Defaults

`update-sql` previews intended SQL, yet does not prove the database accepted the exact type or default. After test `update`, inspect DBMS metadata:

- PostgreSQL: `information_schema.columns`, `pg_catalog`, and object definition views.
- MySQL: `information_schema.columns`, `SHOW CREATE TABLE`.
- SQL Server: `sys.columns`, `sys.types`, `sys.default_constraints`, `sys.schemas`.
- Oracle: `USER_TAB_COLUMNS`, `ALL_TAB_COLUMNS`, `USER_CONSTRAINTS`, `USER_TAB_IDENTITY_COLS`.

Catalog names and access privileges depend on DBMS/version. Verify actual column types, precision/scale, nullability, default expressions, schema ownership, and constraint names—do not rely solely on `DATABASECHANGELOG` output.

### 11.4. Testing Boundary Data

For decimals, test maximum, minimum, negative values, and fractional digits near the precision limit. For timestamps, test UTC, non-UTC offsets, DST transitions, and precision. For UUIDs, test round-trips through the application/driver. For object names, test uppercase schemas or reserved words only if the design strictly requires them. Record results in CI to catch regressions when upgrading the DBMS or Liquibase.

## 12. Rollback and History with DBMS Branches

### 12.1. Every Changeset Needs a Matching Rollback

A branch creating a default with native SQL needs a rollback written in the same DBMS syntax. Never write a PostgreSQL rollback expecting SQL Server or Oracle to understand it. With generic change types like `addDefaultValue`, Liquibase may generate a matching rollback, but verify via `rollback-sql` and test execution.

### 12.2. Never Edit Released Changesets to Alter Datatypes/Defaults

If a PostgreSQL branch already ran with `TIMESTAMP` and the team wants to switch to `TIMESTAMPTZ`, create a new changeset for the conversion. Never edit the old changeset and run `clearCheckSums` to force it through. Type conversions and data preservation differ across DBMSs; design each conversion per the business contract.

### 12.3. Logical Name Changes Require Intentional Migrations

Renaming a table, column, or constraint is not merely editing strings in an old changelog. Use rename change types or appropriate SQL, and evaluate consumers, foreign keys, views, triggers, procedures, and applications. Rename syntax varies across DBMSs; verify the generator or split into `dbms` branches.

## 13. Real-World Scenario: Creation Timestamp Across Four DBMSs

A Spring Boot service stores order creation timestamps. Requirements: the database generates the value when `INSERT` omits the column; timestamps must represent the same UTC instant across regions. The team must choose:

1. A data type sufficient to preserve the instant and precision.
2. A DBMS-appropriate default expression.
3. Java type/driver mapping.
4. Read/write and API serialization rules.
5. A backfill strategy for legacy rows.

An illustrative design might use:

| DBMS | Candidate Type | Candidate Default |
|---|---|---|
| PostgreSQL | `TIMESTAMP WITH TIME ZONE` | `CURRENT_TIMESTAMP` |
| MySQL | `TIMESTAMP` or `DATETIME` per timezone policy | `CURRENT_TIMESTAMP` |
| SQL Server | `DATETIME2` if storing UTC by convention; or `DATETIMEOFFSET` if offset is required | `SYSUTCDATETIME()` or suitable expression |
| Oracle | `TIMESTAMP WITH TIME ZONE` or agreed type | `SYSTIMESTAMP` |

Do not copy the exact same `defaultValueComputed` into every branch and assume the job is done. MySQL `TIMESTAMP` converts according to session time zone; `DATETIME` carries no timezone inherently. SQL Server `DATETIME2` stores no offset; `DATETIMEOFFSET` does. PostgreSQL `TIMESTAMPTZ` stores instants and displays them in the session time zone. Oracle `SYSTIMESTAMP` returns a value with the system's time zone. Decide on storage conventions, session/connection settings, and Java mapping upfront.

Backfilling legacy rows also requires a trustworthy source. If historical timestamps do not exist, using a migration timestamp may be an explicit business decision; never fabricate real creation times. Once the contract is finalized, create DBMS-specific changesets, run `update-sql`, apply on each engine, and test end-to-end round-trips from database through driver to API.

## 14. Pre-Merge Checklist for Multi-DBMS Changelogs

- [ ] Business semantics are defined for every column, default, and object name.
- [ ] Generic types are chosen when compatible, with clear DBMS branches where needed.
- [ ] Precision/scale, length, Unicode, timezone, nullability, and constraints are verified.
- [ ] `defaultValue*` literals are distinguished from `defaultValueComputed` expressions.
- [ ] Default functions match DBMS/version and satisfy transaction/timezone semantics.
- [ ] Default schema and Liquibase metadata schema are configured explicitly.
- [ ] Object names avoid reserved words, unnecessary mixed case, and length limits.
- [ ] Constraints/indexes have stable names independent of environment auto-generation.
- [ ] `dbms` branches are mutually exclusive so each database runs exactly one implementation.
- [ ] `modifySql` transforms only necessary SQL parts without broad side effects.
- [ ] Raw SQL has explicit DBMS scope and matching dialect rollback.
- [ ] `validate`, `status --verbose`, `update-sql`, and test `update` ran on every supported DBMS/version.
- [ ] Schema/default/constraint metadata verified post-execution, not just `DATABASECHANGELOG`.
- [ ] Driver, Spring Boot application, boundary data, and round-trips tested.
- [ ] Data migration/rollback/forward-fix plan documented; released changesets remain immutable.
- [ ] CI/CD matches target deployment artifacts, Liquibase versions, extensions, and configuration.

**Conclusion:** Managing multiple DBMSs with Liquibase requires preserving **a consistent data contract and business behavior**, while accepting that physical types, default functions, identifiers, and DDL can differ. Use generic types when appropriate, split changesets with `dbms` when needed, and verify native SQL/`modifySql` through previews and per-engine testing. Keep schema, constraint, and index names stable; separate literals from computed defaults; and verify timezones, precision, quoting, and identifier limits. Combining these rules with changelogs, checksums, history, rollbacks, and CI/CD enables `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` to manage semantically consistent schemas across multiple DBMSs.
