# Uniqueness Scope: System-Wide, Per Organization, or Per Relationship

A project management platform serving multiple companies may encounter three requirements that all use the phrase **"must not duplicate"**:

- Each **organization** has an identifier so the system locates the right organization.
- Two different organizations **are allowed to create projects** with the same code `WEB`, yet **within the same organization** there cannot be two projects with that code.
- A user can belong to multiple organizations, yet **each organization–user pair** can only be recorded once in the memberships table.

These three rules have **three different uniqueness scopes**. Placing `UNIQUE` on the wrong set of columns can cause the database to accidentally reject valid data or permit duplicate data that breaks business logic. This matters even more in multi-tenant applications, where key and link definitions also affect data isolation.

This lesson belongs to the **Keys and Identifiers** chapter in the **DATABASE_FUNDAMENTALS** module. Its content connects the relational model, tables, primary keys, foreign keys, integrity constraints, basic SQL, indexes, and concurrency handling to answer the question: **across what set of objects must a value be unique?**

After this lesson, you can:

- Distinguish **global identifiers**, **per-organization uniqueness**, and **per-relationship uniqueness**.
- Design `PRIMARY KEY`, `UNIQUE`, and composite keys matching each scope.
- Prevent foreign keys from accidentally linking records between two different organizations.
- Recognize the impact of `NULL`, casing, soft deletes, concurrent transactions, and distributed systems on uniqueness rules.
- Choose technical and business keys, and test duplicate-data scenarios.

## 1. "Unique" Must Always Specify a Scope Set

Concise definition: a tuple of values is **unique within a record set** if no two distinct records in that set share that tuple under the chosen comparison rules.

Example system with projects:

| organization_id | project_id | code | name |
| ---: | ---: | --- | --- |
| 10 | 501 | WEB | Website bán hàng |
| 10 | 502 | CRM | Quản lý khách hàng |
| 20 | 503 | WEB | Trang giới thiệu |
| 20 | 504 | CRM | Theo dõi khách hàng |

Three different observations can be made:

1. **`project_id` is unique across the whole table:** values `501`, `502`, `503`, and `504` are all distinct.
2. **`code` is not unique across the whole table:** `WEB` appears twice because it belongs to two different organizations.
3. **The pair `(organization_id, code)` is unique:** in organization 10 there is only one `WEB` project; in organization 20 there is likewise only one `WEB` project.

In this case, the accurate business rule is:

> No two distinct projects may have **the same `organization_id` and the same `code`**.

This is uniqueness of a **pair of attributes**, not of `code` alone.

### Three Common Scopes

| Scope | Compared Objects | Tuple Requiring Uniqueness | Example |
| --- | --- | --- | --- |
| **System-wide** | All objects in the managed system space | `user_id`, `order_id`, or `organization_slug` | No two accounts share the same system ID. |
| **Per organization (tenant)** | Records belonging to **the same organization** | `(organization_id, project_code)` | Two companies can both use `WEB`; within one company they cannot. |
| **Per relationship / link** | Pairs or tuples of related objects | `(organization_id, user_id)` or `(student_id, course_id)` | One person cannot have two identical membership records in the same organization. |

"System-wide unique" must be understood within the **controlled database and allocation scope**. A `UNIQUE` constraint on a single table **does not automatically guarantee** values will not collide across other independent databases, geographic regions, shards, or services.

## 2. Primary Keys, Candidate Keys, and Uniqueness Constraints

In the relational model, a **candidate key** is a minimal attribute set capable of uniquely identifying a tuple under data rules. One candidate key is chosen as the **primary key (PK)**; other candidate keys can become **alternate keys**.

In SQL, common mechanisms are:

- **`PRIMARY KEY`:** main identifier of a row; key columns cannot be `NULL` and the tuple of values must be unique.
- **`UNIQUE`:** enforces uniqueness of a column or column tuple. Combine with `NOT NULL` if every component must be present per the candidate-key model.
- **`FOREIGN KEY`:** ensures referencing values correspond to an eligible key in the parent table; **does not** make values in the child table unique.
- **Composite key:** a key spanning multiple columns, such as `(organization_id, code)`. Individual columns may repeat as long as the **combined tuple** does not repeat.

Examples:

```sql
-- Unique across the entire projects table:
PRIMARY KEY (project_id)

-- Unique per organization:
UNIQUE (organization_id, code)

-- Unique per organization-user relationship pair:
PRIMARY KEY (organization_id, user_id)
```

**Careful:** `UNIQUE (organization_id, code)` does not mean both columns are independently unique. It neither forbids one organization from having many projects nor forbids many organizations from using the same project code.

