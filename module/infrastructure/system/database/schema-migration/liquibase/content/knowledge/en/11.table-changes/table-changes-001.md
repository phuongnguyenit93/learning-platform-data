# Creating Tables, Defining Columns, and Choosing Data Types with Liquibase

In the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module, we learn to manage schema and data changes using **changelogs, changesets, preconditions, checksums, and deployment history**, while practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. Creating a table is a fundamental schema change, yet it has a long-term impact on storage capacity, data integrity, query performance, and compatibility across database management systems (DBMS).

This lesson belongs to the **Table Changes** section and focuses on three tasks: representing table creation using the `createTable` change type, declaring each column with appropriate constraints, and choosing data types based on business semantics rather than merely picking whatever is easiest to write. The examples use YAML and PostgreSQL for illustration; when running on MySQL, SQL Server, Oracle, or another DBMS, you must verify the data types, auto-increment key generation mechanisms, and the SQL Liquibase generates for that specific version.

## 1. Mindset Before Creating a Table

Before writing a changelog, answer the following design questions:

1. **What entity or event does the table store?** For example, `customer_account` stores customer account information and should not simultaneously hold a list of orders as an arbitrary delimited string.
2. **How is each row identified?** Choose a stable primary key, such as a large integer `id`; determine what generates the key value.
3. **Which attributes are required?** `email` might need to be mandatory, while `display_name` is optional.
4. **What limits apply to the data?** How long can a person's name be; how many digits does a monetary amount require; do timestamps need a timezone or not?
5. **Are there uniqueness or referential rules?** Must the email address be unique; which key will other tables reference?
6. **Where are default values computed?** In the application, in the database via `DEFAULT`, or through a backfill migration?
7. **What are the expected data volume and queries?** Columns frequently filtered, sorted, or joined may need indexes; do not create indexes on every column by default.

A table that is syntactically valid but uses the wrong data types still creates technical debt. For instance, storing money in `FLOAT` can lead to binary floating-point rounding errors; storing postal codes in `INTEGER` strips leading zeros; storing event timestamps as `VARCHAR` makes comparisons and timezone handling much more complex.

## 2. Structure of `createTable` in YAML

The `createTable` change type requires a table name and a `columns` list. Each `column` element declares a name, a type, and optionally constraints, defaults, remarks, or other attributes.

```text
databaseChangeLog
  └── changeSet (id + author)
      ├── preConditions (if needed)
      ├── changes
      │   └── createTable
      │       ├── tableName
      │       ├── schemaName (if specifying a schema)
      │       └── columns
      │           ├── column: name + type + constraints + default...
      │           └── column: name + type + constraints + default...
      └── rollback (if designed)
```

Minimal example:

```yaml
databaseChangeLog:
  - changeSet:
      id: "001-create-category"
      author: "db-team"
      changes:
        - createTable:
            tableName: category
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: name
                  type: VARCHAR(120)
                  constraints:
                    nullable: false
      rollback:
        - dropTable:
            tableName: category
```

Distinguishing the YAML levels:

- `databaseChangeLog` is a list of changelog components; `- changeSet` opens one element.
- `changes` is a **list**; `- createTable` is one change within that list.
- `tableName` and `columns` sit at the same level inside `createTable`.
- `columns` is also a **list**; each `- column` has its own `name`, `type`, and `constraints`.
- `constraints` belongs to the **corresponding column**. Do not place `nullable` at the same level as `createTable` and expect it to apply to all columns.
- `id` and `author` are not table or column names; they serve to identify the changeset in Liquibase's history.

Liquibase translates `createTable` into DDL for the connected DBMS, such as `CREATE TABLE ...`. **A YAML definition does not guarantee identical SQL across DBMS engines.** Any assumptions about auto-increment syntax, data types, defaults, or constraints must be confirmed with an actual SQL preview.

## 3. Complete Sample Changelog for a Customer Account Table

Suppose the business requirements are: each account has an internal ID, a required and unique email, an optional display name, a monetary balance fixed to four decimal places, an active status flag, and a record creation timestamp.

