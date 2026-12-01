# CHECK Constraints and Choosing the Right Declaration Approach

## 1. Objectives and Context

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, Liquibase helps manage schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history. Learning objectives also include verified migrations, rollbacks, multi-environment coordination, and integration with Spring Boot or CI/CD.

This lesson belongs to the **Constraints and Indexes** chapter and focuses on **CHECK constraints**: what data rules CHECK protects, how it differs from NOT NULL, UNIQUE, or FOREIGN KEY, and whether to declare it via a Liquibase change type or custom SQL in each scenario.

After studying this lesson, you should be able to:

- Interpret CHECK conditions accurately, especially how SQL handles NULL values.
- Choose between CHECK in table definitions, adding CHECK to existing tables, and DBMS-specific SQL.
- Identify capabilities that depend on **Liquibase version, feature tier/license, and DBMS**, avoiding the assumption that a single syntax works everywhere.
- Design a workflow to detect violating data before creating the constraint, add the constraint, and verify it in practice.
- Handle large tables, phased deployments, rollbacks, and differences across database engines.
- Review changesets in CI/CD to catch missing constraints, wrong expressions, or constraints ignored by the database.

## 2. What Is CHECK?

A **CHECK constraint** is a rule verified by the database when data is INSERTed or UPDATEd, based on a conditional expression evaluated against the row. If the expression evaluates to **FALSE**, the operation is typically rejected as a constraint violation. CHECK protects data directly at the database layer, even when multiple applications or data jobs write to the same table concurrently.

Example:

~~~sql
CREATE TABLE order_item (
    id BIGINT PRIMARY KEY,
    quantity INTEGER NOT NULL,
    unit_price DECIMAL(18, 2) NOT NULL,
    CONSTRAINT ck_order_item_quantity_positive
        CHECK (quantity > 0),
    CONSTRAINT ck_order_item_unit_price_nonnegative
        CHECK (unit_price >= 0)
);
~~~

When inserting a row with `quantity` equal to 0 or negative `unit_price`, the database raises a constraint violation error if the engine and version enforce CHECK as expected.

CHECK can express conditions spanning one or multiple columns within the same row:

~~~sql
ALTER TABLE order_item
ADD CONSTRAINT ck_order_item_discount_valid
CHECK (discount_amount IS NULL
       OR (discount_amount >= 0 AND discount_amount <= unit_price * quantity));
~~~

Assuming the table already has a `discount_amount` column, the condition above permits no discount, or requires the discount to be non-negative and not exceed the line-item total. This is an example of a calculation rule; when using decimals, verify precision, scale, and rounding behavior per business rules.

**CHECK does not replace application logic:** the application should still provide clear messages, validate input early, and handle constraint errors; the database acts as the final guardrail preventing invalid writes.

## 3. Most Important Point: Three-Valued Logic and NULL

In SQL, comparisons involving NULL typically evaluate to **UNKNOWN**, not TRUE or FALSE. Under standard SQL semantics, CHECK **accepts TRUE or UNKNOWN** and rejects only rows where the expression evaluates to **FALSE**.

Consider:

~~~sql
CHECK (quantity > 0)
~~~

| quantity | Expression Result | Does CHECK Accept It? |
|---|---|---|
| 5 | TRUE | Yes |
| 0 | FALSE | No |
| -3 | FALSE | No |
| NULL | UNKNOWN | Yes, if the column allows NULL |

If business rules require `quantity` to hold a positive value, add **NOT NULL**:

~~~sql
quantity INTEGER NOT NULL,
CONSTRAINT ck_quantity_positive CHECK (quantity > 0)
~~~

Another option is writing `CHECK (quantity IS NOT NULL AND quantity > 0)`, though in schema design an **explicit NOT NULL** is usually clearer and directly recognized by administration tools.

### NULL in Multi-Column Conditions

Suppose an end date is only permitted when a start date is defined:

~~~sql
CHECK (ended_at IS NULL OR ended_at >= started_at)
~~~

