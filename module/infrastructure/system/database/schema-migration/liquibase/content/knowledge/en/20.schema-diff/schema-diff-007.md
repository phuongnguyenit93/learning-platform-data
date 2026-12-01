# Filtering Schemas, Object Types, and Comparison Scope in Liquibase

When using Liquibase to compare two databases, diff output can contain hundreds of discrepancies: system tables, extension-created schemas, archive tables, internal views, indexes, and environment-specific objects. Without defining scope beforehand, the team can easily miss important changes in a sea of results or generate a changelog with unintended side effects.

This lesson belongs to the **Schema Diff** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module scope covers managing schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration.

This lesson focuses on **selecting schemas, object types, and the object set to compare** when using Liquibase **diff** and **diff-changelog**. The goal is not to make the diff report as short as possible, but to make results accurately answer the exact engineering question at hand.

After this lesson, you will be able to:

1. Distinguish database, catalog, schema, and default schema within comparison scope.
2. Identify the **reference database** and **target database** accurately without reversing direction.
3. Choose schemas to compare on each side, even when schema names differ.
4. Limit object types using **diff-types** and filter objects with **include-objects / exclude-objects** as supported by your version.
5. Understand diff limitations regarding data, privileges, routines, extensions, and DBMS-specific features.
6. Read diff reports, verify excluded objects, and generate `diff-changelog` safely.
7. Build repeatable comparison workflows in CI/CD and across multiple environments.

## 1. Why Must Comparison Scope Be Controlled?

A real-world database rarely contains only business tables created by the application. It may hold:

- The application's default schema.
- Schemas for auditing, reporting, or integrations.
- Schemas belonging to extensions and administration tools.
- Temporary, staging, or archive tables.
- Views, materialized views, sequences, functions, procedures, and triggers.
- Objects manually created by a DBA.
- Liquibase metadata tables such as **DATABASECHANGELOG** and **DATABASECHANGELOGLOCK**.
- Environment-specific or tenant-specific objects.

Comparing everything unfiltered creates noisy reports. Filtering too tightly risks skipping a critical column or constraint.

**Comparison scope is part of the test definition.** Concluding "the two databases have no differences" is meaningful only when you know exactly which schemas, object types, and include/exclude rules were applied.

### 1.1. Three Core Filtering Axes

| Axis | Question | Example |
|---|---|---|
| **Schema scope** | Which namespaces are compared on reference and target? | `public`, `app`, `reporting` |
| **Object type scope** | Which object types matter? | `tables`, `columns`, `indexes`, `views` |
| **Object name scope** | Which specific objects are included or excluded? | only table `orders`, skip `*_archive` tables |

These three axes complement each other. Selecting schema **public** does not mean comparing only tables; that schema may still contain views, sequences, routines, and other object types depending on the DBMS and Liquibase capabilities.

## 2. Distinguishing Database, Catalog, and Schema

Before filtering, understand the namespaces used by your DBMS.

| Concept | General Meaning | Example |
|---|---|---|
| **Database** | A connected database unit | `orders_prod` |
| **Catalog** | Higher-level namespace or metadata collection per DBMS | catalog in certain DBMSs |
| **Schema** | Namespace holding tables, views, routines, and objects | `public`, `sales`, `reporting` |
| **Object** | A specific object inside a schema | `sales.orders`, `sales.idx_orders_created` |

Hierarchy differs across PostgreSQL, MySQL, Oracle, and SQL Server. For example:

- PostgreSQL has separate databases, each containing multiple schemas such as `public` and `reporting`.
- MySQL often treats database and schema nearly synonymously in many operations.
- SQL Server has databases and schemas like `dbo`, `sales`.
- Oracle ties schemas to users and the objects owned by them.

Therefore, never copy parameter names verbatim or assume one DBMS's namespace model applies to another without verification.

### 2.1. Default Schema Can Change Results

If no schema is explicitly specified, the tool may use the connection's or Liquibase configuration's **default schema**. Two connections pointing to the same database with different default schemas can produce different comparison scopes.

Before running diff, verify:

- Actual database/service.
- Username.
- Default schema.
- Liquibase metadata schema.
- Schemas to compare.
- System schemas to exclude.

Never infer the target schema from a Spring Boot profile name or a changelog directory name.

## 3. Reference and Target Determine Comparison Direction

Liquibase diff takes two inputs:

- **Reference:** authoritative source or desired state to compare against.
- **Target:** database being compared against reference.

For instance, the team wants to know if production differs from the approved standard schema in staging:

~~~text
Reference: reviewed standard schema
Target:    production under inspection
~~~

If you want to generate a changelog bringing target closer to reference, direction matters critically. **diff-changelog** builds changes from differences in the configured reference/target direction. Swapping the two sides can generate a changelog in the opposite direction.

### 3.1. Connection Example

Illustrative syntax:

~~~bash
liquibase \
  --reference-url="jdbc:postgresql://reference.internal:5432/orders_model" \
  --reference-username="schema_reader" \
  --url="jdbc:postgresql://target.internal:5432/orders" \
  --username="schema_reader" \
  diff
~~~

Supply passwords from a secret manager or protected configuration; never write them directly on the command line or in logs.

Here reference is **orders_model** and target is **orders**. When reading results, always ask which side is missing the described object. Never see a table name in the output and automatically assume target must create it.

### 3.2. How to Remember `diff-changelog` Direction

Suppose:

- Reference has table **orders**.
- Target does not yet have table **orders**.

Diff may report the table exists in reference and not in target. `diff-changelog` in this direction can generate a changeset so **target** gains the corresponding table.

If reference and target are swapped, the generated changelog may describe the reverse operation. Therefore, before generating a changelog, write down explicitly: **"I want to bring target closer to the reference state."**

## 4. Filtering Schemas on Both Sides

Liquibase supports configuring schemas to compare via schema parameters for reference and target. Common CLI flags include:

- **--reference-schemas**: schemas to inspect on reference.
- **--schemas**: schemas to inspect on target.

Availability and exact option names must be confirmed against your Liquibase version. Some versions or command modes may configure namespaces differently.

Example:

~~~bash
liquibase \
  --reference-url="jdbc:postgresql://reference.internal:5432/orders_model" \
  --url="jdbc:postgresql://target.internal:5432/orders" \
  --reference-schemas=app,reporting \
  --schemas=app,reporting \
  diff
~~~

This example aims to compare schemas **app** and **reporting** on both sides. If the two databases use different schema names, configure appropriate mapping/matching rather than assuming two different names will automatically be treated as the same namespace.

### 4.1. Different Schema Names on Reference and Target

Suppose:

~~~text
Reference: orders_model.app
Target:    orders_prod.sales
~~~

Business-wise, both schemas may hold the same data model under different namespace names. Before comparing, verify whether Liquibase supports schema mapping in your current configuration/version.

Do not automatically rename objects or schemas in output to force the report to look clean. Determine:

- Which schema is the authoritative source.
- Which schema is the target.
- Whether differing names are intentional.
- Whether the tool treats them as separate namespaces.
- Whether `diff-changelog` emits unexpected CREATE/DROP statements.

### 4.2. Liquibase Metadata Schema Is Not a Business Schema

The **DATABASECHANGELOG** and **DATABASECHANGELOGLOCK** tables may reside in a dedicated metadata schema. When comparing application schemas, you typically do not want them treated as business objects.

However, do not exclude them via an overly broad filter if the goal is specifically inspecting Liquibase configuration itself. Scope must match the inspection question, not a blind "always ignore metadata schema" rule.

## 5. Filtering by Object Type with `diff-types`

After selecting schemas, you can restrict **object types** compared by Liquibase. The common option is **--diff-types** with a comma-separated list.

Illustrative example:

~~~bash
liquibase \
  --reference-url="jdbc:postgresql://reference.internal:5432/orders_model" \
  --url="jdbc:postgresql://target.internal:5432/orders" \
  --reference-schemas=app \
  --schemas=app \
  --diff-types=tables,columns,primarykeys,foreignkeys,indexes,uniqueconstraints,views,sequences \
  diff
~~~

Valid object type lists and exact names depend on Liquibase version, edition, and DBMS. Check **help** and version-specific docs before automating.

### 5.1. Commonly Inspected Object Types

| Type | Verification Question |
|---|---|
| **tables** | Which tables are missing or different? |
| **columns** | Do datatypes, nullability, defaults match? |
| **primarykeys** | Do primary keys have the right columns and setup? |
| **foreignkeys** | Are referential relationships complete? |
| **uniqueconstraints** | Are uniqueness rules present? |
| **indexes** | Do indexes have the right names, columns, and attributes? |
| **views** | Are views defined and up to date? |
| **sequences** | Do sequences exist with matching settings? |
| **stored logic/routines** | Are functions, procedures, or DB-stored logic supported for comparison? |
| **data** | Should data be compared within supported scope? |

Not every version or DBMS supports every type. Some objects may be detected while only a subset of attributes is compared. Read support docs and verify output on real databases.