Save the following content into a project YAML changelog, for example `db/changelog/changes/001-create-customer-account.yaml`:

```yaml
databaseChangeLog:
  - changeSet:
      id: "001-create-customer-account"
      author: "db-team"
      comment: "Create customer account table"
      preConditions:
        - onFail: HALT
        - not:
            - tableExists:
                tableName: customer_account
      changes:
        - createTable:
            tableName: customer_account
            remarks: "Customer account information"
            columns:
              - column:
                  name: id
                  type: BIGINT
                  autoIncrement: true
                  constraints:
                    primaryKey: true
                    primaryKeyName: pk_customer_account
                    nullable: false
              - column:
                  name: email
                  type: VARCHAR(255)
                  constraints:
                    nullable: false
                    unique: true
                    uniqueConstraintName: uq_customer_account_email
              - column:
                  name: display_name
                  type: VARCHAR(150)
                  constraints:
                    nullable: true
              - column:
                  name: balance
                  type: DECIMAL(19,4)
                  defaultValueNumeric: 0
                  constraints:
                    nullable: false
              - column:
                  name: active
                  type: BOOLEAN
                  defaultValueBoolean: true
                  constraints:
                    nullable: false
              - column:
                  name: created_at
                  type: TIMESTAMP
                  defaultValueComputed: CURRENT_TIMESTAMP
                  constraints:
                    nullable: false
      rollback:
        - dropTable:
            tableName: customer_account
```

### 3.1. Explaining Each Decision

| Column | Type and Constraints | Rationale |
|---|---|---|
| `id` | `BIGINT`, `autoIncrement`, primary key, `NOT NULL` | Internal identifier for cross-table references; auto-increment strategy is an implementation choice, not mandatory for every system |
| `email` | `VARCHAR(255)`, `NOT NULL`, unique | Limits length and prevents duplicates according to the comparison rules of the DBMS/index in use |
| `display_name` | `VARCHAR(150)`, nullable | Allows creating an account before a display name is provided |
| `balance` | `DECIMAL(19,4)`, `DEFAULT 0`, `NOT NULL` | Avoids binary floating-point rounding errors; currency unit and rounding rules must still be agreed upon |
| `active` | `BOOLEAN`, `DEFAULT true`, `NOT NULL` | Clearly represents a binary state |
| `created_at` | `TIMESTAMP`, `DEFAULT CURRENT_TIMESTAMP` | Records the creation time in the database; timezone conventions still need to be decided |

`primaryKeyName` and `uniqueConstraintName` assign explicit constraint names, making error messages and future migrations easier to read. Declaring `email` as unique **does not completely solve** case-sensitivity rules or Unicode normalization for email addresses. Comparison behavior also depends on collation, index type, and the DBMS. If the application requires case-insensitive emails, design an appropriate normalization step or DBMS-specific constraint, then test with values such as `A@example.com` and `a@example.com`.

`autoIncrement: true` requests an auto-increment mechanism through Liquibase. The specific implementation may be an identity column, sequence, or another mechanism depending on the DBMS and version. Before using it for large-scale data, verify the range of `BIGINT`, key generation strategy, behavior when importing rows with existing IDs, and how the application retrieves newly generated IDs. Do not assume every DBMS allows combining `autoIncrement` with every column type.

`defaultValueComputed: CURRENT_TIMESTAMP` is treated by Liquibase as a database expression rather than the literal string `"CURRENT_TIMESTAMP"`. However, plain `TIMESTAMP` does not carry the same timezone semantics across all DBMS engines. For absolute points in time, agree on how UTC is stored and retrieved, choose the appropriate DBMS type when needed (for example PostgreSQL `TIMESTAMP WITH TIME ZONE`), and verify JDBC/ORM behavior.

### 3.2. Role of Preconditions and Rollback

The `not: tableExists` precondition intentionally halts execution if the table already exists. `onFail: HALT` is an appropriate choice when an existing table may indicate that the schema was created out-of-band or that migrations were applied inconsistently. **Do not automatically use `MARK_RAN` to skip unverified changes**, because a table with the same name does not necessarily have the right columns, data types, and constraints.