### Technical Keys and Business Keys

A **surrogate key** like `project_id` is generated to identify records stably; a **business/natural key** like `organization_id + code` expresses the user's rule.

Both can coexist:

```sql
CREATE TABLE projects (
    project_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    organization_id BIGINT NOT NULL,
    code VARCHAR(40) NOT NULL,
    name VARCHAR(200) NOT NULL,
    CONSTRAINT uq_projects_organization_code
        UNIQUE (organization_id, code)
);
```

This is a PostgreSQL example; the foreign key to organizations will be added in the full schema in the next section.

Benefits of two key layers:

- `project_id` remains stable even if project `code` changes from `WEB` to `WEB-V2`.
- `UNIQUE (organization_id, code)` still enforces "each organization has only one project per code."
- The application can look up by business code while preserving internal links by ID.

**No single key fits every domain.** When choosing keys, assess mutability, uniqueness scope, referencing style, historical data, and behavior when moving across organizations.

## 3. System-Wide Scope: Where Must IDs Differ?

If the system manages all organizations in one database, you can use:

```sql
CREATE TABLE organizations (
    organization_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    slug VARCHAR(80) NOT NULL UNIQUE,
    name VARCHAR(200) NOT NULL
);
```

Here:

- `organization_id` is the primary key identifying each organization in the table.
- `slug` is a code for URLs or lookups, such as `acme`; `UNIQUE` prevents two organizations from sharing the same `slug` within the table.
- `name` is not required to be unique: two companies can share the same display name.

Suppose two organizations simultaneously try to register `slug = 'acme'`. When the constraint is enforced, the DBMS allows only data satisfying uniqueness, even if both requests arrive nearly concurrently.

**System-wide does not mean worldwide.** `organization_id = 10` in database A does not automatically differ from `organization_id = 10` in database B. If IDs must be unique across multiple independent sources, design an appropriate ID-generation and allocation-domain strategy.

### Auto-Increment IDs, UUIDs, and Distributed IDs

| Option | Strengths | Considerations |
| --- | --- | --- |
| **Auto-increment / identity / sequence ID** | Compact, readable, generally index-friendly in a single DBMS. | Allocation scope is the sequence manager; independent databases/shards can generate identical numbers. Does not guarantee gapless sequences. |
| **UUID** | Can be generated without a central counter; collision risk is very low if properly generated. | Wider than integers; impacts storage/indexes; **very low probability is not mathematical proof of zero collisions**. |
| **Time/node-structured ID** | Can offer relative time ordering or distributed allocation. | Requires node ID management, clock-skew handling, counter overflow, and collision checks. |
| **User-chosen business code** | Memorable, can appear in UIs or contracts. | Mutable, collision-prone, or casing-sensitive; requires normalization and proper constraints. |

Even when using UUIDs or a distributed ID-generation algorithm, **a uniqueness constraint where data is stored remains a vital safeguard**. Also, an ID appearing hard to guess **does not replace access control checks**.

## 4. Per-Organization Scope: Multi-Tenant Model

In a multi-tenant application, the same project code `WEB` is valid in Company A and Company B, yet cannot duplicate inside the same company.

Illustrative PostgreSQL schema:

```sql
CREATE TABLE projects (
    project_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    organization_id BIGINT NOT NULL
        REFERENCES organizations(organization_id),
    code VARCHAR(40) NOT NULL,
    name VARCHAR(200) NOT NULL,

    CONSTRAINT uq_projects_organization_code
        UNIQUE (organization_id, code),

    -- Add a composite candidate key so child tables can reference
    -- both organization and project via a composite foreign key.
    CONSTRAINT uq_projects_organization_project
        UNIQUE (organization_id, project_id)
);
```

Note: This is a **complete replacement for the example in section 2**, not an instruction to run two `CREATE TABLE projects` statements back-to-back. Use the full version when practicing.

Some valid rows:

| project_id | organization_id | code |
| ---: | ---: | --- |
| 501 | 10 | WEB |
| 502 | 10 | CRM |
| 503 | 20 | WEB |

Inserting another `(organization_id = 10, code = 'WEB')` is rejected by `uq_projects_organization_code`. Inserting `(20, 'WEB')` before project 503 existed is valid because the **organizations differ**; after project 503 exists, inserting it again in organization 20 will also be rejected.

### Queries Must Carry the Right Scope

```sql
-- PostgreSQL: pass $1 and $2 as driver parameters.
SELECT project_id, code, name
FROM projects
WHERE organization_id = $1
  AND code = $2;
```