### 5.2. Why Choose Object Types Explicitly?

Suppose the goal is checking only table structures in a pull request. You can select tables, columns, primary keys, foreign keys, and indexes. Privilege, routine, or data changes fall outside that question.

Conversely, if the goal is a comprehensive audit, omitting views or sequences can hide significant discrepancies. Never use an overly narrow `diff-types` list and then conclude **the entire schema is identical**.

## 6. Filtering Objects with `include-objects` and `exclude-objects`

Beyond schemas and object types, Liquibase can support filtering by **object name/identifier** via parameters such as:

- **--include-objects**
- **--exclude-objects**

These filters typically use expressions/patterns following syntax supported by the version. Check documentation for your exact version, especially how object type, schema name, and delimiters are specified.

Illustrative example:

~~~bash
liquibase \
  --reference-url="jdbc:postgresql://reference.internal:5432/orders_model" \
  --url="jdbc:postgresql://target.internal:5432/orders" \
  --schemas=app \
  --reference-schemas=app \
  --include-objects="table:orders,table:order_item" \
  diff
~~~

The intent is focusing solely on two key tables if your version's include filter syntax accepts that expression. **This is an illustrative pattern to verify**, not a guarantee of uniform syntax across every Liquibase release.

Exclude example:

~~~bash
liquibase \
  --schemas=app \
  --reference-schemas=app \
  --exclude-objects="table:.*_archive" \
  diff
~~~

The intent is excluding tables ending in `_archive` from comparison scope, provided your version's pattern syntax and object naming support it as expected.

### 6.1. How Do Include and Exclude Differ?

| Filter | Goal |
|---|---|
| **include-objects** | Include only objects matching the condition in scope |
| **exclude-objects** | Exclude objects matching the condition from scope |

When combining both, check precedence and interaction rules for your Liquibase version. Never assume include always overrides exclude or vice versa without verifying.

### 6.2. Consequences of Overly Broad Patterns

Example:

~~~text
table:.*order.*
~~~

This could match all of:

- `orders`
- `order_item`
- `order_audit`
- `archived_order`
- `reporting_order_summary`

If you only want **orders** and **order_item**, use a tighter pattern in supported syntax. Always inspect diff results and cross-check the actual object list before generating a changelog.

### 6.3. Do Not Filter Just Because Output Has Many Differences

If archive tables or reporting schemas show unexpected differences, the question to answer is **whether those differences fall inside managed scope**. Filtering them out with `exclude-objects` can hide real drift.

Record the reason each object group was excluded, the approver, and a review expiration date if the exception is only temporary.

## 7. Combining Schema, `diff-types`, and Object Filters

All three filtering axes can be used together.

Goal example: inspect only tables and indexes in schema **app**, skipping archive tables.

~~~bash
liquibase \
  --reference-url="jdbc:postgresql://reference.internal:5432/orders_model" \
  --url="jdbc:postgresql://target.internal:5432/orders" \
  --reference-schemas=app \
  --schemas=app \
  --diff-types=tables,columns,indexes,primarykeys,foreignkeys \
  --exclude-objects="table:.*_archive" \
  diff
~~~

Before running in CI, verify:

1. Schema **app** exists on both sides.
2. Reference and target point in the right direction.
3. `diff-types` are supported.
4. The archive pattern matches only the intended tables.
5. No critical business object is inadvertently excluded.
6. Diff output displays the expected object set.

**Actual scope is the intersection of applied conditions under Liquibase's rules**, though filter ordering details and namespace handling must be verified with your installed version.

## 8. Distinguishing Object Filters from Preconditions and Changelog Filters

These operate at different layers:

| Mechanism | Where Does It Act? | Purpose |
|---|---|---|
| **diff schema/object filters** | During comparison operations | Choose which objects enter the diff report |
| **context / label filter** | When Liquibase selects changesets to execute or evaluate | Select migration subsets |
| **precondition** | Before a changeset executes/evaluates per command | Check schema/data assumptions |
| **dbms** | Select changesets by database type | Prevent running incompatible SQL on a DBMS |

Excluding an object from diff does not mean the changeset creating it is excluded from `update`. Conversely, label filters do not automatically restrict diff to tables tagged with those labels.

**Never use diff filters as an update safeguard.** Diff and update are two separate operations.

## 9. Default Schema, Liquibase Schema, and Business Schemas

Erroneous diff results more often stem from namespace configuration than from the objects themselves.

PostgreSQL example:

~~~text
Database: orders
  public
    orders
    customer
  reporting
    customer_summary
  liquibase_meta
    DATABASECHANGELOG
    DATABASECHANGELOGLOCK
~~~

Roles:

- **public/app/reporting**: business or integration schemas.
- **liquibase_meta**: where Liquibase metadata lives if configured separately.
- **default schema**: default schema used by the connection or Liquibase when an object omits a schema name.
- **reference schema/target schema**: schema scope chosen for each side of the diff.

If reference has default schema **app** while target has default schema **public**, a command that omits schemas can produce unexpected results.

### 9.1. Avoid Inconsistent `schemaName` Usage

In a changelog:

~~~yaml
- createTable:
    schemaName: app
    tableName: orders
    columns:
      - column:
          name: id
          type: bigint
~~~

If diff is restricted to **public**, `app.orders` falls outside scope. That does not mean Liquibase is unaware the table exists; it simply lies outside the comparison question.

### 9.2. Should the Metadata Schema Be Compared?

If the goal is comparing business schemas, Liquibase metadata is usually excluded from the same scope. If the goal is auditing Liquibase operational setup, inspect metadata tables, permissions, and schema configuration separately.

Never exclude `liquibase_meta` from diff and simultaneously conclude **the entire database is synchronized**. Conclusions must state their scope.

## 10. System Objects and Extension-Created Schemas

Many DBMSs have system or extension schemas/catalogs. For example, PostgreSQL has system schemas like **pg_catalog** and **information_schema**; some extensions create their own schemas.

Within an application, not every schema belongs to migration scope. Yet you should not exclude every schema outside `public` without inventorying them first.

Approach:

1. List all schemas and their owners.
2. Identify DBMS-created schemas.
3. Identify extension/tool-created schemas.
4. Identify application- or DBA-managed schemas.
5. Set scope based on ownership and deployment responsibility.
6. Document exclusion reasons and separate checks if needed.

An extension schema may hold functions or types your application depends on. Excluding it from diff does not mean you can skip that dependency when provisioning a fresh database.

## 11. Object Types That Diff May Not Compare Completely

A diff report is not always a complete inventory of all metadata. Depending on DBMS and version, limits may exist for:

- Triggers and stored logic.
- Function/procedure bodies.
- Packages or modules.
- Materialized views.
- Partitioning and partition bounds.
- Synonyms, extensions, and custom types.
- Privileges, roles, grants, and owners.
- Tablespaces, storage options, and physical attributes.
- Specialized indexes such as partial, expression, operator class, or online options.
- Check constraints with complex expressions.
- Current sequence values.
- Data outside supported data-diff scope.

If critical objects are unsupported, inspect them using catalogs or DBMS-specific scripts. Never interpret **diff reported no differences** as **all objects are completely identical**.

### 11.1. Data and Schema Are Two Separate Scopes

Schema diff focuses on structure. When data comparison is needed, specify datatypes, tables, keys, normalization, and safety bounds.

For instance, transactional data naturally differs between staging and production; comparing every row creates noisy reports or leaks sensitive info. Typically compare only **reference data** or approved datasets.

## 12. Choosing Object Types to Answer Specific Questions

No single `diff-types` list fits every scenario.

| Question | Possible Scope Selection |
|---|---|
| Are tables/columns identical? | `tables`, `columns` |
| Are constraints complete? | `primarykeys`, `foreignkeys`, `uniqueconstraints`, and supported types |
| Do indexes differ? | `indexes` |
| Are views up to date? | `views` |
| Are sequences configured properly? | `sequences` |
| Did routines change? | stored logic types if version supports, plus catalog checks |
| Does the entire business schema differ? | Verified broad set of object types |
| Does reference data differ? | `data` and specified tables, if supported by version/config |

A specific question should drive a specific filter, and the report must explicitly state excluded scope. For example: "Diffed tables/columns/indexes in `app`; excluded data, grants, and stored logic."

## 13. Example: Comparing Only `orders` and `order_item` Tables

Suppose the reference database is the approved schema model and target is staging. The team wants to inspect only two core tables in this release.

CLI pattern:

~~~bash
liquibase \
  --reference-url="jdbc:postgresql://reference.internal:5432/orders_model" \
  --url="jdbc:postgresql://staging.internal:5432/orders" \
  --reference-schemas=app \
  --schemas=app \
  --diff-types=tables,columns,primarykeys,foreignkeys,indexes \
  --include-objects="table:orders,table:order_item" \
  diff
~~~

Before using, verify object filter syntax on your exact Liquibase version. If the include pattern syntax does not match the supported format, the tool may error or select an unintended scope.