The `dropTable` rollback is explicitly declared to demonstrate how to reverse table creation. It permanently deletes all data accumulated in the table; if other tables have foreign keys referencing this table, the drop operation may also fail or require handling dependencies. Only practice this rollback on a disposable test database or when data loss is explicitly acceptable.

## 4. Choosing Data Types from Business Semantics

Data types determine not only storage size, but also the valid value domain, supported operations, sorting behavior, indexing, and JDBC conversion. Here is a practical reference guide:

| Requirement | Common Type in Liquibase | Design Notes |
|---|---|---|
| Integer identifier | `INTEGER`, `BIGINT` | Choose based on value range and system lifespan; do not use numeric types if leading zeros must be preserved |
| Business code, name, email | `VARCHAR(n)` | Pick an appropriate length; consider Unicode, collation, and normalization |
| Long text | `CLOB` or DBMS-specific text type | Compare support/limits and indexing capabilities; do not turn every string into an unbounded text column |
| Money and exact decimals | `DECIMAL(p,s)` / `NUMERIC(p,s)` | Choose precision `p` and scale `s` according to the domain; define rounding rules |
| Approximate measurements | `FLOAT`, `DOUBLE` | Suitable for certain scientific calculations; avoid for money or numbers requiring exact arithmetic |
| Boolean flag | `BOOLEAN` | Some DBMS engines map this differently or represent it via numeric/bit types |
| Calendar date | `DATE` | Stores a date without time; suitable for birthdates or calendar deadlines |
| Time of day | `TIME` | Determine whether timezone is needed; support varies by DBMS |
| Point in time | `TIMESTAMP` and DBMS variants | Distinguish absolute instants from local date-times; check timezone rules |
| Binary data | `BLOB`, `VARBINARY`, or DBMS-specific type | Consider data size and storing objects outside the database |
| UUID identifier | `UUID` or appropriate char/binary type | Not every DBMS supports the same native type; pick a consistent generation and storage format |
| JSON data | `JSON`, `JSONB`, or another DBMS-specific type | Engine-specific; check extensions, indexing, and upgrade paths if switching DBMS |

Liquibase provides several generic data types that map to each DBMS, yet **not all type names or features are portable**. For example, PostgreSQL has `JSONB`, while many other DBMS engines have different JSON mechanisms. If you use a DBMS-specific type, document that choice clearly in the migration notes, use `dbms`/preconditions when needed, and test against the target engine.

### 4.1. `VARCHAR(n)` and Practical Lengths

Choose column lengths based on business limits, not guesswork. A person's name or street address can be longer than expected. Different DBMS engines handle characters versus bytes, collations, and Unicode differently. Especially with Vietnamese text, emojis, and international data, never assume `VARCHAR(100)` always allows the same number of stored bytes across every engine.

Example:

```yaml
- column:
    name: external_customer_code
    type: VARCHAR(24)
    constraints:
      nullable: false
```

`external_customer_code` may hold `"00001234"`: that is a **code**, not a number for arithmetic. Use `VARCHAR`, and when loading data specify `value: "00001234"` rather than `valueNumeric`.

### 4.2. `DECIMAL(p,s)` and Approximate Floating-Point Numbers

With `DECIMAL(19,4)`, `p` is the total number of decimal digits that can be represented, and `s` is the number of digits after the decimal point according to the chosen type. This type suits values requiring fixed decimal precision such as monetary amounts, though you must establish how many integer and fractional digits the business needs, whether negative values are allowed, and what rounding rules apply in both Java and the database.

In Java applications, monetary values are typically handled using `BigDecimal`, not `double`, when exact decimal arithmetic must be preserved. The SQL type and Java type must be chosen consistently. If the business operates in the smallest currency unit (such as cents), you can also store integers and clearly specify the unit; in that case, evaluate overflow risks and unit conversions.

### 4.3. Dates, Times, and Timezones