Writing only `WHERE code = 'WEB'` can return **multiple organizations** and risks data leakage if the application forgets tenant filtering.

The `organization_id` used for filtering must come from a **trusted authentication/authorization context**, never blindly trusting client-supplied values. Uniqueness constraints protect **data correctness**, not **who is permitted to view data**.

## 5. Per-Relationship Scope: Preventing Duplicate Links

One user can belong to many organizations; one organization can have many users. This is a **many-to-many (N–N)** relationship.

To represent it, use a **junction/association table**:

```sql
CREATE TABLE users (
    user_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    display_name VARCHAR(120) NOT NULL
);

CREATE TABLE organization_memberships (
    organization_id BIGINT NOT NULL
        REFERENCES organizations(organization_id),
    user_id BIGINT NOT NULL
        REFERENCES users(user_id),
    role VARCHAR(20) NOT NULL
        CHECK (role IN ('owner', 'admin', 'member')),

    CONSTRAINT pk_organization_memberships
        PRIMARY KEY (organization_id, user_id)
);
```

The composite primary key `(organization_id, user_id)` states that **each organization–user relationship pair has at most one membership record**.

| organization_id | user_id | role | Valid? |
| ---: | ---: | --- | --- |
| 10 | 7 | admin | Yes |
| 10 | 8 | member | Yes |
| 20 | 7 | member | Yes: same user, different organization |
| 10 | 7 | owner | **No if inserted as a new row**: duplicates pair `(10, 7)` |

To change user 7's role in organization 10, **update** the existing record instead of inserting a second membership row.

The rule "each member has only one role per organization" is a **design decision**. If the application allows **multiple concurrent roles**, you can use `membership_roles(organization_id, user_id, role)` with a three-column composite key, or another model matching business rules.

### 1–1 Links Also Use Uniqueness

Suppose each user has **at most one** extended profile:

```sql
CREATE TABLE user_profiles (
    user_id BIGINT PRIMARY KEY
        REFERENCES users(user_id),
    bio TEXT
);
```

`user_id` is both PK and FK. This guarantees at most one profile per user. It **does not** guarantee every user must have a profile; making profile creation mandatory must be handled separately.

### Junction Tables Hold Attributes of the Relationship Itself

`organization_memberships` holds `role` because a person's role **depends on the organization**. Storing a global `users.role` column could not represent user 7 being an admin in organization 10 while only a member in organization 20.

That is the telltale sign an attribute belongs in the **relationship table**: its value only makes sense when knowing **both sides of the link**.

## 6. Diagram of the Three Identification Scopes

```mermaid
erDiagram
    ORGANIZATIONS ||--o{ PROJECTS : "has"
    ORGANIZATIONS ||--o{ ORGANIZATION_MEMBERSHIPS : "includes"
    USERS ||--o{ ORGANIZATION_MEMBERSHIPS : "joins"
    PROJECTS ||--o{ TASKS : "contains"

    ORGANIZATIONS {
        bigint organization_id PK
        varchar slug UK
        varchar name
    }

    USERS {
        bigint user_id PK
        varchar display_name
    }

    PROJECTS {
        bigint project_id PK
        bigint organization_id FK
        varchar code
        varchar name
    }

    ORGANIZATION_MEMBERSHIPS {
        bigint organization_id PK,FK
        bigint user_id PK,FK
        varchar role
    }

    TASKS {
        bigint task_id PK
        bigint organization_id FK
        bigint project_id FK
        integer task_number
        varchar title
    }
```

The diagram shows cardinalities; **composite `UNIQUE`** rules such as `(organization_id, code)` and `(organization_id, project_id)` must be read alongside the DDL, because a single-column `UK` marker in a simple diagram cannot fully express multi-column constraint combinations.

From this diagram we can deduce:

- Each `organization_id` identifies one organization.
- One organization has many projects, each with a `code` **unique within the organization**.
- One user can belong to many organizations; the composite key prevents duplicating **membership pairs**.
- One project can have many tasks; if there is a display sequence `task_number`, it may need to be unique **within each project**.

## 7. Composite Foreign Keys Prevent Cross-Organization Links

Per-organization uniqueness is not enough to protect consistency. We must also prevent a record in Organization A from **accidentally referencing** a project belonging to Organization B.

Suppose `tasks` contains:

```text
organization_id = 10
project_id      = 503  -- Project 503 belongs to organization 20
```

With only `FOREIGN KEY (project_id) REFERENCES projects(project_id)`, the foreign key checks that project 503 **exists**, yet **does not verify it belongs to the same organization** as the task.