If `ended_at` is non-NULL while `started_at` is NULL, the comparison branch can evaluate to UNKNOWN, causing CHECK to still accept the row. If `started_at` is mandatory, declare `started_at NOT NULL` or add explicit logic inside the expression.

**Takeaway:** never assume a CHECK containing a comparison automatically forbids NULL. When reviewing constraints, always test TRUE, FALSE, and UNKNOWN cases.

## 4. How Does CHECK Differ from Other Constraints and Indexes?

| Tool | Primary Purpose | Appropriate Example |
|---|---|---|
| **NOT NULL** | Forbids NULL values | `email` must have a value |
| **CHECK** | Enforces logical conditions on a single row | `quantity > 0`; `ended_at >= started_at` |
| **UNIQUE** | Blocks duplicate key values per DBMS rules | `username` cannot repeat |
| **PRIMARY KEY** | Uniquely identifies each row | `order_item.id` |
| **FOREIGN KEY** | Enforces references to rows in another table | `order.customer_id` references `customer.id` |
| **INDEX** | Accelerates queries or backs certain special constraints | Index on `customer_id, created_at` |
| **Application checks** | Early feedback and business error messaging | Clearly explaining why input is invalid |

CHECK **does not guarantee uniqueness**, **does not replace FOREIGN KEY**, and **does not automatically create query indexes**. Rules like "each customer has at most one default address" require conditional UNIQUE indexes or another data model depending on the DBMS; standard CHECK constraints cannot inspect other rows to enforce it.

Use CHECK in the right place: the rule should be local to a single row and reliably checkable by the database when that row is written.

## 5. Common Types of CHECK Expressions

### 5.1. Numeric Ranges

~~~sql
CHECK (quantity BETWEEN 1 AND 999)
CHECK (discount_percent >= 0 AND discount_percent <= 100)
CHECK (credit_limit >= 0)
~~~

For decimal numbers, standardize on `DECIMAL`/`NUMERIC` rather than floating-point types for monetary amounts when exact comparisons are required.

### 5.2. Small and Stable Status Sets

~~~sql
CHECK (status IN ('NEW', 'PAID', 'CANCELLED'))
~~~

This fits well when the status set is small, relatively stable, and manageable through migrations. If statuses are added frequently, carry metadata, or participate in relationships, a **lookup table + FOREIGN KEY** may be more suitable.

### 5.3. Relationships Between Columns in One Row

~~~sql
CHECK (closed_at IS NULL OR closed_at >= opened_at)
CHECK (min_price <= max_price)
~~~

Remember to verify NULLs: if `min_price` and `max_price` are mandatory, define `NOT NULL` separately. If one column is optional, the condition should explicitly describe that missing state.

### 5.4. State-Conditional Rules

~~~sql
CHECK (
    status <> 'PAID'
    OR paid_at IS NOT NULL
)
~~~

This expresses the rule "if status is PAID then `paid_at` must be populated." A symmetric rule may also be needed if rows in other statuses must not have `paid_at`.

### 5.5. Expressions to Treat Cautiously or Avoid

- Functions that vary by current time, timezone, or session settings.
- Custom functions reading other tables, relying on external data, or causing side effects.
- Expressions whose semantics change across DBMS upgrades.
- Complex checks where the team struggles to predict NULL handling, collation, or mixed data types.
- Business rules spanning multiple rows, multiple tables, or concurrent effects that standard CHECK cannot enforce.

A good CHECK expression is **simple, deterministic, testable, and close to a row-level data invariant**.

## 6. Three Ways to Declare CHECK in a Liquibase Project

When choosing how to declare it, weigh at least three factors:

1. **Creating a new table or adding a constraint to an existing table with data?**
2. **Which CHECK change types or attributes does your Liquibase version and edition support?**
3. **Which syntax, behavior, and rollback operations does the target DBMS support?**

### Approach A: Declare Alongside the Table or Column Definition

