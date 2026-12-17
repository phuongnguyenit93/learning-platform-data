# Metadata, Data Dictionary, and System Catalog

In a Database Management System (DBMS), storing records is only part of the job. The DBMS also needs to know **which table a record belongs to, what type each column has, how tables relate to one another, which constraints must be enforced, and who is permitted to access what**. That information describing the data is *metadata*. A DBMS stores most of its technical metadata in the *system catalog*; humans and tools can interpret and enrich its meaning through a *data dictionary* and a *data catalog*.

This lesson belongs to the **Database Management Systems** chapter of the **DATABASE_FUNDAMENTALS** module. The concepts below provide a foundation for reading table structures, keys, and integrity constraints; studying normalization, SQL, transactions, and indexes; and identifying data sources before connecting to or operating a data warehouse.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **business data** from **metadata** and identify common types of metadata.
2. Explain the roles of a **data dictionary**, **system catalog**, and **data catalog**, and recognize where the terms overlap.
3. Look up tables, columns, data types, keys, constraints, and indexes using DBMS lookup interfaces.
4. Use metadata to verify schemas, understand SQL errors, assess change impact, and support data governance.
5. Recognize the limitations of metadata: access permissions, freshness, business meaning, and differences across DBMSs.

## 2. What Is Metadata?

**Data** represents facts or values to be stored—for example, an order with ID `105`, belonging to customer `12`, with total amount `450000`. **Metadata** describes the structure, meaning, provenance, or management of that data.

Consider an e-commerce system with an `orders` table:

| Item | Example | Category |
|---|---|---|
| Order ID `105` | Specific value in a row | Data |
| Total amount `450000` | Specific value in a row | Data |
| Table name `orders`, column name `total_amount` | Structural description | Metadata |
| Type `NUMERIC(12,2)` on `total_amount` | Type and precision rule | Metadata |
| `total_amount >= 0` | Integrity rule | Metadata |
| "Total amount before refunds, in VND" | Business definition | Metadata |
| When the table was last updated | Operational information | Metadata |

Key point: metadata **is not limited to column names or table structures**. Field descriptions, data owners, sensitivity classifications, data sources, and change history can all be metadata.

### 2.1. Common Categories of Metadata

| Category | Description | Example |
|---|---|---|
| **Technical / structural** | How the system organizes and validates data | Database, schema, table, column, data type, primary key (PK), foreign key (FK), `NOT NULL`, index |
| **Business** | How users understand and use the data | "Active customer", revenue calculation formula, unit of measurement, business owner |
| **Operational** | Status and processing history of data | Data load timestamp, pipeline status, storage statistics, update time |
| **Provenance and governance** | Where data comes from, where it goes, and what rules govern its use | Source system, transformation lineage, sensitivity level, retention period, access permissions |

These categories can overlap: for instance, a `SELECT` privilege is both technical DBMS information and part of governance. Not every DBMS automatically captures full business metadata or cross-system lineage; those parts typically require additional documentation and tooling.

### 2.2. Metadata at Different Levels

Metadata exists across levels from **database → schema → table / collection → column / field → constraints / indexes → access permissions**. At the data warehouse or integration layer, metadata also describes **datasets, target tables, transformations, ingestion jobs, and consumers**.

For example, to understand the `orders.customer_id` column, knowing it has type `BIGINT` is not enough: you need to know it references `customers.customer_id`, whether `NULL` is permitted, what it means in the business, and whether it is published for other teams to use.

## 3. Data Dictionary, System Catalog, and Data Catalog

These three concepts are closely related, yet they typically answer different questions.

| Concept | Question Typically Answered | Typical Contents | How Maintained |
|---|---|---|---|
| **Data dictionary** | "What does this field mean and how should it be used?" | Field names, types, definitions, value domains, validation rules, units, owners | Updated by the DBMS or data stewards; may live in documentation tables, wikis, or dedicated tools |
| **System catalog** | "How does the DBMS currently define and manage this object?" | Schemas, tables, columns, constraints, indexes, views, roles, permissions, internal DBMS info | Primarily written and updated by the **DBMS** when DDL / admin commands run |
| **Data catalog** | "What datasets does the organization have, where are they, and should I use them?" | Dataset inventory, descriptions, owners, classification tags, quality, lineage, links to sources | Harvested from multiple systems and enriched with business governance |