After running, review:

- Whether the report includes only `orders` and `order_item`.
- Whether foreign keys between the two tables entered scope.
- Whether indexes and constraints appear completely.
- Whether dependencies pointing to excluded third tables were missed.
- Whether schema and object names match expected casing/quoting.

**Note:** selecting only two tables can lose context for foreign keys referencing a third table. If relationships are part of the question, widen include scope or inspect dependencies separately.

## 14. Example: Excluding Archive Tables While Comparing Other Objects

A system stores archives in the same `app` schema:

~~~text
app.orders
app.order_item
app.orders_2024_archive
app.orders_2025_archive
app.customer
~~~

If the goal is comparing active application structures, the team can exclude archive tables confirmed outside the deployment contract:

~~~bash
liquibase \
  --reference-schemas=app \
  --schemas=app \
  --exclude-objects="table:.*_archive" \
  diff
~~~

Still verify:

- Whether the pattern matches only tables or other object types too.
- Whether any views or routines depend on archive tables.
- Whether archive tables need to be created in fresh environments.
- Whether archive data falls under retention or audit requirements.

If a fresh database must also recreate archive schemas, excluding them from application diff may make sense for a specific check, while another test must verify fresh provisioning.

## 15. Generating `diff-changelog` After Constraining Scope

**diff-changelog** creates a changelog from differences between reference and target. Before running, schema scope, `diff-types`, and object filters must be locked down.

Example:

~~~bash
liquibase \
  --reference-url="jdbc:postgresql://reference.internal:5432/orders_model" \
  --url="jdbc:postgresql://target.internal:5432/orders" \
  --reference-schemas=app \
  --schemas=app \
  --diff-types=tables,columns,primarykeys,foreignkeys,indexes,views \
  --exclude-objects="table:.*_archive" \
  --changelog-file=db/changelog/generated/target-to-reference.yaml \
  diff-changelog
~~~

Intent: produce a changelog to bring target closer to reference within the chosen scope. Output option names and commands can vary by version; confirm via help and version documentation.

### 15.1. Do Not Run the Generated Changelog Immediately

`diff-changelog` output is a **draft requiring review**. It may:

- Emit CREATE/DROP/ALTER based on observed differences.
- Omit unsupported attributes.
- Generate DBMS-dependent SQL.
- Order changes in a way needing dependency adjustments.
- Lack sufficiently safe rollbacks.
- Produce structurally valid changes that are business-wrong.

Before `update`, review every changeset, precondition, SQL statement, rollback, and data impact.

### 15.2. `diff-changelog` Can Propose Dropping Objects

If reference lacks a table that target has, `diff-changelog` in target-to-reference alignment can emit a change dropping that table on target. That may fit a schema-sync goal while destroying data.

Never generate a changelog from production and apply it solely because diff output looks plausible. Every DROP/DELETE or destructive change needs approval and a backup/forward-fix plan.

## 16. Object Filtering Does Not Replace Reading the Diff Report

An exact filter can still produce wrong results if reference/target, schema mapping, or object naming is misconfigured.

When reading the report, record:

- Reference and target databases.
- Schemas on each side.
- `diff-types` used.
- Include/exclude patterns.
- Liquibase version and DBMS version.
- Unsupported or excluded object types.
- Total compared objects if reported by the tool.
- Key differences by category.
- Accepted differences and their rationale.

A report reading merely **No differences found** without documented comparison scope is weak evidence.

## 17. Scope and Schema Mapping When Names Differ

A common issue when comparing databases with different standardized schema names:

~~~text
Reference: app.orders
Target:    sales.orders
~~~

If the goal is comparing the structure of two logically equivalent namespaces, check **schema mapping** capabilities or reference/target schema parameters in your Liquibase version.

Do not simply pass:

~~~text
--reference-schemas=app
--schemas=sales
~~~

and assume Liquibase automatically treats `app` and `sales` as the same logical schema. Depending on the tool, they may be compared as two distinct namespaces or fail to map as expected.

Test on a tiny database containing one table, one index, and one constraint to verify behavior before running across the full schema.

### 17.1. Distinguishing Schema Selection from Schema Mapping

- **Selection:** choosing which schemas enter comparison.
- **Mapping:** defining which reference schema corresponds to which target schema.

These two are not the same. An option that selects schemas does not necessarily map them. If your Liquibase version lacks needed mapping support, you may need to standardize schema names in a test database or use supplementary tools/checks.

## 18. Case Sensitivity, Quoting, and Object Names

DBMSs handle casing and quoted identifiers differently.