`DATE` is suitable for a calendar date without a time component; `TIMESTAMP` represents date and time, though its timezone semantics depend on the engine and type variant. Data like `created_at` typically represents an **event instant**. Clearly define what generates the timestamp and which timezone is used when writing, storing, and returning it via APIs. If the system spans multiple timezones, test the full path from Java/JDBC to the database before finalizing the column type.

Do not store dates and times in `VARCHAR` just because it looks convenient for display. Strings may look like ISO 8601 yet differ in offset or fractional precision, breaking comparisons and sorting. `defaultValueComputed: CURRENT_TIMESTAMP` is a database-dependent SQL expression, not a fixed timestamp evaluated when building the changelog.

## 5. `constraints` and Default Values: Avoiding Confusion

In `createTable`, structural attributes differ from values inserted during DML execution:

| Attribute | Effect |
|---|---|
| `constraints.nullable: false` | The column does not accept `NULL` |
| `constraints.primaryKey: true` | The column is part of the primary key |
| `constraints.primaryKeyName` | Sets the primary key name if supported by the change type/DBMS |
| `constraints.unique: true` | Declares a unique constraint; `NULL` and collation semantics depend on the DBMS |
| `constraints.uniqueConstraintName` | Sets the unique constraint name |
| `autoIncrement: true` | Requests the database to generate auto-increment values for the column |
| `defaultValue` | String-typed default value for the column |
| `defaultValueNumeric` | Numeric default value |
| `defaultValueBoolean` | Boolean default value |
| `defaultValueComputed` | Database expression used as the default |

Example distinguishing a **default** from an **inserted value**:

```yaml
# Snippet located inside createTable.columns
- column:
    name: active
    type: BOOLEAN
    defaultValueBoolean: true
    constraints:
      nullable: false
```

When a new row is inserted without supplying a value for `active`, the database can apply the default `true`. However, when you write an `insert` changeset with `valueBoolean: false`, that is the actual value for the inserted row, not a change to the schema default. Similarly, `defaultValue: "0"` represents a string, which differs from `defaultValueNumeric: 0` in how Liquibase processes the value.

`nullable: false` is not equivalent to enforcing business-valid values. A `balance DECIMAL` column that disallows null can still store negative numbers if no additional condition is present. When you need domain value enforcement, consider check constraints or DBMS-specific mechanisms, verify the generated SQL, and do not rely solely on application-level validation.

## 6. Primary Keys, Unique Keys, and Table Relationships

A **primary key** uniquely identifies each row. A standard table should have an explicit primary key for accurate update/delete operations, foreign key references, and ORM integration. A **unique constraint** ensures a value or combination of values does not duplicate according to DBMS semantics, but it does not automatically replace a primary key.

For single-column primary keys, declaring it directly inside `createTable` as in the `id` example above is usually straightforward. For composite primary keys (such as `(order_id, line_no)`), you can create the table and then declare `addPrimaryKey` within the **same changeset** to express the key combination clearly:

```yaml
databaseChangeLog:
  - changeSet:
      id: "002-create-order-line"
      author: "db-team"
      changes:
        - createTable:
            tableName: order_line
            columns:
              - column:
                  name: order_id
                  type: BIGINT
                  constraints:
                    nullable: false
              - column:
                  name: line_no
                  type: INTEGER
                  constraints:
                    nullable: false
              - column:
                  name: quantity
                  type: INTEGER
                  constraints:
                    nullable: false
        - addPrimaryKey:
            tableName: order_line
            columnNames: order_id, line_no
            constraintName: pk_order_line
      rollback:
        - dropTable:
            tableName: order_line
```

Note: `addPrimaryKey` is a separate change type that runs **after** `createTable` in the same changeset. In this example, the composite primary key prevents two rows from sharing the same `(order_id, line_no)`, yet it does not enforce `quantity > 0`; that is a separate business constraint. If a foreign key is needed from `order_line.order_id` to an orders table, use the `addForeignKeyConstraint` change type after the parent table exists, and evaluate the impact of dependent rollbacks.

Do not pick a mutable business attribute like an email or person's name as a primary key just because it happens to be unique. If you use a surrogate key, still add separate unique constraints for business attributes that must remain unique.