When creating a table from scratch, expressing constraints directly in the schema definition lets reviewers see all table constraints in one place. Depending on Liquibase version and edition, CHECK attributes inside column definitions (such as `checkConstraint` when available) may be supported by structured change types.

Illustrative example **applicable only when your version/edition and DBMS confirm support for this attribute**:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 2026-11-19-001
      author: schema-team
      changes:
        - createTable:
            tableName: inventory_item
            columns:
              - column:
                  name: id
                  type: BIGINT
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: quantity
                  type: INT
                  constraints:
                    nullable: false
                    checkConstraint: "quantity >= 0"
~~~

This example shows **where you might intend to declare it**; do not assume `checkConstraint` is recognized by every Liquibase Community edition. Before using it, check the compatibility docs for your installed version, run **validate**, generate **update-sql**, and verify the actual database holds the constraint after `update`. If the attribute is unsupported, use a dedicated CHECK change type (if available) or custom SQL.

**Pros:** concise schema description, constraints visible alongside columns. **Limitations:** attribute and constraint naming support vary by Liquibase/DBMS; for multi-column expressions, table-level declarations are usually clearer.

### Approach B: The addCheckConstraint Change Type If Supported by Version/Edition

Some Liquibase distributions/editions provide **addCheckConstraint** (which may belong to Liquibase Secure feature tiers). Confirm licensing/entitlement, exact Liquibase version, and DBMS support before adopting it in a project.

Example structured declaration when the feature is available:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 2026-11-19-002
      author: schema-team
      changes:
        - addCheckConstraint:
            tableName: inventory_item
            constraintName: ck_inventory_item_quantity_nonnegative
            constraintBody: "quantity >= 0"
~~~

With this change type, Liquibase can generate corresponding SQL for the DBMSs documented in that exact version. Do not assume auto-rollback works on every DBMS; declare or test rollback using supported mechanisms.

**Pros:** CHECK intent and constraint name appear clearly in metadata; convenient when multiple supported database engines are targeted. **Limitations:** depends on licensed features, version, DBMS support, and expressiveness of the change type.

### Approach C: Custom DBMS-Specific SQL

When a structured CHECK change type is unavailable or DBMS-specific syntax is needed, use **sql** or **sqlFile** inside the changeset. This gives direct control over executed SQL, though it is engine-specific and requires explicit rollback declarations.

PostgreSQL example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 2026-11-19-003
      author: schema-team
      dbms: postgresql
      comment: Constrain inventory quantity to be non-negative
      changes:
        - sql:
            sql: >
              ALTER TABLE public.inventory_item
              ADD CONSTRAINT ck_inventory_item_quantity_nonnegative
              CHECK (quantity >= 0)
      rollback:
        - sql:
            sql: >
              ALTER TABLE public.inventory_item
              DROP CONSTRAINT ck_inventory_item_quantity_nonnegative
~~~

This is a PostgreSQL changeset with matching SQL and rollback. If the project must also support MySQL, SQL Server, or Oracle, declare **semantically equivalent** implementations for each DBMS or choose a supported structured change type, rather than using `dbms: postgresql` alone and accidentally skipping the constraint in other environments.

**Pros:** flexible, expresses DBMS-specific DDL, supports features like `NOT VALID` on PostgreSQL. **Limitations:** requires manual verification of SQL, rollback, identifier syntax, quoting, and compatibility.

## 7. Decision Table for Choosing a Declaration Method

| Scenario | Option to Evaluate First | Points to Verify |
|---|---|---|
| New table, simple CHECK | Declare at table creation time if supported | Edition, CHECK attribute, constraint name, generated SQL |
| Existing table needing CHECK | `addCheckConstraint` when available | Feature tier, DBMS, existing data, rollback |
| Liquibase lacks suitable CHECK change type | Engine-specific `sql`/`sqlFile` | Syntax, `dbms` filter, rollback, testing on target DB |
| CHECK spans multiple columns in one row | Table-level constraint or `addCheckConstraint`/`sql` | NULL semantics, column types, deterministic expression |
| Large table needing deferred legacy validation | DBMS-specific DDL, e.g., PostgreSQL `NOT VALID` | New data must still be checked, timing of `VALIDATE` |
| System supports multiple DBMSs | Official change type if supported, or separate `dbms`-tagged changesets | Equivalent semantics on every DBMS |
| Rule requires uniqueness or foreign keys | `UNIQUE`/`FK`/unique index per goal | CHECK does not replace uniqueness or referential integrity |
| Rule requires reading multiple rows/tables | Data model redesign, another constraint, or suitable mechanism | Avoid forcing CHECK to do things it cannot guarantee |