PostgreSQL example:

~~~sql
CREATE TABLE public.orders (...);
CREATE TABLE public."OrderHistory" (...);
~~~

Names **orders** and **"OrderHistory"** follow different casing rules. When filtering objects with regex/patterns, understand how Liquibase reads names and how the DBMS normalizes identifiers.

Check:

- Whether names are quoted.
- Whether object names contain uppercase letters or special characters.
- Whether the pattern filter is case-sensitive in the implementation.
- Whether schema/object names require regex escaping.
- Whether catalog output displays normalized names.

Never write a broad regex assuming quoted names will always match the exact spelling you see in SQL.

## 19. Access Privileges Affect Diff

Liquibase can only compare metadata that the connecting user has privileges to read and the driver/DBMS exposes.

If a user cannot see an object, diff cannot reflect it properly. A "no differences" result can happen because:

- The reference user lacks metadata privileges.
- The target user lacks catalog read privileges.
- A schema is outside the search path or scope.
- Views/functions are hidden by permissions.
- The driver returns incomplete metadata.

Use a principal with read privileges on the compared schemas on both sides, without granting DDL privileges for diff-only runs.

### 19.1. Do Not Use Differing Users Without Documenting It

If reference uses an admin user while target uses a restricted application user, comparison may inspect different sets of objects. For reliable conclusions, use equivalent metadata read privileges or explicitly document privilege differences.

## 20. Filtering System Schemas and Internal Objects

Certain non-application schemas can still influence results. Examples:

- PostgreSQL: `pg_catalog`, `information_schema`, and extension schemas.
- SQL Server: system schemas and tool-created schemas.
- Oracle: system or product schemas.
- MySQL: system and metadata databases.

Do not include all system schemas in application diff. Nor should you exclude so broadly that you skip extension schemas your application depends on.

Build an ownership list:

| Schema | Owner | In Application Diff? | Separate Check |
|---|---|---|---|
| `app` | Application team | Yes | Liquibase diff |
| `reporting` | Data team | Depends on goal | Separate diff |
| `liquibase_meta` | Platform team | Usually no | Separate metadata check |
| `extension_x` | DBA/platform | Depends on dependency | Check extension/version |
| system schemas | DBMS | Not in application diff | Monitor via DBMS tools |

This is an example classification, not a default rule for every organization.

## 21. Data Diff: When Should Data Enter Scope?

Some Liquibase versions/editions and configs support data comparison for suitable tables and keys. If using **data** in `diff-types`, define:

- Which tables are compared.
- Which primary/unique keys match rows.
- Which data counts as reference data.
- Which columns should be ignored or normalized.
- Whether sensitive data is involved.
- How row order and datatypes are compared.
- Whether performance or volume limits apply.

Never compare entire production transactional tables against staging and treat every difference as a defect. Those two environments hold different operational data by design.

### 21.1. Compare Only Data with a Stable Contract

Better candidates:

- Standard country or currency catalogs.
- Shared status-code lookup tables.
- System configuration tables managed via migrations.

Poor candidates for direct data diff without policy:

- Customer transactions.
- Audit logs.
- Personal data.
- Continuously mutating event tables.

With sensitive data, use only synthetic/anonymized datasets and approved access controls.

## 22. Diff and Legacy Database Baselining

When onboarding a legacy database, define diff scope before using **generate-changelog**, **diff**, or **diff-changelog**.

A workflow:

1. Inventory schemas and ownership.
2. Select managed business schemas.
3. Choose object types to manage with Liquibase.
4. Intentionally exclude system/internal objects.
5. Run `generate-changelog` or build a baseline.
6. Diff reference/target in the established direction.
7. Investigate every discrepancy.
8. Only once the baseline is equivalent, run `changelog-sync`.

**`changelog-sync` does not replace diff.** It does not verify that current tables/columns/indexes match the changelog; it only records changesets within the command's scope.

### 22.1. Do Not Skip Objects Just Because Liquibase Struggles to Compare Them

If specialized functions, triggers, or indexes are not fully diffed, inspect them via catalog/DDL scripts and route them through a dedicated review process. A baseline can combine Liquibase change types and DBMS-specific custom SQL, provided both fresh and legacy databases are tested.

## 23. Integrating into CI/CD

A diff pipeline can act as a quality gate before merging or deploying.

~~~text
1. Pick reference and target intentionally.
2. Verify database/schema and users on both sides.
3. Load schema scope configuration.
4. Choose diff-types matching the inspection question.
5. Apply include/exclude object filters.
6. Run diff.
7. Archive report alongside scope metadata.
8. Review critical differences.
9. If generating diff-changelog, review all SQL and rollbacks.
10. Run validate, update-sql, and test on an isolated database.
~~~