The design can use a **composite foreign key**:

```sql
CREATE TABLE tasks (
    task_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    organization_id BIGINT NOT NULL,
    project_id BIGINT NOT NULL,
    task_number INTEGER NOT NULL CHECK (task_number > 0),
    title VARCHAR(200) NOT NULL,

    CONSTRAINT fk_tasks_project_in_organization
        FOREIGN KEY (organization_id, project_id)
        REFERENCES projects(organization_id, project_id),

    CONSTRAINT uq_tasks_project_number
        UNIQUE (project_id, task_number)
);
```

Explanation:

1. The `projects` table in section 4 has `UNIQUE (organization_id, project_id)`, making that pair an eligible target for a composite FK in PostgreSQL.
2. If `tasks.organization_id = 10` and `tasks.project_id = 503`, the system looks for pair `(10, 503)` in `projects`. That pair **does not exist**, so the write is rejected.
3. `UNIQUE (project_id, task_number)` lets two different projects both have task `#1`, while one project cannot have two task `#1`s.
4. Because `project_id` is already unique across `projects`, `organization_id` does not need to be in the task-number uniqueness constraint **to achieve per-project uniqueness**. However, `organization_id` is still required in the composite FK to validate the **correct organization**.

**Note:** `UNIQUE (organization_id, project_id)` on `projects` looks redundant for row distinction since `project_id` is already the global PK. Here it is added deliberately to provide a **referenced key target for composite FKs**. Do not assume every table needs such redundant constraints.

### When a Three-Way Link Must Match the Right Tenant

If a `project_members` table assigns users to projects, checking only that `user_id` and `project_id` exist does not guarantee the user **belongs to the project's organization**.

You can model it as:

```sql
CREATE TABLE project_members (
    organization_id BIGINT NOT NULL,
    project_id BIGINT NOT NULL,
    user_id BIGINT NOT NULL,

    CONSTRAINT pk_project_members
        PRIMARY KEY (organization_id, project_id, user_id),

    CONSTRAINT fk_project_members_project
        FOREIGN KEY (organization_id, project_id)
        REFERENCES projects(organization_id, project_id),

    CONSTRAINT fk_project_members_membership
        FOREIGN KEY (organization_id, user_id)
        REFERENCES organization_memberships(organization_id, user_id)
);
```

Both composite FKs share `organization_id`, ensuring:

- The project belongs to this organization.
- The assigned user is a member of that exact organization.
- The assignment triple `(organization_id, project_id, user_id)` cannot repeat.

This schema **does not** automatically verify whether a member has permission for specific actions such as assigning tasks or viewing confidential documents. **Referential constraints and access control are two separate layers.**

## 8. How to Read Composite Keys and SQL Conditions Accurately

Consider four different constraint configurations:

| Constraint | What Does It Forbid? | What Is Still Permitted? |
| --- | --- | --- |
| `UNIQUE (code)` | Any two rows with the same code per DBMS comparison rules. | Prevents reusing `WEB` in another organization; usually **too strict** for multi-tenant SaaS. |
| `UNIQUE (organization_id, code)` | Two rows in the same organization with the same code. | Two organizations sharing code `WEB`. |
| `UNIQUE (project_id, task_number)` | Two tasks in the same project with the same sequence number. | Different projects all having task `#1`. |
| `PRIMARY KEY (organization_id, user_id)` | Two membership records for the same organization–user pair. | A user belonging to many organizations; an organization having many users. |

You can read the rule in plain words:

```text
UNIQUE (A, B) means:
  "No two distinct rows may share both the same A and the same B."

It does NOT mean:
  "A must be unique and B must also be unique."
```

A simple way to test is preparing sample data creating **two colliding pairs** and **two cross-scope pairs** before running SQL. That catches overly broad or overly narrow constraints early.

### Do Not Confuse `WHERE` with `UNIQUE`

The condition:

```sql
SELECT *
FROM projects
WHERE organization_id = 10
  AND code = 'WEB';
```

merely **filters query results**. It does not guarantee that **only one row** matches. To guarantee uniqueness when multiple applications write concurrently, you still need `UNIQUE (organization_id, code)` in the DBMS.

Conversely, having `UNIQUE` does not allow the application to omit `organization_id` when reading, updating, or deleting. Tenant scoping and authorization must be applied across every data path.

## 9. Casing, Unicode, and Value Normalization

What counts as "the same code" also depends on **comparison rules**, not just the column set.

For example:

```text
'WEB'
'web'
'Web'
```

Depending on **collation**, data type, and DBMS, these strings may be treated as equal or distinct in a uniqueness constraint.