This is a **decision framework**, not a guarantee that every statement runs across all versions. Within a project, document the baseline Liquibase and DBMS versions used for verification.

## 8. Naming Constraints for Change Governance

CHECK names should carry business meaning, remain stable, and be easy to grep in logs:

~~~text
ck_<table>_<meaning>
ck_order_item_quantity_positive
ck_order_item_unit_price_nonnegative
ck_purchase_order_total_nonnegative
ck_subscription_end_after_start
~~~

Benefits of explicit names:

- Easy to spot errors in application logs when `INSERT`/`UPDATE` violates a rule.
- Easy to query the database catalog to check whether the constraint exists and is valid.
- Easy to write rollbacks targeting the exact object.
- Easy to manage changes when a CHECK must be replaced with a new expression.

Do not casually rename constraints or edit already-executed changesets: Liquibase identifies changesets via **id, author, and changelog path**, and validates checksums. To modify a CHECK rule, add a new changeset explicitly representing the replacement or adjustment.

For long names, verify DBMS identifier length limits. In PostgreSQL, identifiers have a byte-length limit under default builds; overly long names can be truncated and cause confusion.

## 9. Checking Data Before Adding CHECK

**Important:** adding a CHECK to a table with existing data can fail immediately if the database validates existing rows and violations exist.

Suppose you want to add:

~~~sql
CHECK (total_amount >= 0)
~~~

On a nullable `total_amount` column, query to detect **rows with negative values**:

~~~sql
SELECT id, total_amount
FROM purchase_order
WHERE total_amount < 0;
~~~

If business rules also require the value to be present, check NULLs too:

~~~sql
SELECT id, total_amount
FROM purchase_order
WHERE total_amount IS NULL OR total_amount < 0;
~~~

These two queries are not equivalent, because **CHECK (total_amount >= 0) still accepts NULL**. If NULL must be forbidden, also apply `NOT NULL` or an explicit CHECK expression.

### Data Remediation Sequence

1. Audit the current schema: column types, nullability, default values, and existing constraints.
2. Define the CHECK expression and allowed value set per business rules.
3. Run violation-detection queries on a representative data clone.
4. Agree on remediation for bad data: update, remove, backfill, or route to manual handling.
5. Run backfills or data fixes in dedicated changesets, with verification and rollback plans.
6. Create the CHECK once data meets conditions, or use phased validation if supported by the DBMS.
7. Confirm the constraint is registered in the database and behaves properly.

**Never set `onFail: MARK_RAN` simply because data is not ready.** `MARK_RAN` can mark the changeset as applied without creating the constraint, hiding an unprotected rule in deployment history.

## 10. Example Safe Migration on a Table with Existing Data

Suppose **purchase_order** already has a `DECIMAL` `total_amount` column that must be guaranteed non-negative.

### Step 1: Audit Data Quality

~~~sql
SELECT COUNT(*) AS negative_count
FROM public.purchase_order
WHERE total_amount < 0;
~~~

Do not automatically reset negative values to 0 without business confirmation, as they might represent meaningful refunds or accounting adjustments.

### Step 2: Check Prerequisites Before DDL