**Terminology note:** In some books and DBMS products, *data dictionary* is used almost synonymously with *system catalog*, especially when referring to the structural metadata store maintained by the DBMS. In data governance practice, a *data dictionary* also includes business definitions that the system catalog does not inherently know. Context matters—do not treat these three terms as always representing three completely separate components.

### 3.1. System Catalog: The DBMS's Technical Source of Truth

When an application executes a `CREATE TABLE` statement, the DBMS must record the structure to parse SQL, verify data types, enforce constraints, and plan queries. The system catalog supplies the information for these tasks.

In relational DBMSs, the system catalog is typically exposed via **system tables / views**. For example:

- PostgreSQL has relations in `pg_catalog` such as `pg_class` (relations), `pg_attribute` (attributes/columns), `pg_constraint` (constraints), along with convenient lookup views.
- Many DBMSs support SQL-standard `information_schema` views for querying common metadata.
- Other DBMSs provide their own views or commands, such as SQL Server's system views or MySQL's `SHOW` commands / `information_schema`.

The DBMS **owns and protects** internal metadata; applications should query through supported interfaces rather than modifying system tables directly. Metadata is also not synonymous with all operational state: buffer caches, optimizer statistics, and job statuses may reside in separate mechanisms.

### 3.2. Data Dictionary: Adding "Meaning" to "Structure"

A data dictionary can describe the same column across two layers:

| Field | Technical Description | Business Definition / Usage Rules |
|---|---|---|
| `customers.email` | `VARCHAR(255)`, `NOT NULL`, `UNIQUE` | Contact email; personal data requiring view and export access controls |
| `orders.customer_id` | `BIGINT`, `NOT NULL`, FK to `customers` | Customer who owns the order |
| `orders.total_amount` | `NUMERIC(12,2)`, `CHECK (total_amount >= 0)` | Order total; must specify clearly whether taxes/discounts are included |
| `orders.created_at` | `TIMESTAMPTZ`, has default value | Timestamp when the order was created; must standardize time zone for display and reporting |

Whether taxes are included cannot be inferred from `NUMERIC(12,2)` alone. Two columns named `revenue` in two different systems do not necessarily use the same formula either.

### 3.3. Data Catalog: A Cross-System View

An enterprise might run PostgreSQL for transactions, a NoSQL system for events, object storage for files, and a data warehouse for reporting. A data catalog helps users **find the right dataset** across multiple sources.

A data catalog typically supports searching by name/topic, finding owners, viewing business definitions, classifying sensitive data, and tracing data movement. Features like cross-system lineage, quality scoring, or access approval workflows depend on the product and integration level and are not automatically present in every data catalog.

### 3.4. How They Connect in a Workflow

```mermaid
flowchart TD
    A["DDL statement: create or alter table"] --> B["DBMS updates system catalog"]
    B --> C["Query metadata via information_schema / system views"]
    C --> D["Data dictionary: business descriptions and rules"]
    C --> E["Data catalog: harvests and indexes datasets"]
    D --> E
    E --> F["Users search, verify, and consume data"]
```

The diagram illustrates a **conceptual** flow: syncing documentation or a data catalog from a DBMS is usually performed by a separate process and may lag behind. Schema changes in the DBMS do not automatically update all business descriptions.

## 4. Hands-On Example: Declaring a Schema and Reading Metadata

The SQL examples in this section use **PostgreSQL**. The ideas apply to other relational DBMSs, though syntax and available views may differ.

### 4.1. Create Two Tables with Keys and Constraints

```sql
CREATE TABLE public.customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE
);

CREATE TABLE public.orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES public.customers(customer_id),
    total_amount NUMERIC(12,2) NOT NULL CHECK (total_amount >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Technically, the DBMS needs to know:

- `customers.customer_id` and `orders.order_id` are **primary keys**; each row has a unique identifier.
- `orders.customer_id` is a **foreign key**; values must reference a valid customer unless the structure/rules are altered.
- `total_amount` must be non-negative; `created_at` cannot be `NULL` and has a default value.
- Primary keys and `UNIQUE` constraints in PostgreSQL are backed by corresponding indexes; do not assume every foreign key automatically gets an index on the referencing column in the child table.

These definitions are recorded by the DBMS as metadata. Once the tables are created successfully, you can query them without reading actual order rows.

### 4.2. Find Existing Tables

```sql
SELECT table_schema, table_name, table_type
FROM information_schema.tables
WHERE table_schema = 'public'
  AND table_type = 'BASE TABLE'