## 7. Creating Tables in a Specific Schema and Managing Object Names

Liquibase supports specifying `schemaName` on several change types, for example:

```yaml
databaseChangeLog:
  - changeSet:
      id: "003-create-audit-entry"
      author: "db-team"
      changes:
        - createTable:
            schemaName: app
            tableName: audit_entry
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
      rollback:
        - dropTable:
            schemaName: app
            tableName: audit_entry
```

This example assumes the `app` schema **already exists** and the Liquibase user has privileges to create tables in that schema. If you omit the schema, the outcome depends on the default schema, search path, Liquibase configuration, and DBMS. Having `schemaName` in the changelog does not automatically create the schema or grant permissions to the user.

Avoid table or column names that collide with SQL reserved words like `user` or `order` whenever possible; do not mix uppercase and lowercase arbitrarily. Identifier quoting rules vary across PostgreSQL, MySQL, SQL Server, and Oracle. Choose clear names (`customer_account`, `order_line`), follow consistent constraint naming conventions, and check the DBMS identifier length limits.

In multi-environment applications, the changelog structure should stay identical; the parts that genuinely vary by environment are the JDBC URL, target schema, credentials, and secrets. If you need to parameterize `schemaName`, verify the resolved value, permissions, and rollback consistency. Do not turn every table name into a parameter just to avoid proper schema design upfront.

## 8. Common Mistakes When Writing Table-Creation YAML

### 8.1. Incorrect Indentation Levels

**Incorrect:**

```yaml
changes:
  - createTable:
      tableName: customer_account
    columns:
      - column:
          name: id
          type: BIGINT
```

In the structure above, `columns` is not nested inside `createTable` at the proper indentation level. A YAML parser may read the file without syntax errors, yet Liquibase will not interpret the structure as intended.

**Correct:**

```yaml
changes:
  - createTable:
      tableName: customer_account
      columns:
        - column:
            name: id
            type: BIGINT
```

### 8.2. Confusing a Column List with a Mapping

**Incorrect:**

```yaml
columns:
  column:
    name: id
    type: BIGINT
  column:
    name: email
    type: VARCHAR(255)
```

Here `column` appears twice as duplicate keys in a mapping; some YAML parsers reject this, while others silently overwrite one value. **Correct** usage gives each column its own `- column:` entry inside a sequence. Never rely on duplicate-key overwrite behavior.

### 8.3. Confusing Nullability, Defaults, and Strings

- `nullable: false` is a column constraint property, not an initial value.
- `defaultValue: "false"` is a string value; `defaultValueBoolean: false` is a boolean value.
- `"00123"` is a string preserving leading zeros; `00123` should not be relied upon to preserve digits across YAML parsers.
- `defaultValueComputed: CURRENT_TIMESTAMP` is a database expression; `defaultValue: "CURRENT_TIMESTAMP"` does not have the same meaning.
- `value`/`valueNumeric`/`valueDate` are attributes used in data manipulation change types like `insert`; do not use them instead of `type` when creating columns.

### 8.4. Attempting to Recreate an Existing Table

If a changeset has already run successfully and been recorded in `DATABASECHANGELOG`, Liquibase normally skips re-running it. However, if the table was created manually outside Liquibase, the unrecorded changeset may fail with a table-already-exists error. Preconditions help detect this state; they do not automatically verify that the actual schema matches expectations completely. Do not delete history rows or apply `MARK_RAN` just to make `update` report green.

## 9. Avoiding Data Loss When Modifying Deployed Table Structures

Creating a new table is usually easier than altering a table with millions of rows. Once a table exists in staging or production, **do not directly edit the old table-creation changeset to add columns**. Liquibase stores checksums of executed changesets; altering the structure can cause checksum validation errors while causing deployment history to diverge across environments.

For example, if you later need to add a `phone_number` column, create a new changeset:

```yaml
databaseChangeLog:
  - changeSet:
      id: "004-add-customer-phone"
      author: "db-team"
      changes:
        - addColumn:
            tableName: customer_account
            columns:
              - column:
                  name: phone_number
                  type: VARCHAR(32)
      rollback:
        - dropColumn:
            tableName: customer_account
            columnName: phone_number
```