### 23.1. Do Not Turn Diff into a Blind Gate

A pipeline can fail on any difference, but only reasonably if:

- Reference is a stable standard artifact/schema.
- Target is a controlled database.
- Filters do not omit required objects.
- Intentional differences are governed via a reviewed allowlist.
- Output is reproducible under the same Liquibase version/driver.

If each environment has valid custom extension schemas, a strict "diff must be empty" gate will fail repeatedly on false positives. Clearly separate shared schema from environment-specific extensions.

### 23.2. Archiving Comparison Evidence

Store:

- Redacted reference/target identifiers.
- Liquibase version and DBMS/driver.
- Schema lists for both sides.
- `diff-types`.
- Include/exclude patterns.
- Diff results.
- Commit hash or changelog artifact.
- Timestamp, pipeline run ID, and approver.
- Object types not compared.

Never store passwords or sensitive row data inside diff artifacts.

## 24. Common Issues and How to Investigate

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Diff reports too many schemas | Schema not constrained or wrong default schema | Confirm endpoint/default schema and set explicit schema scope |
| Important table missing from output | Schema/table excluded by filter or lacking privileges | Check schema list, include/exclude, and catalog privileges |
| Diff reports all objects differ when schema names differ | Reference/target not mapped as expected | Verify schema mapping; test on a tiny database |
| Diff reports no differences yet objects actually differ | Object type unselected/unsupported or invisible to user | Expand `diff-types`, inspect catalog and permissions |
| `diff-changelog` generates DROP TABLE | Wrong reference/target direction or schema scope | Stop, verify direction, and review data impact |
| Include filter misses target tables | Regex/object filter syntax mismatches version | Check help/docs, test simpler pattern |
| Exclude pattern drops too much | Regex too broad or matches wrong object type | Tighten pattern, cross-check object list |
| Diff unstable across runs | Concurrent schema edits or differing filters | Snapshot/freeze changes, pin configuration |
| Views/routines missing | Incomplete object type support or missing privileges | Check catalog and DBMS-specific scripts |
| Only Liquibase metadata differs | Metadata schema included in scope | Separate metadata schema from business diff if appropriate |
| Data differs excessively | Operational data included in data diff | Limit to reference data and approved tables |
| `diff-changelog` SQL fails on target | Incompatible DBMS dialect or feature | Review SQL, test on exact DBMS/driver |
| Output lacks specialized index details | Driver/DBMS does not expose full attributes | Inspect catalog/DDL and add separate tests |
| Pipeline diff fails despite valid change | No allowlist/extension policy | Classify differences and manage exceptions with review |

## 25. Hands-On Exercise: Restricting Diff to the `app` Schema

**Context:** two test PostgreSQL databases:

~~~text
Reference database: orders_model
Target database:    orders_test

Each database contains:
  app.orders
  app.order_item
  app.customer
  reporting.customer_summary
  liquibase_meta.DATABASECHANGELOG
~~~

Requirement: inspect only table and index structures in schema **app**, ignoring `reporting` and `liquibase_meta` in this diff exercise.

### 25.1. Verify Connections and Schemas

Run on each database using its corresponding connection:

~~~sql
SELECT
    current_database() AS database_name,
    current_schema() AS current_schema,
    current_user AS connected_user;
~~~

List schemas:

~~~sql
SELECT schema_name
FROM information_schema.schemata
ORDER BY schema_name;
~~~

Confirm schema **app** exists and the user can read metadata.

### 25.2. Run Scoped Diff