For project codes that must be **case-insensitive**, there are two common design approaches:

1. **Normalize before storing:** convert all project codes to a canonical casing and validate in the application layer; still enforce `UNIQUE` on the normalized column.
2. **Define uniqueness over an expression/collation:** if supported by the DBMS, use a unique index on a transformation or an appropriate type/collation.

PostgreSQL example requiring `WEB` and `web` to count as duplicates within the **same organization**:

```sql
-- Choose one appropriate uniqueness design;
-- do not mechanically add this expression index
-- if another constraint already serves the same purpose.
CREATE UNIQUE INDEX uq_projects_org_code_lower
ON projects (organization_id, lower(code));
```

This illustrates a **different rule** from `UNIQUE (organization_id, code)` in the DDL of section 4. When adopting a case-insensitive rule, clearly decide whether to keep both or replace the old design; avoid redundant duplicate indexes in production.

**Especially with Unicode:** string comparison can also involve combining characters, diacritics, and locale rules. `lower()` is not a universal solution for **every** Unicode equivalence rule. When defining business keys like emails, personal names, or organization codes, pick an appropriate normalization policy and test edge values.

## 10. `NULL` and Uniqueness: Do Not Assume All DBMSs Behave Alike

In SQL, `NULL` means a value is missing or unknown. This complicates uniqueness rules.

Given:

```sql
CREATE TABLE external_links (
    link_id BIGINT PRIMARY KEY,
    external_code VARCHAR(80) UNIQUE
);
```

If `external_code` allows `NULL`, **many DBMSs**, including PostgreSQL under standard configuration, permit multiple rows with `external_code IS NULL` even though the column is marked `UNIQUE`. **Other DBMSs handle `NULL` in unique indexes differently**, so no single rule applies universally across all products.

If every row must have a code and duplicates are forbidden:

```sql
external_code VARCHAR(80) NOT NULL UNIQUE
```

Adding `NOT NULL` explicitly expresses "missing values forbidden" alongside "duplicates forbidden." For composite constraints, if **any part of the key allows `NULL`**, check how combinations containing `NULL` are handled by your DBMS.

For example, PostgreSQL starting in version 15 offers `UNIQUE NULLS NOT DISTINCT` to treat `NULL` values as not distinct during constraint checks. This is a **version-specific feature** and should not be assumed as default syntax across all DBMSs.

### Composite Keys Should Have Non-`NULL` Scope Columns

`UNIQUE (organization_id, code)` preserves the meaning "each code belongs to an organization" much more cleanly if **`organization_id NOT NULL` and `code NOT NULL`**.

If `organization_id = NULL` is allowed, a question arises: "which organization does this record belong to, and which group should it be compared against?" Unless the application has an explicit model for global/unassigned records, make scope columns `NOT NULL`.

## 11. Soft Deletes and the "Unique Only Among Active Records" Rule

Many products use **soft deletes**: setting `deleted_at` instead of physically deleting rows to retain history.

Suppose Organization 10 soft-deletes project `WEB` and wants to create a new `WEB` project. The business question to answer is:

> "Must the project code be unique across **all history**, or only among **non-deleted** projects?"

The two choices lead to different designs.

### 11.1. Unique Across All History

```sql
UNIQUE (organization_id, code)
```

If `code = 'WEB'` ever existed in Organization 10, even with `deleted_at` set, it still blocks creating a new `WEB` code in that organization. This fits when codes are historical identifiers never meant to be reused.

### 11.2. Unique Only Among Active Records

PostgreSQL supports **partial unique indexes** (conditional unique indexes). Given a `project_aliases` table **already designed with** `organization_id`, `alias`, and `deleted_at` columns:

```sql
CREATE UNIQUE INDEX uq_active_project_aliases
ON project_aliases (organization_id, alias)
WHERE deleted_at IS NULL;
```

Only rows with `deleted_at IS NULL` are constrained against duplicating `(organization_id, alias)`. Two soft-deleted rows can share an alias; two active rows in the same organization cannot.

**Important:** This SQL snippet illustrates a separate table, not part of the `CREATE TABLE` sequence in earlier sections. Create a matching `project_aliases` table first when practicing; do not run this statement alone without the table.

Limitations to understand:

- `UNIQUE (organization_id, alias, deleted_at)` **cannot substitute** for a partial unique index when active rows have `deleted_at = NULL`, because `NULL` handling in composite constraints can permit duplicates.
- Not every DBMS supports the same **partial/filtered unique index** syntax.
- A partial unique index generally **cannot arbitrarily serve as a target key for FKs** like a table-wide unique constraint.
- If a code is reused, evaluate historical links: when a record from last year references "code `WEB`", which **entity version** does it point to? Usually you should reference a stable ID instead of a reusable code.