The `addColumn` example is a natural extension after table creation, not a replacement for `createTable`. When adding a mandatory column to a table that already contains data, do not immediately enforce `nullable: false` if existing rows lack values. The standard approach is:

1. Add the column as nullable or with a carefully evaluated default.
2. Backfill values for existing rows in batches and monitor progress.
3. Update the application to write the new value reliably.
4. Add `NOT NULL` in a subsequent changeset once all data satisfies the condition.

Splitting phases reduces lock contention risk and allows managing compatibility across application versions. For high-load systems, evaluate DDL execution duration, transactions, locking, backups, and forward-fix strategies specific to your DBMS.

## 10. Verifying Table Changes Before Live Execution

Assuming you have configured the connection in `liquibase.properties`, included the sample changelog in the appropriate master file, and have the JDBC driver available to the CLI, run the following steps in order:

```bash
# Validate changelog syntax and structure, and cross-check history metadata
liquibase --defaults-file=liquibase.properties validate

# Inspect pending changesets
liquibase --defaults-file=liquibase.properties status

# Preview expected SQL without executing DDL
liquibase --defaults-file=liquibase.properties update-sql

# Run only on a test database after reviewing the SQL
liquibase --defaults-file=liquibase.properties update
```

In `update-sql`, inspect at minimum: schema/table names, auto-increment type, constraint names, `NOT NULL`, `UNIQUE`, `DECIMAL` precision/scale, timestamp type, default expressions, and any DBMS-specific DDL statements. `validate` does not prove that the DDL can execute on a real database or satisfy all business rules.

After running against a test database, inspect the structure and metadata. For PostgreSQL, for example:

```sql
SELECT column_name, data_type, is_nullable, column_default
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'customer_account'
ORDER BY ordinal_position;

SELECT id, author, filename, exectype, md5sum, dateexecuted
FROM databasechangelog
WHERE id = '001-create-customer-account';
```

If you deployed the table into the `app` schema instead of `public`, update the query filter to match the target schema. When using another DBMS, select the appropriate catalog or metadata views. The `DATABASECHANGELOG` table stores execution history and checksums; it does not replace verifying the actual schema via DBMS metadata.

Re-run `update` to verify idempotency at the changeset level: if there are no new changesets, Liquibase must not re-execute a `createTable` changeset already recorded as successful. If a checksum error, changelog path mismatch, or anomalous history occurs, halt deployment to investigate the root cause instead of manually clearing checksums or editing metadata tables.

## 11. Delivering Table Changes Through Spring Boot and CI/CD

Changelogs should be version-controlled resources packaged alongside the migration artifact. For example, in Spring Boot:

```text
src/main/resources/
└── db/changelog/
    ├── master.yaml
    └── changes/
        ├── 001-create-customer-account.yaml
        └── 004-add-customer-phone.yaml
```

The master file can use `include`:

```yaml
databaseChangeLog:
  - include:
      file: changes/001-create-customer-account.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/004-add-customer-phone.yaml
      relativeToChangelogFile: true
```

And the Spring Boot configuration:

```yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/master.yaml
```

When switching from the CLI to Spring Boot or changing directory structures, keep changeset identifiers consistent: Liquibase identifies changesets by `id`, `author`, and changelog file path (or the configured `logicalFilePath`). Changing physical paths can cause an old changeset to be treated as new. For databases with existing history, cross-check `FILENAME` in `DATABASECHANGELOG` before changing how files are packaged.

In CI/CD, pipelines should pin Liquibase and driver versions, use a secret manager for connection details, run `validate`, inspect `update-sql`, test the migration against a production-equivalent database, and execute `update` only after appropriate approval. Do not allow both a CLI job and a Spring Boot application to run the same migrations concurrently without coordination. Liquibase's locking mechanism coordinates execution, but it is no substitute for a deployment plan or verifying the target database.

## 12. Common Errors and Diagnostics