CLI template (verify options against your project's Liquibase version):

~~~bash
liquibase \
  --reference-url="jdbc:postgresql://reference.internal:5432/orders_model" \
  --url="jdbc:postgresql://target.internal:5432/orders_test" \
  --reference-schemas=app \
  --schemas=app \
  --diff-types=tables,columns,primarykeys,foreignkeys,indexes \
  diff
~~~

### 25.3. Read Results

Record:

- Which tables were compared?
- Are any columns missing or mismatched in type?
- Do primary keys/foreign keys match?
- Are any indexes missing or differently defined?
- Did `reporting` views appear? If not, does that match the required scope?
- Did `DATABASECHANGELOG` appear? If not, is that because the metadata schema lies outside scope?

### 25.4. Extend the Check

Run a separate diff for schema **reporting** selecting **views** if supported. Compare outputs to see why a diff scoped to `app` cannot prove `reporting` is synchronized.

**Do not run `diff-changelog` and auto-update** in this exercise. The goal is learning how to control scope and read reports.

## 26. Advanced Exercise: Testing Include/Exclude

**Context:** schema `app` contains:

~~~text
orders
order_item
orders_2024_archive
orders_2025_archive
customer
~~~

Requirements:

1. Include only `orders` and `order_item`.
2. Compare tables, columns, indexes, and foreign keys.
3. Run a second pass excluding tables with the `_archive` suffix.
4. Cross-check the actual object list against diff results.
5. Document which differences were filtered out and why.

Illustrative commands:

~~~bash
liquibase \
  --reference-schemas=app \
  --schemas=app \
  --diff-types=tables,columns,indexes,foreignkeys \
  --include-objects="table:orders,table:order_item" \
  diff
~~~

And:

~~~bash
liquibase \
  --reference-schemas=app \
  --schemas=app \
  --exclude-objects="table:.*_archive" \
  diff
~~~

Confirm object filter syntax on your exact Liquibase version. After running, never rely solely on "diff succeeded"; verify the intended object set was selected.

## 27. Self-Check Questions

**1. Why restrict schemas before running diff?**

To compare the exact business namespaces and avoid noise from system, extension, or metadata schemas outside your goal.

**2. How do reference and target differ?**

Reference is the authoritative baseline; target is the database evaluated against reference. Direction governs `diff-changelog` meaning.

**3. What roles do `--schemas` and `--reference-schemas` serve?**

They specify schemas included in scope on target and reference respectively, as supported by your version.

**4. Does selecting schema `app` mean comparing only tables?**

No. A schema can hold many object types; add `diff-types` to constrain types.

**5. Does `diff-types` guarantee every object attribute is compared?**

No. Coverage depends on DBMS, driver, version, and object type.

**6. How do `include-objects` and `exclude-objects` differ?**

Include keeps only matching objects in scope; exclude removes matching objects from scope.

**7. Should all archive tables always be excluded?**

Only after confirming archives lie outside the tested contract and have separate management if needed.

**8. Does a zero-difference diff prove two entire databases are identical?**

No. It only proves equivalence within the schemas, object types, filters, and metadata the tool could compare.

**9. Why not run `diff-changelog` immediately after diff?**

Because output requires reviewing reference/target direction, generated SQL, dependencies, rollbacks, and DROP/ALTER risks.

**10. Do context/label filters replace object filters?**

No. Context/label filters select changesets; object filters select objects in diff operations.

**11. Should you use a user lacking catalog privileges to diff production?**

Not if you want comprehensive conclusions. Use appropriate metadata read privileges on both sides or clearly document permission limits.

**12. What if reference and target use different schema names?**

Verify supported mapping mechanisms; merely specifying two schemas does not automatically make Liquibase treat them as equivalent.

## 28. Checklist Before Accepting a Diff Report

- [ ] Reference and target explicitly documented, not reversed.
- [ ] Hosts/databases/services verified on both sides.
- [ ] Usernames and metadata read privileges sufficiently equivalent.
- [ ] Default schema and Liquibase metadata schema confirmed.
- [ ] Schema scope for reference and target explicitly declared.
- [ ] If schema names differ, schema mapping tested.
- [ ] `diff-types` aligned with the question and supported by the version.
- [ ] Include/exclude patterns tested against the actual object list.
- [ ] No business tables/constraints/indexes accidentally excluded.
- [ ] System/extension schemas classified by ownership.
- [ ] Data diff used only on approved datasets.
- [ ] Unsupported object types covered by separate checks.
- [ ] Diff results read in the `reference/target` direction.
- [ ] Never concluded full-schema equivalence from a partial scope.
- [ ] `diff-changelog` reviewed before update, especially DROP/DELETE/ALTER.
- [ ] SQL and rollbacks tested on target DBMS/driver.
- [ ] CI/CD archives scope config, versions, artifacts, and reports.
- [ ] Every ignored difference has a rationale and owner.
- [ ] No secrets or sensitive data stored in diff logs/artifacts.

**Conclusion:** A Liquibase diff report is trustworthy only when scope is clearly defined: **which database is reference, which is target, which schemas are selected, which object types are compared, and which objects are included/excluded**. Overly broad filtering creates noise; overly narrow filtering hides drift. Pin scope configuration, verify permissions and DBMS support, read results in the right direction, and review `diff-changelog` before applying. Schema comparison then becomes a repeatable, high-value verification step in legacy database onboarding, migration reviews, and CI/CD.