Do not decide soft-delete and code-reuse policies merely based on index convenience; this is a decision about data consistency and history.

## 12. Concurrency: Pre-Checks Do Not Replace Constraints

A common application bug is:

```text
Request A: SELECT -> code WEB not found
Request B: SELECT -> code WEB not found
Request A: INSERT code WEB
Request B: INSERT code WEB
```

Without a DBMS constraint or proper concurrency control, both requests can **succeed in inserting**, creating duplicate data.

With `UNIQUE (organization_id, code)`, the database detects conflicts properly even when two requests execute concurrently. Depending on the DBMS and constraint checking timing, one request will wait or be rejected.

### How Should the Application Handle This?

1. You may pre-check for **early user feedback**, but never treat a `SELECT` result as a concurrency-safe guarantee.
2. Perform writes inside appropriate transactions.
3. Place `UNIQUE` constraints in the DBMS for invariants that must hold.
4. Catch **uniqueness violation** errors and return a business-friendly message, e.g., "Project code already exists in this organization."
5. If the operation is "create if absent / update if present," use an **upsert** mechanism targeting the exact conflict key and business semantics.

PostgreSQL example:

```sql
-- Uses PostgreSQL driver parameter placeholders.
INSERT INTO projects (organization_id, code, name)
VALUES ($1, $2, $3)
ON CONFLICT (organization_id, code)
DO UPDATE SET name = EXCLUDED.name
RETURNING project_id;
```

This statement demonstrates specifying the **conflict target as the pair `(organization_id, code)`**, not system-wide `code`. However, **upsert updates the existing record** on code collision; if business rules require "fail on duplicate," never blindly use `DO UPDATE`.

In PostgreSQL, unique constraint violations typically raise SQLSTATE `23505`. Applications should rely on error codes/driver mechanisms rather than fragile message string matching, and must still verify **permission to create/update within the organization**.

### Uniqueness Does Not Imply Contiguous Sequence Allocation

You might generate task numbers `#1`, `#2`, `#3` within each project. `UNIQUE (project_id, task_number)` only ensures **no duplicate numbers within a project**; it **does not** guarantee numbers are contiguous, gapless, or free of contention during concurrent creation.

If per-project counters must increment, design a **concurrency-safe allocation mechanism** (such as conditionally updating a counter row inside a transaction, or an equivalent strategy). Never run `SELECT MAX(task_number) + 1` on its own and assume two transactions won't pick the same number.

## 13. When to Use Global IDs vs. Per-Organization Composite Keys?

No single option fits every system. Two common designs:

### Option A: Global Primary Key and Per-Tenant Business Constraint

```sql
PRIMARY KEY (project_id)
UNIQUE (organization_id, code)
```

**Advantages:**

- FKs to `project_id` are short and convenient in tables not needing separate tenant scoping.
- Moving records between organizations (if permitted) does not force changing `project_id`.
- Integrates smoothly with tools/ORMs expecting single-column IDs.

**Trade-offs:**

- If child tables also carry `organization_id`, referencing only `project_id` might miss **mismatched organization–project pairs**.
- Composite FKs as in section 7 or additional checks are needed, along with authorization and scope filtering in queries.

### Option B: Composite Primary Key Including the Tenant

```sql
PRIMARY KEY (organization_id, project_local_id)
UNIQUE (organization_id, code)
```

**Advantages:**

- Record scope is built directly into the PK.
- Composite FKs naturally enforce correct organization relationships.
- `project_local_id` only needs to be unique **within each organization**.

**Trade-offs:**

- Every referencing table carries more columns, potentially widening indexes and complicating SQL.
- Moving a record to another organization changes part of its key, making reference updates hard.
- Safe `project_local_id` allocation within each tenant must be designed.

Approaches can be combined—for instance, a **global ID as PK** plus **per-tenant composite candidate keys** for FKs needing scope validation. What matters is **preventing inconsistencies across identifier columns**; more keys is not automatically better.

## 14. Uniqueness Scope in Distributed Systems

When a large application distributes data across multiple databases, shards, or regions, "`code` must be system-wide unique" must be defined much more precisely.

Suppose each organization lives on one shard and each shard has a `projects` table with `UNIQUE (organization_id, code)`:

- If all data for **one organization** is always written to **one authoritative shard**, a local constraint on that shard may suffice to enforce per-tenant uniqueness, provided shard moves and recovery are controlled.
- If **one organization spans multiple shards** without cross-shard uniqueness coordination, two shards can both accept `(organization_id = 10, code = 'WEB')`.
- If an **organization slug must be system-wide unique**, `UNIQUE(slug)` on each individual shard does not prove uniqueness across shards.

Possible strategies include:

1. **Route all values of the same scope to one check point:** e.g., shard by `organization_id`, or use a central code registry service.
2. **Use distributed DBMS global constraints**, if the product genuinely supports them at the required consistency level.
3. **Reserve names/codes through a trusted registry** with conflict handling and transactions.
4. **Generate IDs using a distributed algorithm** to minimize collisions, while still verifying algorithm guarantees and write-time behavior.
5. **Define collision resolution rules** when the system permits eventual consistency or multi-region writes.

For early-stage applications, do not build a distributed system just for IDs. A single relational DBMS with proper constraints handles a great many systems well. Add complexity only when scale, latency, availability, or data partitioning demands it.

## 15. Indexes, Performance, and Uniqueness

Many DBMSs implement `PRIMARY KEY` and `UNIQUE` using **unique indexes** or equivalent structures. Constraints not only validate data, they also inform the query optimizer about **result cardinality**.

Example:

```sql
SELECT project_id, name
FROM projects
WHERE organization_id = $1
  AND code = $2;
```

The index backing `UNIQUE (organization_id, code)` is typically helpful when queries filter on both columns. For many B-tree index types, column order affects whether queries filtering only the leading column or trailing column can use the index; never assume all filter predicates use the index equally.

A table can simultaneously carry:

- `PRIMARY KEY (project_id)` for ID lookups.
- `UNIQUE (organization_id, code)` to enforce per-organization codes and pair lookups.
- Regular indexes on `organization_id` or other filter columns **only if truly needed**, after reviewing execution plans.

**Trade-off:** indexes consume disk space and add overhead on `INSERT`, `UPDATE`, and `DELETE`. Avoid duplicating indexes serving the same purpose without measuring workload and checking execution plans.

### Do Not Confuse Uniqueness with Access Security

A row having a unique `project_id` does not mean any user who knows that ID may access the row. The application must still:

- Verify which organization the user belongs to and what roles/permissions they hold.
- Always bind operations to the authenticated tenant.
- Use DBMS privileges or row-level security when appropriate and properly configured.
- Test attempts to query IDs belonging to another organization.

Keys protect **identity and links**, whereas access control protects **who can read or modify data**.

## 16. Design Scenario: A Multi-School Classroom Platform

A learning platform serving multiple schools has these requirements:

- Each school has a system-wide `school_id` and `school_slug`.
- Class code `CS101` can appear in multiple schools, yet cannot duplicate within **the same school and the same academic term**.
- A student can enroll in multiple classes; each **student–class** pair can record only one enrollment for a given class offering.
- Lesson sequence `lesson_number` only needs to be unique **within each class**, not across the platform.

Conceptual design:

| Object | Identifier / Policy | Scope |
| --- | --- | --- |
| School `schools` | `PRIMARY KEY (school_id)`, `UNIQUE (school_slug)` | Entire schools table. |
| Class `classes` | `PRIMARY KEY (class_id)`, `UNIQUE (school_id, term_id, class_code)` | One school within one term. |
| Enrollment `enrollments` | `PRIMARY KEY (student_id, class_id)` if each pair has at most one record | Each student–class relationship. |
| Lesson `lessons` | `UNIQUE (class_id, lesson_number)` | Each class. |

For instance, School A and School B can both offer `CS101`. Even within School A, Term 1 and Term 2 can both have `CS101` if the rule only forbids duplicates **within the same term**.

If requirements change to store multiple **enroll/drop/re-enroll events** for the same student in the same class, `PRIMARY KEY(student_id, class_id)` becomes too restrictive. You can then use an `enrollment_id` for the event and a separate constraint for the **currently active enrollment**.

**Question to ask before designing keys:** When users say "class CS101 cannot be duplicated," do they mean **system-wide**, **within one school**, **within one term**, or **only among currently open classes**? The answer directly changes which columns belong in `UNIQUE`.

## 17. Checklist for Choosing Uniqueness Constraints in a New Feature

Use this checklist:

1. **Identify the object:** does a row represent an organization, project, user, membership, or event?
2. **Define the scope set:** whole table, within tenant, within project, within term, or only active records?
3. **Write the invariant in plain words:** "No two ___ in the same ___ may share the same ___."
4. **Identify business keys:** which codes detect duplicates; can they change?
5. **Choose a stable PK:** single global column or composite key if suited to the model and reference style.
6. **Place `UNIQUE` on the exact column combination:** include scope columns when uniqueness is conditional on tenant/relationship.
7. **Decide `NULL` rules:** mandatory or optional columns? Do missing values participate in uniqueness?
8. **Specify string comparison:** casing, Unicode, diacritics, whitespace, canonical code formatting.
9. **Check tenant linkage:** do FKs ensure child data belongs to the same organization as parent data?
10. **Check soft deletes and history:** can codes be reused? What do old FKs and reports point to?
11. **Test concurrency races:** two requests creating the same code must behave consistently.
12. **Check distributed scope:** does where constraints are enforced cover the **entire** desired scope?
13. **Evaluate performance:** do uniqueness-enforcing indexes assist common queries with acceptable write overhead?
14. **Verify authorization:** reads and updates must be constrained by the authenticated tenant, not just IDs.

A good design lets a reader **look at the keys and constraints** and deduce the exact uniqueness scope defined by the business.

## 18. Self-Check Exercises

**Exercise 1 — Per-Organization Uniqueness.** Organizations `10` and `20` both want a project with code `WEB`. Should you use `UNIQUE(code)` or `UNIQUE(organization_id, code)`?

**Hint:** `UNIQUE(organization_id, code)`. Code `WEB` can be used across organizations, yet cannot duplicate within the same organization.

**Exercise 2 — Composite Key.** Does `PRIMARY KEY (organization_id, user_id)` forbid a user from joining two organizations?

**Hint:** **No.** Pairs `(10, 7)` and `(20, 7)` are distinct so both are valid; only inserting `(10, 7)` a second time is forbidden.

**Exercise 3 — Are Individual Columns Unique?** With `UNIQUE(organization_id, code)`, can the same `organization_id` appear 100 times with 100 different project codes?

**Hint:** **Yes.** The uniqueness constraint applies to the **entire pair**, not to each column individually.

**Exercise 4 — Cross-Tenant Link Error.** Table `tasks` has `organization_id = 10` and `project_id = 503`, while project 503 belongs to organization 20. Will an FK on `project_id` alone stop this?

**Hint:** **No**, if project 503 exists. A composite FK `(organization_id, project_id)` targeting the matching key in `projects` catches mismatched pairs.

**Exercise 5 — Concurrent Creation Duplicate.** Two requests both check "no `WEB` project exists yet" and then both insert. Is checking with `SELECT` alone enough?

**Hint:** **No.** A DBMS uniqueness constraint plus conflict handling in the transaction/application is required.

**Exercise 6 — Soft-Deleted Code.** An organization soft-deletes project `WEB`. Does the system allow reusing the code?

**Hint:** Cannot answer without the **business rule**. If unique across all history, no; if unique only among active records, a conditional constraint or equivalent design is needed.

**Exercise 7 — UUID Uniqueness.** If using UUIDs, can all `UNIQUE` constraints be dropped?

**Hint:** **No.** Properly generated UUIDs have tiny collision probability, yet constraints also protect against implementation bugs, duplicate imports, and business keys like `(organization_id, code)`.

**Exercise 8 — Mutable Business Key.** A company renames project code `WEB` to `WEBSITE`. Must task records update their reference keys if `project_id` is the PK?

**Hint:** Usually **no**, if tasks reference a stable `project_id`. Verify the new code does not collide within the same organization and update display/lookups.

**Exercise 9 — Casing.** Are `WEB` and `web` guaranteed to be treated as duplicates under `UNIQUE(organization_id, code)`?

**Hint:** **Not guaranteed.** Result depends on collation, data type, and DBMS. If business rules require case-insensitivity, implement normalization or an appropriate index/collation.

**Exercise 10 — Multiple Enrollments.** If students may re-enroll in the same class multiple times and history must be kept, is `PRIMARY KEY(student_id, class_id)` still appropriate?

**Hint:** **Unsuitable** if each enrollment is a separate row. Use a dedicated enrollment ID and constrain active-state uniqueness per business rules.

---

**Takeaway:** **Uniqueness scope is a business rule**, not a one-size-fits-all syntax. Use a **global key** when identification spans the entire controlled dataset; use a **composite key with an organization column** when codes only need to be unique within a tenant; use a **composite key of linked sides** when a relationship cannot be recorded twice. Combine `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY`, `NOT NULL`, and transactions properly to protect integrity; also verify distributed scope, soft deletes, string comparison, and authorization so the design scales cleanly as the system grows.