When authoring the changeset, use changeset-level preconditions to halt if the table is missing or violating data exists:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 2026-11-19-004
      author: schema-team
      dbms: postgresql
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            schemaName: public
            tableName: purchase_order
        - sqlCheck:
            expectedResult: "0"
            sql: >
              SELECT COUNT(*)
              FROM public.purchase_order
              WHERE total_amount < 0
      changes:
        - sql:
            sql: >
              ALTER TABLE public.purchase_order
              ADD CONSTRAINT ck_purchase_order_total_nonnegative
              CHECK (total_amount >= 0)
      rollback:
        - sql:
            sql: >
              ALTER TABLE public.purchase_order
              DROP CONSTRAINT ck_purchase_order_total_nonnegative
~~~

This is a PostgreSQL example. **onFail: HALT** stops if preconditions fail; **onError: HALT** stops if preconditions cannot be evaluated. Ensure `total_amount` exists with the right type and the constraint name is not already used for another expression; this example does not replace full schema checks.

Preconditions reduce risk, though they do not completely eliminate race conditions between the check step and DDL execution when concurrent writes occur. DDL itself is where the database enforces the invariant.

### Step 3: Post-Deployment Verification

- Confirm the changeset is recorded in `DATABASECHANGELOG` with the expected outcome.
- Confirm the constraint name and expression actually appear in the catalog.
- Test valid and invalid `INSERT`/`UPDATE` values in a test database.
- Inspect application logs when the database rejects invalid data.
- Monitor locks, execution time, and transaction impact in the target environment.

## 11. Large Tables: Phased CHECK Addition with PostgreSQL

When a large table actively serves users, adding a CHECK while validating every existing row can be slow and disrupt operations. **PostgreSQL** supports adding a CHECK with **NOT VALID**, followed by **VALIDATE CONSTRAINT** in a separate step.

Example:

~~~sql
ALTER TABLE public.purchase_order
ADD CONSTRAINT ck_purchase_order_total_nonnegative
CHECK (total_amount >= 0) NOT VALID;
~~~

After adding the constraint with `NOT VALID`, PostgreSQL **enforces the CHECK rule on new or modified rows**, without yet certifying all legacy rows. Once old data has been audited/remediated, run:

~~~sql
ALTER TABLE public.purchase_order
VALIDATE CONSTRAINT ck_purchase_order_total_nonnegative;
~~~

You can split the two operations into two changesets to control each step and observe state:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 2026-11-19-005
      author: schema-team
      dbms: postgresql
      comment: Protect new writes while preparing legacy data validation
      changes:
        - sql:
            sql: >
              ALTER TABLE public.purchase_order
              ADD CONSTRAINT ck_purchase_order_total_nonnegative
              CHECK (total_amount >= 0) NOT VALID
      rollback:
        - sql:
            sql: >
              ALTER TABLE public.purchase_order
              DROP CONSTRAINT ck_purchase_order_total_nonnegative

  - changeSet:
      id: 2026-11-19-006
      author: schema-team
      dbms: postgresql
      comment: Verify all legacy data satisfies CHECK
      changes:
        - sql:
            sql: >
              ALTER TABLE public.purchase_order
              VALIDATE CONSTRAINT ck_purchase_order_total_nonnegative
~~~

For a changeset that only runs `VALIDATE`, **design rollback around deployment goals**: successful validation is not a standalone object easily reverted to `NOT VALID` with a simple standard command. Do not claim this changeset has a complete rollback. If a release rollback is needed, you may need to drop the constraint in a controlled operation or choose a forward fix depending on state and business requirements.

**NOT VALID does not mean the constraint ignores all data forever**, nor does it mean creation/validation is completely lock-free. Test on your PostgreSQL version, production-like data, and load; evaluate lock modes, duration, and deployment windows before applying.

## 12. DBMS Differences to Check

Popular database engines differ in how they declare, enforce, and alter CHECK constraints.

| Database Engine | Key Notes |
|---|---|
| **PostgreSQL** | Supports CHECK; offers `NOT VALID` and `VALIDATE CONSTRAINT` for phased rollouts; DDL often runs inside transactions |
| **MySQL** | CHECK enforced starting from versions 8.0.16+; older versions accepted syntax without enforcing it as expected |
| **SQL Server** | Supports CHECK and untrusted/unvalidated constraint management; verify trusted state in catalog after migration |
| **Oracle** | Supports CHECK and corresponding enable/validate modes; note Oracle-specific DDL and commit behaviors |
| **SQLite** | Supports CHECK at table creation; `ALTER TABLE` constraint additions are limited and may require table recreation |