| Symptom | Possible Cause | How to Investigate |
|---|---|---|
| `createTable` or `columns` not recognized | Wrong YAML indentation or missing `-` | Check sequences and mappings; run `validate` |
| Table name already exists | Table created outside Liquibase history or changeset re-identified | Inspect actual schema and `DATABASECHANGELOG`; do not skip blindly |
| Data type unsupported by DBMS | Engine-specific type, different engine version, or wrong driver | Inspect `update-sql`, check type mapping and target DBMS |
| Permission/schema error | User lacks `CREATE`/`USAGE` rights, schema missing, or wrong default schema | Check JDBC URL, schema, and migration privileges |
| `NOT NULL`/unique failure | Existing data violates the constraint | Inspect data and constraint ordering; consider backfill |
| Monetary values rounded incorrectly | Chose `FLOAT`, insufficient scale, or application uses approximate types | Confirm `DECIMAL(p,s)` and Java handling type |
| Auto-increment behaves unexpectedly | Identity/sequence/DBMS differences | Inspect generated SQL and insert/returned-ID behavior |
| Timestamps shifted in time | Inconsistent timezone, column type, or session timezone | Check Java/JDBC/DBMS and agreed-upon UTC standard |
| Checksum validation failed | Executed changeset modified or file loading path changed | Compare original content, identifiers, and history before acting |
| Rollback deletes data | Used `dropTable` on a table containing data | Evaluate backup/forward-fix plan; test rollback on an isolated database |

## 13. Hands-On Exercise and Acceptance Criteria

On a disposable database, perform the following steps in order:

1. Design the `customer_account` table following the example in Section 3, articulating why each column has its chosen type and constraints.
2. Run `validate`; run `update-sql` and compare the SQL against the YAML attributes (`BIGINT`, `VARCHAR`, `DECIMAL`, `BOOLEAN`, timestamp, defaults, unique).
3. Run `update`; verify the table has all expected columns and constraints; try inserting a row providing only an email to observe how defaults behave on the remaining columns.
4. Try inserting two rows with duplicate emails and explain the unique error. Try inserting a null email to verify `NOT NULL`.
5. Inspect `DATABASECHANGELOG`; re-run `update` and confirm the table-creation changeset does not execute a second time.
6. Create a new `addColumn` changeset for the phone number; do not edit the already-executed table-creation changeset.
7. Test rollback on a separate database and verify the table/column removal behavior; never test destructive commands on data that must be kept.
8. If the project must support an additional DBMS, preview the SQL for that DBMS and note non-portable aspects such as auto-increment, timestamps, or JSON.

### Checklist Before Submitting a Table-Creation Migration in a Pull Request

- [ ] Each table has a clear purpose, consistent naming, and a defined schema policy.
- [ ] Primary key is chosen for stability, scalability, and value generation strategy.
- [ ] Numeric, string, monetary, and date/time types match the business value domain.
- [ ] Specific lengths/precision/scale are provided where needed; `FLOAT` is not used for exact monetary data.
- [ ] All `nullable`, `unique`, `default`, and constraint names are reviewed.
- [ ] YAML changelog has `databaseChangeLog`, `changeSet`, `changes`, and `columns` at the proper levels.
- [ ] A plan exists for detecting pre-existing tables and handling out-of-band history.
- [ ] `validate` passes and the SQL preview has been reviewed on the target DBMS.
- [ ] Both migration and rollback have been tested on a disposable database.
- [ ] Deployed changelogs and schema changes are not edited directly; new changesets are added for upgrades.
- [ ] Paths, versions, and Liquibase invocation are consistent across local dev, Spring Boot, and CI/CD.

**Conclusion:** `createTable` lets you represent table creation in a versioned manner, but migration quality depends on column design, data type selection, constraints, and result verification. Use Liquibase to maintain a transparent change history, pick types based on data semantics and your actual DBMS, review SQL before executing, and append new changesets rather than rewriting deployed history. That forms the foundation for verified migrations and responsible rollbacks in `DATABASE_SCHEMA_MIGRATION_LIQUIBASE`.