ORDER BY table_name;
```

`information_schema.tables` presents information about tables and views visible to the current session. `table_type = 'BASE TABLE'` filters for base tables; omit this condition if you want to inspect other object types supported by the view.

### 4.3. Inspect Column Names, Types, and Nullability

```sql
SELECT ordinal_position,
       column_name,
       data_type,
       is_nullable,
       column_default
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'orders'
ORDER BY ordinal_position;
```

The expected output lists `order_id`, `customer_id`, `total_amount`, and `created_at` in declaration order. `is_nullable = 'NO'` indicates the column disallows `NULL`; `column_default` may show the default expression depending on the column type and DBMS. Identity columns have dedicated metadata in `information_schema.columns` such as `is_identity`, so you should not rely solely on `column_default` to identify auto-generated ID mechanisms.

### 4.4. Inspect Keys and Constraints

```sql
SELECT tc.constraint_name,
       tc.constraint_type,
       kcu.column_name
FROM information_schema.table_constraints AS tc
LEFT JOIN information_schema.key_column_usage AS kcu
       ON kcu.constraint_catalog = tc.constraint_catalog
      AND kcu.constraint_schema = tc.constraint_schema
      AND kcu.constraint_name = tc.constraint_name
      AND kcu.table_schema = tc.table_schema
      AND kcu.table_name = tc.table_name
WHERE tc.table_schema = 'public'
  AND tc.table_name = 'orders'
ORDER BY tc.constraint_type, tc.constraint_name, kcu.ordinal_position;
```

This query returns constraint names and types, such as `PRIMARY KEY`, `FOREIGN KEY`, or `CHECK`. For `CHECK`, `column_name` may be `NULL` because `key_column_usage` does not describe check predicate expressions. For composite keys, a single constraint can appear across multiple rows, one per column. To read full `CHECK` expressions or complex foreign key column mappings, you must query additional DBMS-specific views.

### 4.5. Inspect Indexes and Privileges (PostgreSQL-Specific)

```sql
SELECT indexname, indexdef
FROM pg_catalog.pg_indexes
WHERE schemaname = 'public'
  AND tablename = 'orders'
ORDER BY indexname;
```

`pg_catalog.pg_indexes` provides index definitions as SQL text. Indexes relate to how the DBMS executes queries, but **an index's existence does not guarantee every query will use it**; the optimizer also relies on statistics and cost estimates.

```sql
SELECT grantee, privilege_type
FROM information_schema.role_table_grants
WHERE table_schema = 'public'
  AND table_name = 'orders'
ORDER BY grantee, privilege_type;
```

Results of privilege queries depend on the connected role, visible privileges, and PostgreSQL's grant mechanics. It is not a guaranteed exhaustive summary of **all** effective access paths (such as role inheritance or row-level security policies). When auditing security, review roles, effective grants, and related policies together.

### 4.6. Attach Descriptions to Help Others Understand Meaning

PostgreSQL lets you store comments in metadata:

```sql
COMMENT ON TABLE public.orders
IS 'Orders generated in the sales system';

COMMENT ON COLUMN public.orders.total_amount
IS 'Order total amount; unit VND. Cross-check tax/discount rules with business documentation.';
```

```sql
SELECT obj_description('public.orders'::regclass) AS table_description;
```

Comments keep documentation close to the technical schema. However, `COMMENT` does not enforce business rules, data quality, or access classifications; never store secrets inside metadata descriptions.

## 5. `information_schema` and DBMS-Specific System Catalogs

### 5.1. Why Start with `information_schema`?

`information_schema` is an SQL-standardized set of metadata views convenient for common tasks like listing tables, columns, keys, and constraints. These views typically apply **permission-based visibility filtering**, so two accounts may receive different lists.

An advantage is relatively good portability across certain DBMSs. However, **support levels and exact details are not completely uniform**: certain objects, data types, index properties, partitioning, or product-specific features are not fully represented in the standard views.

### 5.2. When to Use Product-Specific Catalogs?

When detailed information unavailable in `information_schema` is needed, administrators query the DBMS's native metadata interfaces. In PostgreSQL, common examples include `pg_catalog.pg_indexes`, `pg_catalog.pg_constraint`, `pg_catalog.pg_class`, and functions that format object definitions.

Example inspecting estimated row counts from PostgreSQL statistics:

```sql
SELECT n.nspname AS schema_name,
       c.relname AS table_name,
       c.reltuples::BIGINT AS estimated_rows