These notes provide design guidance; **exact capabilities must be verified against your actual DBMS and Liquibase versions**. For example, never assume a SQL changelog using PostgreSQL's `NOT VALID` will run on MySQL or SQL Server.

For projects supporting multiple DBMSs, there are two main strategies:

1. **Structured change types** when supported by your Liquibase edition/version and DBMSs; verify generated SQL for each engine.
2. **Engine-specific SQL changesets** with `dbms` filters and semantically equivalent SQL. Ensure every supported DBMS has an active path enforcing the constraint.

Never ship a PostgreSQL-only changeset and treat the migration as complete on other engines if the data invariant is mandatory.

## 13. CHECK, Legacy Data, and the Expand-Contract Process

Tightening a CHECK constraint can break older application instances still writing data under legacy rules.

For example, the old application writes `status` in `NEW, PAID, CANCELLED`; the new release wants to restrict it to `NEW` and `PAID`. Removing `CANCELLED` too early causes un-upgraded application instances to hit write errors.

A safe sequence can be:

1. Audit all applications, jobs, and pipelines writing to the table.
2. Update application code to stop generating newly disallowed values.
3. Migrate and normalize legacy data per business rules.
4. Wait to confirm older versions have stopped writing.
5. Add or tighten the CHECK in a new migration.
6. Monitor queries, alerts, and application handling of constraint errors.

With rolling deployments, **application and schema compatibility** matters just as much as the correctness of an individual changeset.

## 14. Modifying or Dropping a Released CHECK

An existing CHECK is part of the data contract. When changes are needed, do not edit the originally deployed changeset; instead, create a new changeset.

A workflow to transition from constraint A to B:

1. Identify the current expression and desired new rule.
2. Check whether existing data violates B, plus impact on live application versions.
3. Design an engine-appropriate operation order: you may need to drop the old constraint then add the new one, or use another supported mechanism.
4. Design an explicit rollback: if reverting to the old expression, will data written while B was active still satisfy A?
5. Test on a database clone with realistic data, especially when tightening rules.
6. Preserve new changeset history; never overwrite old changesets or delete `DATABASECHANGELOG` history.

In PostgreSQL, a CHECK modification example might include:

~~~sql
ALTER TABLE public.inventory_item
DROP CONSTRAINT ck_inventory_item_quantity_nonnegative;

ALTER TABLE public.inventory_item
ADD CONSTRAINT ck_inventory_item_quantity_positive
CHECK (quantity > 0);
~~~

If existing rows have `quantity = 0`, adding the new constraint will fail. These two statements illustrate the transition logic, not a complete production script; define transactions, data cleanup, ordering, locks, and rollback before running.

**Do not use `clear-checksums` to bypass validation when an old changeset was edited.** Preserving history ensures fresh databases and upgraded databases follow the exact same sequence of changes.

## 15. Preconditions and the Risk of Wrong MARK_RAN Usage

Preconditions verify prerequisites before creating a CHECK, such as confirming the table exists, column type matches, and zero violating rows exist.

However, distinguish carefully:

- **HALT:** stops if a mandatory condition fails.
- **WARN:** logs a warning and proceeds with the change; suitable only for observational checks.
- **CONTINUE:** skips the changeset on this run while remaining eligible later; can leave a release missing a constraint.
- **MARK_RAN:** marks the changeset complete without executing its SQL; can easily mask a missing constraint or wrong expression.

If a constraint with the same name already exists, **do not automatically MARK_RAN**. First compare schema, table name, CHECK expression, and validation/enforcement status. A constraint with the right name but a different expression can let data violate the rule the application expects.

In PostgreSQL, inspect constraint metadata via the catalog:

~~~sql
SELECT n.nspname AS schema_name,
       t.relname AS table_name,
       c.conname AS constraint_name,
       c.convalidated,
       pg_get_constraintdef(c.oid) AS definition
FROM pg_constraint c
JOIN pg_class t ON t.oid = c.conrelid
JOIN pg_namespace n ON n.oid = t.relnamespace
WHERE n.nspname = 'public'
  AND t.relname = 'purchase_order'
  AND c.contype = 'c';
~~~

This is a **read-only** query for verifying constraints. Never rely on constraint name alone to conclude data is properly protected.

## 16. Understanding CHECK Rollback Correctly

Adding a CHECK and rolling back via **DROP CONSTRAINT** usually only **removes the data-protection rule**. It does not revert data to its pre-migration state.

Example:

~~~sql
ALTER TABLE public.purchase_order
DROP CONSTRAINT ck_purchase_order_total_nonnegative;
~~~

After dropping the constraint, the database may once again permit previously blocked values. No data is automatically restored or reverted by this command alone.

When authoring a rollback, answer:

- Does the dropped object match the exact constraint created by this changeset?
- If targeting multiple DBMSs, is the drop-CHECK syntax identical?
- When rolling back a release with multiple dependent changes, is the rollback order safe?
- If replacing constraint A with B, can we return to A after data was written under B?
- Is the constraint in a `NOT VALID` or partially unvalidated state?
- Is a forward fix safer than rollback due to incompatible data or application risk?

Liquibase may support auto-rollback for certain change types, but **do not assume every CHECK auto-rolls back reliably across all editions/DBMSs**. With custom SQL, declare rollback explicitly and verify the rollback SQL on the target database engine.

## 17. Verification Workflow in Spring Boot and CI/CD

Spring Boot can run Liquibase to update the schema at startup, or a project can execute migrations in an orchestrated CI/CD step. Either way, a new CHECK must be verified as a data contract.

Example Spring Boot configuration:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
~~~

Recommended deployment workflow:

1. **Business review:** does the CHECK expression have the right scope, NULL handling, and fit existing data?
2. **Support check:** do your Liquibase edition/version and DBMS accept the chosen change type/SQL?
3. **Legacy data:** query for violating rows, agree on backfills, and confirm remediation.
4. **Run validate and generate preview SQL:** inspect SQL against the exact DBMS rather than treating YAML as final proof.
5. **Test on fresh and historically populated DB clones:** test errors when adding CHECK and upgrade paths.
6. **Inspect actual constraint:** verify name, expression, enforcement/validation state, and rejection of invalid writes.
7. **Assess system load:** locks, data scans, DDL runtime, and transaction behavior per DBMS.
8. **Review rollback/forward fix:** define recovery if constraint creation or validation fails.
9. **Controlled deployment:** ensure multiple migration runners do not overlap.
10. **Post-verification:** compare `DATABASECHANGELOG` against database state and monitor application errors.

Common CLI commands once connection and changelog settings are provided:

~~~bash
liquibase validate
liquibase status --verbose
liquibase update-sql
liquibase update
liquibase history
~~~

**validate** checks issues Liquibase can detect statically; **status** lists pending changesets; **update-sql** previews SQL for review; **update** applies changes; **history** helps audit execution logs. They do not replace `INSERT`/`UPDATE` tests with valid and invalid values, nor do they prove runtime performance on production tables.

### Reviewer Checklist

- [ ] CHECK is genuinely better suited than NOT NULL, UNIQUE, FOREIGN KEY, or another constraint.
- [ ] Expression depends only on allowed data and has deterministic semantics.
- [ ] TRUE/FALSE/UNKNOWN logic and NULL cases have been checked.
- [ ] Constraint name is meaningful, stable, and conflict-free.
- [ ] Change type matches actual Liquibase edition/version and DBMS.
- [ ] Legacy data check results and remediation steps for violations are documented.
- [ ] Appropriate preconditions exist, preferring HALT when database state is uncertain.
- [ ] Previewed SQL has been reviewed, especially for engine-specific `sql`/`sqlFile`.
- [ ] Tested on both an empty database and one with prior `DATABASECHANGELOG` history.
- [ ] Constraint verified in catalog after application.
- [ ] Locking, scanning, table scale, and phased rollout options evaluated.
- [ ] Rollback or forward fix designed and verified.

## 18. Hands-On Scenario

### Problem Statement

An ordering application has a `purchase_order` table with columns:

~~~text
id              BIGINT, primary key
status          VARCHAR(20), NOT NULL
total_amount    DECIMAL(18, 2), NOT NULL
created_at      TIMESTAMP, NOT NULL
paid_at         TIMESTAMP, nullable
~~~

Business requirements:

1. `total_amount` cannot be negative.
2. `status` must be one of `NEW, PAID, CANCELLED`.
3. If `status` is `PAID`, `paid_at` must have a value.
4. If `paid_at` is present, it must not be earlier than `created_at`.
5. The table holds millions of rows with concurrent application versions running.

### Proposed Analysis

Separate named CHECK constraints can be designed:

~~~sql
CHECK (total_amount >= 0)

CHECK (status IN ('NEW', 'PAID', 'CANCELLED'))

CHECK (status <> 'PAID' OR paid_at IS NOT NULL)

CHECK (paid_at IS NULL OR paid_at >= created_at)
~~~

`NOT NULL` on `total_amount`, `status`, and `created_at` must be declared independently. The fourth CHECK assumes `created_at` is required; if `created_at` were nullable, add corresponding checks.

A deployment plan:

1. Audit negative `total_amount`, out-of-list `status`, `PAID` missing `paid_at`, and `paid_at` earlier than `created_at`.
2. Investigate and correct data per business rules rather than blindly resetting all bad rows to a default.
3. Ensure running applications no longer write violating rows.
4. Use a structured CHECK change type if supported by edition/version/DBMS, or appropriate SQL DDL.
5. On PostgreSQL with a large table, consider `NOT VALID` first, then clean legacy data and run `VALIDATE CONSTRAINT` in a monitored step.
6. Test database write behavior for every valid and invalid case.
7. Monitor `DATABASECHANGELOG` history and verify constraints in the catalog.
8. Prepare rollback or forward fix and assess the impact of disabling constraints.

### Self-Check Questions

- If `total_amount` allows NULL, does `CHECK (total_amount >= 0)` automatically forbid NULL? **No**.
- Does `CHECK (status IN (...))` replace `UNIQUE(status)`? **No**; multiple rows are allowed to share the same status.
- Can CHECK be used to verify `customer_id` exists in the `customer` table? **Not appropriate**; use FOREIGN KEY.
- When violating legacy data exists, should you `MARK_RAN` the CHECK changeset? **No**, unless another equivalent constraint was proven and reviewed; here the rule is still missing.
- If a CHECK already ran on staging, should you edit that changeset directly to add a new status? **No**; create a new changeset.
- If the DBMS accepts the CHECK declaration without enforcing it, is a passing `validate` sufficient proof? **No**; verify behavior on the actual database.

## 19. Key Takeaways

**CHECK** is suited for database-level enforcement of row conditions such as numeric bounds, status sets, ratios, and inter-column relationships. However, CHECK only rejects **FALSE** expressions; **UNKNOWN** caused by NULL must be handled intentionally via `NOT NULL` or explicit logic.

In Liquibase, declaration depends on context: CHECK can go in the table definition if supported; **addCheckConstraint** can be used when permitted by version/edition; or **sql/sqlFile** when direct DBMS syntax control is needed. Always verify availability rather than assuming all Liquibase editions and database engines are compatible.

A reliable CHECK migration requires **correct expressions, clear constraint names, legacy data checks, reviewed SQL, real catalog/behavior verification, a rollback plan, and stable changeset history**. When multiple environments or application versions run concurrently, design quality and rollout discipline matter just as much as the constraint-creation syntax itself.