FROM pg_catalog.pg_class AS c
JOIN pg_catalog.pg_namespace AS n
  ON n.oid = c.relnamespace
WHERE n.nspname = 'public'
  AND c.relname = 'orders'
  AND c.relkind = 'r';
```

`estimated_rows` is an **estimate** based on statistics; it may be stale or even negative if the table has never been analyzed; do not use it in place of `SELECT COUNT(*)` when an exact point-in-time row count is required. For partitioned tables, you must also check how the DBMS stores statistics per partition.

### 5.3. Do Not Confuse the Three Levels: "Catalog", "Schema", and "Table"

In SQL organization, a **catalog** can be a namespace containing schemas, while a schema contains tables, views, and other objects. The column `table_catalog` appears in many `information_schema` views. How "catalog" maps to "database" varies across DBMSs. Consequently, **a catalog in the SQL namespace sense** is also not the exact same thing as a **data catalog** used for cross-source data discovery and governance.

## 6. Using Metadata in Development and Operations

### 6.1. Understanding and Fixing Schema Errors

Suppose a query fails because the application sends column name `order_total` while the table actually uses `total_amount`. Instead of guessing, you can query `information_schema.columns` to verify column names, types, default values, and nullability. For foreign key errors, inspecting constraints identifies the referenced table and related rules.

### 6.2. Assessing Impact Before Making Changes

When renaming or dropping a column, metadata helps locate **views, constraints, indexes, and dependencies within the same DBMS**. However, reports, applications, ETL jobs, or external systems may reference that column through dynamic SQL, configuration files, or APIs; the system catalog cannot know all of those. You must combine source-code search, documentation, pipelines, data catalog/lineage, and real testing.

Example schema change:

```sql
ALTER TABLE public.orders
ADD COLUMN order_status VARCHAR(20) DEFAULT 'pending';
```

After the migration completes and commits per the DBMS's transactional behavior, re-query `information_schema.columns` to confirm the new column. At the same time, update the data dictionary to document valid values and business meaning. On large or heavily accessed tables, assess locking impact, compatibility with running application versions, and deployment rollout plans before running DDL.

### 6.3. Supporting Connectivity and Data Discovery

A BI tool or application can read metadata to learn which tables can be queried, which column types map to charts, and which keys suggest relationships between tables. A data dictionary helps analysts pick the right columns and avoid misinterpreting units or metric formulas.

### 6.4. Supporting Quality Control and Governance

Metadata serves as input for detecting drift between actual and expected structures: missing required columns, changed types, dropped FKs, or broadened permissions. However, metadata showing "a constraint exists" **does not mean** all data is business-valid. For example, `CHECK (total_amount >= 0)` does not verify that discounts were deducted properly.

## 7. Metadata in Non-Relational Databases

NoSQL does not have one uniform metadata model across all products. Document, key–value, graph, and wide-column DBMSs organize schemas and constraints in their own ways.

For example, in a document database like MongoDB, administrators can inspect **collections, indexes, and schema validation settings**. A collection allowing flexible documents still maintains metadata about the collection and its indexes; exact field structures may vary across documents unless the application or DBMS enforces appropriate validation rules.

```javascript
// Example in MongoDB Shell, inside the currently selected database:
db.getCollectionInfos({ name: "orders" });
db.orders.getIndexes();
```

These two commands return collection and index metadata, **not** a complete, guaranteed-accurate list of every field name that has ever appeared across all documents. With unstructured or semi-structured data, a business data dictionary and application-level schema rules become even more important.

Therefore, when comparing relational and non-relational DBMSs, ask: what metadata does the system expose, which constraints are actually enforced, which descriptions exist only in the application, and is there a way to detect structural drift?

## 8. Process for Building and Maintaining a Reliable Data Dictionary

A useful data dictionary must be accurate enough for someone to answer "What does this field mean?" and close enough to reality to avoid bad decisions.

1. **Inventory objects:** collect databases, schemas, tables/collections, columns, data types, keys, and constraints from supported metadata interfaces.
2. **Attach business meaning:** clearly define fields, units, valid domains, validity conditions, formulas, and usage examples. Prioritize critical fields such as identifiers, monetary amounts, timestamps, and statuses.
3. **Assign ownership:** identify the person/team responsible for updating definitions; classify data requiring access controls or retention limits.
4. **Link sources and data flows:** document where data originates, where it syncs, and transformation steps if reliably collectible.
5. **Sync with schema changes:** treat schema updates and metadata updates as parts of the same release; detect drift via automated checks where possible.
6. **Review periodically:** reconcile definitions against the actual DBMS and re-verify with business owners, especially after migrations or reporting changes.

Example of a minimal data dictionary entry:

| Attribute | Example Value |
|---|---|
| Object | `public.orders.total_amount` |
| Type / constraints | `NUMERIC(12,2)`, `NOT NULL`, non-negative value |
| Meaning | Order total amount per product accounting rules |
| Unit | VND |
| Source | Order management service |
| Owner | Order operations team |
| Sensitivity level | Determined by organization's data classification policy |
| Verification needed | Whether tax and discounts are included; refund handling status |

In this example, the last two items represent **information requiring confirmation**, which must not be inferred as fact from table structure alone.

## 9. Common Misconceptions and Safety Principles

| Misconception | Accurate Understanding |
|---|---|
| "Metadata is just table structure." | Metadata also includes business meaning, permissions, lineage, and operational information. |
| "A data dictionary is always a system table." | Sometimes it is another name for the system catalog; in practice it also includes separately managed business documentation. |
| "Having a column named `revenue` tells you how revenue is calculated." | You need a formal definition and formula; technical metadata is not enough. |
| "Every DBMS supports `information_schema` identically." | The standard provides a common interface, but support levels and details vary. |
| "Row count estimates in the catalog are exact counts." | Statistics can be stale, missing, or only estimates. |
| "The system catalog lists all data used across the entire organization." | A system catalog generally describes only objects inside that DBMS, filtered by account permissions. |
| "Checking the catalog alone is enough to audit permissions and security." | You must inspect roles, effective grants, access control policies, and related systems as well. |

Principles when querying metadata:

- **Read only through public, supported interfaces.** Never manually edit internal catalog tables to "tweak" a schema; use DDL and migration tools.
- **Apply least privilege.** Querying metadata can also reveal sensitive table names, structures, or data layouts.
- **Distinguish actual state from estimates.** Statistics, business descriptions, cached metadata, or data catalog syncs may lag behind the current schema.
- **Specify DBMS and version when using vendor-specific SQL.** PostgreSQL `pg_catalog` queries cannot be expected to run unchanged on MySQL or SQL Server.
- **Do not substitute schema checks for business verification.** Types and constraints only enforce what has been explicitly modeled.

## 10. Practice Exercise

**Scenario.** An analytics team receives the `orders` table and wants to calculate total order value per customer. They only know the table name and do not yet know its relationship to `customers` or the meaning of `total_amount`.

**Tasks:**

1. List at least **three technical details** to check before writing a `JOIN`.
2. List at least **two business questions** that cannot be answered from column names and types alone.
3. Choose the right place to look up each piece of information: system catalog, data dictionary, or data catalog.
4. Suppose a new column `order_status` appeared after a migration but is missing from older documentation. Describe how to verify and update it.

<details>
<summary>Reference Guide</summary>

1. Check the data type and nullability of `orders.customer_id`; the FK referencing `customers.customer_id`; and the PK of `customers`. You can also check indexes, constraints, and whether related records exist.
2. "Does total amount already subtract discounts?", "Are cancelled/refunded orders included?", and "Which currency is used?" are business questions requiring confirmation.
3. Query the system catalog / `information_schema` for structure and constraints; consult the data dictionary for metric definitions; use the data catalog to find sources, owners, and related datasets.
4. Re-read `information_schema.columns` to verify the live column; review the migration, document allowed values of `order_status`, and add descriptions to the data dictionary / data catalog.

</details>

## 11. Summary

- **Metadata** is data describing the structure, meaning, state, and management of data.
- The **system catalog** helps the DBMS store and provide technical truth about the objects it manages.
- The **data dictionary** explains fields and usage rules; it can combine technical metadata with business definitions.
- The **data catalog** supports dataset discovery and governance across a broader scope than a single DBMS.
- Check `information_schema` first for general questions; query DBMS-specific metadata when deeper details are needed, and always verify permissions, freshness, and compatibility.

Mastering these concepts helps learners accurately read relational and non-relational schemas, understand keys and constraints, write correct SQL, and manage data changes responsibly.
