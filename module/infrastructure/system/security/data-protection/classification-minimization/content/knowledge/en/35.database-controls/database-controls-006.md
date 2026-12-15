# Views Instead of Tables: Restricting Readable Data Right at the Database

> **Chapter:** Database  
> **Topic:** Views instead of tables  
> **Module context:** `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` — Designing data classification and minimization policies from inventory and sensitivity labeling to defining purpose of use and sharing scope. Learners apply masking, collection restrictions, retention, data deletion, and protection of logs, copies, and test data throughout the entire lifecycle.

## Learning Objectives

After this lesson, learners can:

1. Explain a **database view** as a named query layer, distinguishing it from base tables, table-valued functions, materialized views, database synonyms, and API response projections.
2. Demonstrate why **granting `SELECT` on a restricted view** narrows readable scope compared to granting `SELECT` on the base table, yet does not create security by itself if effective roles still hold base-table, schema, or alternate export privileges.
3. Design views aligned with **purpose, recipient, tenant, columns, rows, sensitivity labels, retention, and lifecycle states** rather than building `SELECT *` views and calling that minimization.
4. Write SQL creating views, database roles, and `GRANT`/`REVOKE` statements, and run positive/negative authorization checks in PostgreSQL examples with explicit assumptions.
5. Understand the differences between **view owner and invoker privileges**, RLS behavior, security barriers, side-effecting functions, and limitations varying across DBMSs/versions.
6. Assess risks including **broken tenant filters, view JOINs, aggregations, small groups, error/timing inference, metadata leakage, function execution, schema drift, and `SELECT *`**.
7. Distinguish **logical views from materialized views**, caches, replicas, CDC, BI exports, and snapshots when evaluating retention, erasure, and access control.
8. Integrate database views with **Spring Boot/Java repositories, parameterized SQL, authentication, service roles, auditing, masking, and defense in depth**.
9. Build **policy-as-code, test matrices, review checklists, and rollout plans** backed by effective-privilege evidence rather than relying merely on view names.
10. Recognize when to use views, when additional RLS/column privileges/API authorization are required, and when a view alone cannot meet protection goals.

## 1. What Does "Views Instead of Tables" Mean?

A **database view** is a named database object representing a stored query. When an application or user queries an ordinary view, the DBMS executes that query logic to return the specified data. Unlike a materialized view, a logical view **does not necessarily create a physical copy** of the underlying data.

Consider an order table storing delivery details:

~~~text
delivery_orders:
  tenant_ref
  order_ref
  customer_ref
  recipient_name
  recipient_phone
  delivery_address
  delivery_note
  status
  delivery_zone
  completed_at
  updated_at
~~~

A partner only needs `order_ref`, `status`, and `updated_at` for orders covered by its contract. Rather than granting read access to the entire table, you can create `partner_delivery_status` returning those three fields alongside an approved row filter.

~~~sql
-- Logical example; does not yet enforce complete role/tenant security.
CREATE VIEW partner_delivery_status AS
SELECT order_ref, status, updated_at
FROM delivery_orders
WHERE tenant_ref = 'TENANT-DEMO-1';
~~~

The **views instead of tables** pattern aims to **constrain the queryable data surface right at the storage layer**, supporting **need-to-know, least privilege, and data minimization**.

**Core truth:** Views only help when recipients are **genuinely restricted to the view** or alternate paths enforce equivalent policies. If a role still holds `SELECT` on the base table, it can bypass the view and read phones/addresses directly.

### 1.1. A View Is a Conditional Access Boundary

Creating a view does not automatically revoke any existing privilege. You must explicitly configure **database grants, schema privileges, function permissions, ownership, RLS, and live connection paths**. With multi-tenant data, verifying row-level scope is mandatory.

### 1.2. Views Differ from Hiding Columns in the UI

Hiding columns in a frontend never stops users from calling another API or querying the database directly. Views reduce exposed data along the **SQL path** permitted to a role once underlying privileges are properly configured.

## 2. Why This Topic Belongs to Data Classification and Minimization

Within `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, inventorying, classifying, and labeling data raises a practical question: **how much data does each consumer genuinely need to read to fulfill an approved purpose?**

A single table frequently mixes:

- Moderate-sensitivity operational info: status, zone code, update timestamp.
- Contact information: name, phone number, address.
- Free text: notes that may contain unexpected PII.
- Sensitive records: `objectRef`, PDF download paths, OCR/extracted text.
- Internal keys or linkable identifiers.
- Fields subject to holds, corrections, or deletion decisions.

Granting full-table access to BI, reporting, or partners can **expand purpose and record scope** beyond legitimate bounds. Views establish a minimal **per-consumer data contract**, helping prevent oversharing in SQL clients, exports, notebooks, and applications.

### 2.1. Three Layers of Minimization

| Layer | Example | How Views Help |
| --- | --- | --- |
| **Column / field** | Omit `recipient_phone`, address | Explicit column list in `SELECT` |
| **Row** | Only orders matching tenant/purpose | Authoritative `WHERE`/RLS predicates |
| **Detail / precision** | Zone instead of street address; date band instead of raw timestamp | Reviewed expressions/aggregations |

A view does not modify source data, and narrowing columns does not automatically mean rows have been filtered.

### 2.2. Never Treat Sensitivity Labels as Blanket Licenses

A "Confidential reader" role still does not authorize reading every Confidential record across the database. Always verify **actor, tenant, record ownership, purpose, allowed actions, and lifecycle**; classification informs policy, never replacing authorization.

## 3. Objects to Distinguish

| Object | Stores Data? | Key Privileges / Risks |
| --- | --- | --- |
| **Base table** | Yes (barring specialized storage engines) | `SELECT` can expose raw fields and full row scope |
| **Logical view** | Typically no separate row storage | `SELECT` on view, underlying grants, evaluation semantics |
| **Materialized view** | Yes—persisted snapshots/results | Acts as a physical copy needing classification, retention, refresh/deletion |
| **Stored procedure/function** | Usually no; operates on data | `EXECUTE` rights, `SECURITY DEFINER`, dynamic SQL |
| **Table-valued function** | Returns rows from code/query | May run with definer privileges and side effects |
| **Synonym/alias** | Points to another object | Does not mask or restrict data by default |
| **Database role/grant** | Holds no data rows | Determines effective privileges |
| **Row-level security (RLS)** | Table-level row-filtering policy | Requires trust mapping and bypass analysis |
| **Column privileges** | Per-column permissions | Must combine with row restrictions |
| **API DTO projection** | Payload sent to app/client | Protects API path only; does not block direct SQL |
| **Data warehouse secure view** | Engine-dependent behavior | Needs vendor-specific semantics, export/owner/policy review |

### 3.1. Logical Views vs. Materialized Views

A logical view queries source tables at request time. A materialized view stores computed results from a point in time or refresh schedule, potentially **retaining data already scheduled for erasure or correction** even after source updates.

### 3.2. Views Do Not Automatically Anonymize Data

A view returning just three columns can still link back to individuals via **`order_ref` or `delivery_zone` combined with timestamps**. Assess actual outputs, joinability, group sizes, and recipient context.

## 4. Threat Model: How Views Get Bypassed

| Risk Vector | Scenario | Control |
| --- | --- | --- |
| Direct base-table `SELECT` | BI role keeps table privileges | `REVOKE`/least privilege/effective grant tests |
| Shared privileged account | App uses DBA user for reporting | Separate roles and connection identities |
| Other schemas/views | Legacy view still runs `SELECT *` | Catalog lineage and grant audits |
| Functions/procedures | `EXECUTE` on proc returning raw phone | `EXECUTE` audit / definer review |
| Schema `search_path` | Object/function resolution hijacked | Qualified identifiers, trusted schemas |
| SQL injection | String-concatenated user queries | Parameterized SQL + minimal DB grants |
| Client-supplied tenant filter | Client passes its own `tenant_ref` | Server-resolved scope, DB RLS/identity |
| View `JOIN`s | Joining external tables re-identifies | Output/inference and privilege reviews |
| Error/timing leaks | Predicates/UDFs expose hidden rows | Security barriers / side-channel analysis |
| Base-table exports | CDC/backups or ETL read raw tables | Data-plane inventory/contracts |
| Materialized/cached copies | Snapshots preserve stale PII | Classification, lifecycle, and refreshes |
| `SECURITY DEFINER` misuse | Over-privileged view owner | Dedicated low-priv owner, dependency review |
| Row policy bypass | Owner, superuser, `BYPASSRLS` | Role graphs and `FORCE RLS` per engine |
| ORM fallback | Repository silently queries base table | SQL logging/tests and code boundaries |
| Database metadata | Names/columns/comments leak schema | Catalog visibility controls |
| Aggregate differencing | Small `COUNT`s or repeated queries | Minimum cohort rules and query governance |

### 4.1. Never Judge Security Solely from View SQL

A view selecting three columns is only the starting point. Inspect **which roles hold `SELECT`/`EXECUTE` along every path**, check for owner bypasses or dynamic SQL, identify what consumers can `JOIN` against, and verify application PEPs.

### 4.2. Per-Recipient Threat Models

- Internal reporting may trust corporate identity yet remain barred from raw phones.
- Cross-account partner BI spans a stricter trust boundary.
- Web users accessing via API require **user/tenant/session authorization**.
- High-privilege database admins still require dedicated controls/auditing; never promise views block superusers.

## 5. Before Designing Views: Inventory Columns, Purposes, and Recipients

An inventory matrix might look like:

| Field | Data Category | Illustrative Sensitivity | Who Needs It? | Decision |
| --- | --- | --- | --- | --- |
| `tenant_ref` | Tenant boundary | Internal/Confidential metadata | DB policy | Do not export arbitrarily |
| `order_ref` | Business identifier, potentially linkable | Confidential context | Status partner | Pseudonymous/opaque reference |
| `customer_ref` | Linkable personal metadata | Confidential | Internal case service | Do not return to partners |
| `recipient_name` | Personal identity | Confidential | Assigned courier | Exclude from status BI |
| `recipient_phone` | Contact | Confidential | Active assigned courier | Omit from status views |
| `delivery_address` | Location | Confidential | Assigned courier | Return zone/region when sufficient |
| `delivery_note` | Free text | Needs review / possibly Restricted | Authorized support case | Never expose broadly |
| `status` | Operational state | Internal or higher per context | App/partner | Can expose in scope |
| `delivery_zone` | Coarse location | Context-dependent | BI aggregates | Check small-group risk |
| `completed_at` | Timestamp | Linkable | Analytics/partner | Coarsen when appropriate |
| `updated_at` | Operational timestamp | Context-dependent | Status consumer | Can expose in scope |
| `evidence_object_ref` | Document pointer | Confidential metadata | Case service | Never expose raw signed URLs |

The sensitivity labels above are **illustrative only**, not a universal legal taxonomy. Data owners must inspect **actual contents and use cases**.

### 5.1. Per-Consumer Contracts

Instead of a catch-all `all_safe_orders` view, define targeted contracts:

- `api_order_status_v1`: `order_ref`/`status`/`updated_at` scoped by user/tenant.
- `partner_delivery_summary_v1`: `opaque_shipment_ref`/`status` per contract.
- `bi_zone_metrics_v1`: aggregates with reviewed group sizes and time buckets.
- `support_case_evidence_v1`: minimal evidence fields with case-bound access.
- `courier_active_assignment_v1`: fulfillment fields under a time-bound scope.
- `qa_synthetic_orders_v1`: synthetic data, never raw production clones.

Each contract requires **owner, purpose, recipient, fields, row policy, access rights, retention, and version**. View names alone do not enforce these conditions.

## 6. Data Layer Architecture: Base Schemas and Shared Schemas

Separate logical boundaries cleanly:

~~~mermaid
flowchart TD
    A[(Private base tables)] --> B[Approved SQL views / projections]
    B --> C[Reporting role]
    B --> D[Authorized API service]
    B --> E[Scoped partner data share]
    F[Classification catalog + data owner] --> B
    G[DB IAM + GRANT + RLS + policies] --> B
    G --> C
    G --> D
    G --> E
    H[Audit/Access verification] --> C
    H --> D
    H --> E
    I[CDC/backup/exports] --> J[Separate downstream controls]
~~~

A database layout might separate:

~~~text
app_private:
  delivery_orders
  customers
  delivery_evidence
  sensitive_notes

data_contract:
  api_order_status_v1
  partner_delivery_status_v1
  bi_zone_metrics_v1

roles:
  private_table_owner
  reporting_view_owner
  reporting_readonly
  partner_service_reader
  application_writer
  migration_admin
~~~

### 6.1. Isolate via Privileges, Not Schema Names Alone

Schema names like `app_private` or `data_contract` enforce nothing if every role owns the database. Audit **`USAGE`, `SELECT`, `CREATE`, `EXECUTE`, role memberships, object ownership, default privileges, and future grants** according to DBMS rules.

### 6.2. Expose Only Approved Contracts

Disallow reporting users from running `CREATE VIEW` in private schemas or installing elevated functions. Allowing users to define new views over tables they can read—or under elevated defaults—can widen sharing unintentionally. Review object-creation rights and ownership.

### 6.3. Channels Outside the View Layer

Snapshot restores and CDC services may read base tables for recovery or replication; that does not open those channels to BI. Separate workload identities and purposes.

## 7. PostgreSQL Illustration: Source Table and Narrow View

The SQL snippets below use **PostgreSQL syntax** for demonstration. Execute inside a **sandbox** with appropriate DDL and role-management rights. Never copy directly into production without reviewing schemas, migration ordering, grants, RLS, and dependencies.

### 7.1. Source Table

~~~sql
CREATE SCHEMA IF NOT EXISTS app_private;
CREATE SCHEMA IF NOT EXISTS data_contract;

CREATE TABLE app_private.delivery_orders (
    tenant_ref        TEXT NOT NULL,
    order_ref         TEXT NOT NULL,
    customer_ref      TEXT NOT NULL,
    recipient_phone   TEXT,
    delivery_address  TEXT,
    delivery_note     TEXT,
    status            TEXT NOT NULL,
    delivery_zone     TEXT,
    updated_at        TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_ref, order_ref)
);
~~~

Never use real customer data in demos. Populate synthetic fixtures in an isolated sandbox:

~~~sql
INSERT INTO app_private.delivery_orders
(tenant_ref, order_ref, customer_ref, recipient_phone,
 delivery_address, delivery_note, status,
 delivery_zone, updated_at)
VALUES
('TENANT-DEMO-1', 'SYN-ORDER-001', 'SYN-CUSTOMER-001',
 NULL, NULL, NULL, 'DELIVERED', 'ZONE-SYN-A',
 '2026-01-01T12:00:00Z'),
('TENANT-DEMO-2', 'SYN-ORDER-001', 'SYN-CUSTOMER-002',
 NULL, NULL, NULL, 'ASSIGNED', 'ZONE-SYN-B',
 '2026-01-02T12:00:00Z');
~~~

### 7.2. Creating a Scoped View with a Row Constraint

~~~sql
CREATE VIEW data_contract.partner_tenant_demo_1_v1
WITH (security_barrier = true)
AS
SELECT
    order_ref,
    status,
    updated_at
FROM app_private.delivery_orders
WHERE tenant_ref = 'TENANT-DEMO-1';
~~~

Here the tenant filter is **hardcoded inside an admin-controlled definition**. This serves as a learning pattern for testing a specific fixed partner and is **not a scalable approach for creating one view per tenant across thousands of tenants**. Multi-tenant production systems require scalable identity, row-policy, and provisioning architectures.

### 7.3. What This View Reduces

- Omits `recipient_phone`, `delivery_address`, and `delivery_note`.
- Excludes `TENANT-DEMO-2` rows via fixed predicate.
- Omits `customer_ref`.
- Never emits raw SQL binds or secrets.

Still, the view does not verify **whether the caller is entitled to read specific orders** if shared too broadly; recipient/role authorization remains mandatory.

## 8. PostgreSQL Illustration: Separating Owners and View Grants

A common pattern ensures view readers hold **zero direct read grants on base tables**, while a trusted low-privilege owner owns the view with rights strictly sufficient for referenced source columns.

~~~sql
-- Run with an appropriate administrative role in a sandbox.
CREATE ROLE reporting_view_owner NOLOGIN;
CREATE ROLE partner_status_reader NOLOGIN;

-- View owner role needs read rights only on referenced columns.
GRANT USAGE ON SCHEMA app_private TO reporting_view_owner;
GRANT SELECT
    (tenant_ref, order_ref, status, updated_at)
ON app_private.delivery_orders TO reporting_view_owner;

-- After creating the view under a principal permitted to reassign ownership:
ALTER VIEW data_contract.partner_tenant_demo_1_v1
OWNER TO reporting_view_owner;

-- Readers only receive privileges on the public contract schema/view.
GRANT USAGE ON SCHEMA data_contract TO partner_status_reader;
GRANT SELECT ON data_contract.partner_tenant_demo_1_v1
TO partner_status_reader;

-- Ensure zero direct grants from this path.
REVOKE ALL ON app_private.delivery_orders
FROM partner_status_reader;
REVOKE ALL ON SCHEMA app_private
FROM partner_status_reader;
~~~

**This DDL set is illustrative**, not a complete migration script. `ALTER OWNER` in PostgreSQL carries **role membership/ownership/`CREATE` prerequisites**; in real deployments, create views directly under a managed owner or via properly authorized migration roles.

### 8.1. Do Not Infer Security Solely from `REVOKE`

A role can still inherit rights via **role memberships, `PUBLIC`, sibling roles, ownership**, or functions/procedures. Inspect the **effective privilege graph** rather than relying solely on `REVOKE` returning success.

### 8.2. `NOLOGIN` Is a Group Role

A `NOLOGIN` role cannot authenticate directly. Actual connections need managed **login/service roles** granted narrow memberships and verified session identities. Never run reporting connections under DB-owner or migration-admin credentials.

### 8.3. Why View Owners Need Underlying Privileges

In default PostgreSQL behavior, accesses to referenced relations inside a view check the **view owner's privileges**, so the owner needs column/table access on underlying tables. Under **`security_invoker` views**, this permission model shifts as detailed below.

### 8.4. Future Objects and Default Privileges

New migrations might add tables/views where default privileges grant unexpectedly wide access. Review **`ALTER DEFAULT PRIVILEGES`, role inheritance, and schema `CREATE` grants** for your environment. Never allow "read all future tables" rules to expose newly added `Restricted` fields silently.

## 9. RLS and Multi-Tenancy: Views Do Not Replace Row-Level Security

A `WHERE tenant_ref = 'TENANT-DEMO-1'` view demonstrates one fixed target cleanly, yet maintaining one view per tenant fails to scale across thousands of tenants. **Row-level security (RLS)** provides a trusted identity-bound layer alongside column-minimizing views.

### 9.1. Where Should the Tenant Context Come From?

Avoid:

~~~sql
-- WARNING: NEVER treat this alone as tenant authorization.
WHERE tenant_ref = current_setting('app.tenant_ref');
~~~

If any session user can execute `SET app.tenant_ref` freely, that expression checks a caller-controlled string and **proves nothing about tenant authority**. Even when set by an app backend, pool/session reuse and SQL injection risks remain unless isolation is engineered cleanly.

### 9.2. Viable Architectural Patterns

- **Dedicated DB role per tenant/recipient** when scale and governance allow, paired with server-side RLS mapping.
- **Fixed tenant-scoped views** for narrow partner destinations, with governed grants and zero base-table access.
- **Application authorization** resolving authenticated principals and ownership, querying parameterized views while the DB role lacks base-table access.
- **RLS with trusted identity binding** at the DB layer, tested against row access, bypasses, and connection pooling.
- **Authorized stored procedures** accepting verified context and validating access internally rather than trusting client-supplied roles/tenants.

Each approach carries trade-offs; in real systems, designate an authoritative **authorization enforcement path**, reinforce it with independent guards, and never depend on optional client-added `WHERE` filters.

### 9.3. Never Rely on Client-Written `WHERE` Clauses

A BI analyst can forget `WHERE` or alter a filter. If their role holds full-table `SELECT`, telling users "please filter by tenant" is **paper governance**, not enforcement.

## 10. PostgreSQL: `security_invoker`, Owner Privileges, and RLS

PostgreSQL view permissions carry subtle, version-dependent details.

| Mechanism | Overview | Design Implication |
| --- | --- | --- |
| Default view | Referenced relations checked under view owner | Readers can query the view without direct table `SELECT` |
| View with `security_invoker=true` | Referenced relations checked as invoking user (PostgreSQL 15+) | Readers lacking base-table rights fail to query the view |
| Table RLS | Filters rows per policy and active role | Account for table owners, bypass roles, and view semantics |
| `FORCE ROW LEVEL SECURITY` | Applies RLS to table owners in many cases | Still bypassed by superusers/`BYPASSRLS`; audit fully |
| `security_barrier=true` | Restricts certain optimizer predicate pushdowns before view filters | Does not replace privileges/RLS or eliminate all side channels |
| `SECURITY DEFINER` function | Executes with function owner's privileges | Audit code, `search_path`, and `EXECUTE` grants |

### 10.1. Combining `security_invoker` with Missing Table Grants

Example:

~~~sql
CREATE VIEW data_contract.invoker_example_v1
WITH (security_invoker = true)
AS
SELECT order_ref, status
FROM app_private.delivery_orders;
~~~

Under an invoker view, readers need privileges on underlying relations per engine rules. If your goal is **granting readers zero direct read access to base tables**, setting `security_invoker=true` directly conflicts with that isolation unless you layer column grants/RLS deliberately. Understand **owner/invoker models, RLS, and grant graphs** explicitly rather than flipping a flag just because it has "security" in the name.

### 10.2. RLS Can Be Bypassed by Owners or Privileged Roles

In PostgreSQL, table owners bypass RLS on their own tables unless `FORCE ROW LEVEL SECURITY` is set, and superusers/`BYPASSRLS` roles bypass RLS unconditionally. Default owner-evaluated views invoke RLS checks **as the view owner**, potentially returning rows different from "invoker expectations." Always assign a **low-privilege view owner** and verify returned rows per database role.

### 10.3. RLS vs. Column `SELECT` Privileges

Even if RLS restricts rows strictly to tenant A, a role holding full-table `SELECT` still reads **A's phones and addresses**. RLS secures **rows**; views, column grants, and masking handle **fields**. Combine them to match the security objective.

### 10.4. Do Not Assume Other DBMSs Share Identical Semantics

SQL Server, Oracle, MySQL, PostgreSQL, and cloud warehouses differ on invoker/definer rules, ownership chaining, RLS, view binding, and function rights. Never port PostgreSQL DDL blindly without reading target vendor/version documentation and executing negative tests.

## 11. Column-Scoped Views: Remove Raw Fields While Still Protecting Identifiers

A view exposing status details:

~~~sql
CREATE VIEW data_contract.order_status_v1 AS
SELECT
    tenant_ref,
    order_ref,
    status,
    updated_at
FROM app_private.delivery_orders;
~~~

**This view is not safe for multi-tenant partner sharing** without RLS/purpose enforcement. It is merely a **column projection**, not a complete sharing policy.

### 11.1. References Can Still Be Sensitive

`order_ref` and `tenant_ref` remain identifiers linkable to other datasets. Issue **opaque recipient-scoped references** or translate identifiers inside a trusted boundary when internal IDs are unnecessary. Hashing raw references does not anonymize them when keyspaces are small, oracles exist, or mapping tables remain accessible.

### 11.2. Views Do Not Auto-Mask Unstructured Free Text

A view selecting `delivery_note` can still expose raw IDs/phones missing schema tags. Exclude free text from "status-only" views; apply **reviewed transformations** and DLP when genuinely justified.

### 11.3. Never Use Storage Encryption as an Excuse to Expose Columns

An encrypted phone column remains sensitive data whenever query layers or services can decrypt it. Classify by usability and identifiability, not storage encoding.

## 12. Row-Scoped Views: Tenant and Lifecycle Filters

Consumers should only see orders that:

- Belong to the verified tenant.
- Fall under an approved case or assignment.
- Have not been revoked or exceeded their purpose.
- Are not in a stop-serving lifecycle state.
- Match required time windows, regions, or record subsets.

~~~sql
-- Illustrative group and lifecycle filter only;
-- NOT a dynamic multi-tenant authorization policy.
CREATE VIEW data_contract.demo_active_delivery_v1 AS
SELECT
    order_ref,
    status,
    updated_at
FROM app_private.delivery_orders
WHERE tenant_ref = 'TENANT-DEMO-1'
  AND status IN ('ASSIGNED', 'DELIVERING');
~~~

### 12.1. Lifecycle State Needs an Authoritative Source

Applications cannot rely on client-supplied `isDeleted=false` in views; correction, deletion, and hold statuses must come from an authoritative database/ledger. When privacy states live in an external service, view queries alone risk staleness—use serving policies or reconciled states.

### 12.2. Never Infer Purpose Rights from Retention Status

A `DELIVERED` order may need recordkeeping retention under valid obligations; conversely, retaining records does not entitle couriers to keep viewing delivery addresses. **Retention and active processing authorization** are separate decisions.

### 12.3. Broken Filters Inside View `JOIN`s

If a view filters tenant A orders yet joins customers solely on `customer_ref` without tenant scoping, tenant B customer data can bleed in. Use composite keys/predicates and negative tests rather than trusting small sample row counts.

## 13. Views for Masking/Redaction: Limits and Inference Risks

Views can return a **coarse zone** instead of an address, or placeholders instead of phone numbers:

~~~sql
-- Information-reduction example; does NOT mean anonymization.
CREATE VIEW data_contract.demo_zone_summary_v1 AS
SELECT
    order_ref,
    status,
    COALESCE(delivery_zone, 'UNKNOWN') AS zone_code
FROM app_private.delivery_orders
WHERE tenant_ref = 'TENANT-DEMO-1';
~~~

### 13.1. Practices to Avoid

- Applying `substring(phone, ...)` and claiming `Public` because only trailing digits remain.
- Unsalted/unkeyed email hashes assumed unguessable.
- Returning granular postal codes/exact timestamps for rare groups.
- Exposing `masked_phone` in one view while another view or join still exposes raw phones.
- Refreshing a masked materialized view while retaining old raw snapshots.
- Defining a "masked" view as `SELECT *` with just one masked column added.

### 13.2. Declassification Requires Output Review

Where wider sharing is justified, aggregated/masked outputs may undergo **re-classification review** evaluating content, linkability, recipients, and approved transformation versions. Still, views do not erase source data; base-table classifications remain unchanged.

### 13.3. Minimize Metadata Leakage Too

Even column/view names or DB comments can disclose domain sensitivity. Never embed plain customer names inside view names, materialized keys, or query trace metadata.

## 14. `GRANT`/`REVOKE`: Effective Privileges Matter More Than Executed Statements

When adopting "views instead of tables," check at minimum:

1. Does the reader hold `USAGE` on required contract schemas?
2. Does the reader hold `SELECT` on strictly the intended views?
3. Does the reader retain `SELECT` on base tables via direct, inherited, or `PUBLIC` grants?
4. Does the reader hold `CREATE` inside schemas?
5. Does the reader hold `EXECUTE` on functions exposing raw fields or querying base tables?
6. Can the reader assume **higher-privilege roles**?
7. Does the view owner bypass RLS or hold overly broad rights?
8. Do **default privileges/future grants** open newly added tables?
9. Do alternate schemas/views point to the raw tables?
10. Do BI/reporting credentials reuse application writer or admin roles?
11. Do backup/replica/CDC connections bypass control paths?
12. Post-`REVOKE`, which sessions, tokens, pooled connections, or caches remain active?

### 14.1. PostgreSQL: Probing Privilege Flags

~~~sql
-- Diagnostic helper in PostgreSQL; also audit role memberships
-- and other bypass paths specific to your environment.
SELECT
  has_table_privilege(
    'partner_status_reader',
    'data_contract.partner_tenant_demo_1_v1',
    'SELECT'
  ) AS can_select_view,
  has_table_privilege(
    'partner_status_reader',
    'app_private.delivery_orders',
    'SELECT'
  ) AS can_select_base_table;
~~~

The expected logical outcome for view-only access is `true` / `false`, yet this **does not prove overall security posture**. `NOLOGIN` group inheritance, `SECURITY DEFINER` functions, RLS, DB owners, and live session identities require separate tests.

### 14.2. Negative Probes Under the Actual Reader Role

In a sandbox, connect using the **real application login role** (or `SET ROLE` matching runtime rights) and verify:

~~~sql
SELECT * FROM data_contract.partner_tenant_demo_1_v1;
-- Should return only approved columns and tenant rows.

SELECT recipient_phone
FROM app_private.delivery_orders;
-- Should be denied for a strictly view-only reader.
~~~

Never test exclusively as migration/admin accounts: elevated principals bypass restrictions and mask real access gaps.

### 14.3. Granting View `SELECT` Never Revokes Existing Table Access

Where base-table rights already exist, creating and granting a view **leaves table privileges intact**. Migrations require coordinated revocation plans, compatibility checks, pool resets, and downstream job updates verified not to break legitimate workflows.

## 15. Security Barriers, Optimizers, and Data-Leaking Functions

Having `WHERE` inside a view does not guarantee engines evaluate filters strictly in SQL text order. **Query optimizers** push down predicates and reorder operations for speed. When callers supply **user-controlled functions or expressions**, side channels or error messages can disclose rows the view intended to hide.

### 15.1. Security Barriers in PostgreSQL

Setting `security_barrier = true` on a view prevents optimizers from pushing non-leakproof expressions ahead of the view's security conditions. Still:

- It is not a silver bullet for all side channels.
- It never replaces **tenant authorization, column restriction, RLS, or least-privilege roles**.
- It can impact query plans and performance.
- **Leakproof functions** follow special optimizer rules; marking functions `LEAKPROOF` is privileged and correctness-critical.
- It does not automatically harden the view owner or underlying functions.
- It cannot stop users holding direct `SELECT` on base tables.

### 15.2. Functions with Errors or Side Effects

Suppose a custom UDF runs in `WHERE` and raises an error embedding the input value. Reordered query plans can trigger **error/timing behaviors** exposing hidden values. Review **function volatility, leakproof assumptions, error messages, `search_path`, `EXECUTE` grants, and function owner rights**.

### 15.3. `SECURITY DEFINER` Functions Are Not Shortcuts

A function executing under owner privileges can expose rows beyond a view if arguments or dynamic SQL lack validation. Enforce:

1. Dedicated low-privilege owners.
2. Authoritative actor/scope validation inside trusted logic.
3. **Parameterized dynamic SQL** if dynamic construction is genuinely needed.
4. Schema-qualified object names and trusted `search_path` settings per DBMS rules.
5. Tightly restricted `EXECUTE` grants.
6. Zero raw sensitive data in errors/logs.
7. Direct testing from untrusted database roles.
8. Dependency/source reviews across migrations.

### 15.4. Scope Limits of This Lesson

No single "secure view" toggle spans every DBMS and threat. Engines differ on planners, UDFs, and ownership chaining; implement according to your **exact DBMS version** and verify with effective access tests.

## 16. `JOIN`s and Re-Identification Across Views

A view omitting phone numbers can still expose identities or sensitive attributes when joined to another table.

Example:

~~~text
orders_view:
  order_ref, zone, completed_at

courier_assignments_view:
  order_ref, courier_ref, shift_ref

external_directory:
  courier_ref -> identifiable person

Joined:
  zone + exact timestamp + courier_ref
  may reveal work or delivery pattern
~~~

### 16.1. Foreign Keys and Tenant Scoping

If two tenants share colliding `order_ref` values, joining solely on `order_ref` corrupts outputs and leaks cross-tenant data. Enforce **composite tenant-aware keys** and verify authorization under trusted roles.

~~~sql
-- Illustrative tenant-scoped join in a sandbox.
SELECT o.tenant_ref, o.order_ref, o.status
FROM app_private.delivery_orders AS o
JOIN app_private.delivery_assignments AS a
  ON a.tenant_ref = o.tenant_ref
 AND a.order_ref = o.order_ref
WHERE o.tenant_ref = 'TENANT-DEMO-1';
~~~

`delivery_assignments` is an **illustrative placeholder** not created in the earlier SQL setup. Real implementations must define full constraints and schemas; never copy snippets verbatim as complete migrations.

### 16.2. Inference Across Multiple Views

A role allowed to `SELECT` individually "benign" views may join them to re-identify individuals. Audit **effective privileges across every view accessible to a role**, rather than reviewing views solely in isolation.

### 16.3. Sharing Overly Exact Timestamps

Status, zone, and millisecond timestamps frequently uniquely pinpoint records. Where consumers need daily summaries, apply **time bucketing** or aggregation—while still evaluating small-group risks.

### 16.4. Do Not Overestimate Opaque IDs

Opaque `order_ref` strings fail to protect data if public lookup endpoints exist or identical references go to multiple recipients. Scope identifiers per purpose/recipient when warranted, maintaining mappings strictly inside controlled boundaries.

## 17. Aggregate Views and Small-Group Inference

BI might need per-zone counts instead of raw orders:

~~~sql
CREATE VIEW data_contract.demo_zone_metrics_v1 AS
SELECT
    delivery_zone AS zone_code,
    COUNT(*) AS order_count
FROM app_private.delivery_orders
WHERE tenant_ref = 'TENANT-DEMO-1'
GROUP BY delivery_zone;
~~~

This reduces row-level exposure, yet is **not automatically safe for public sharing**. If a zone holds just one order, counts leak individual activity; combining filters/time windows reconstructs records.

### 17.1. Core Risks

- **Small cells:** Groups of one or few records.
- **Differencing:** Comparing overlapping views to isolate a single record.
- **Membership inference:** Inferring whether an individual/order belongs to a cohort.
- **Attribute inference:** Deducing statuses/types from aggregates.
- **Temporal snapshots:** Diffing identical metrics across two points in time.
- **Joinability:** Correlating dashboards with external datasets.

### 17.2. Do Not Rely on `HAVING` as Sufficient Proof

Minimum row thresholds mitigate simple exposures yet **fail against differencing and repeated queries**. Combine cell suppression, coarsening, query budgets, rate controls, fixed approved reports, or formal privacy mechanisms matched to the threat model and purpose.

### 17.3. Dynamic Ad-Hoc Querying

Letting BI users add arbitrary filters and `GROUP BY` dimensions enables differencing attacks. **Static approved aggregate views** or policy-enforced semantic layers govern risk far better than arbitrary SQL over raw tables.

### 17.4. Never Derive Legal Safety Solely from Group Size

No universal constant `k` guarantees safety or legal compliance across all jurisdictions and data types. Always combine **context, applicable standards, attacker models, and data owner reviews**.

## 18. View Schema Evolution: Avoiding `SELECT *` and Unintended Exposure

`SELECT *` inside a view binds differently depending on DBMS schema-binding rules at creation or refresh time. When base tables gain sensitive columns, outputs may **shift unexpectedly across engines and migrations**. Always write **explicit column projections** for stable contracts.

### 18.1. Schema Evolution Example

~~~text
V1: orders(status, updated_at, zone)
V2: orders(status, updated_at, zone, recipient_phone)
V3: orders(status, updated_at, zone, health_delivery_note)
~~~

If migrations rebuild views using `SELECT *` or ORMs generate `SELECT *`, newly added sensitive fields flow straight to BI/partners. Inspect **source diffs, generated SQL, view definitions, effective grants, and API serializers**.

### 18.2. Contract Versioning

Clean governance pattern:

~~~text
data_contract.partner_delivery_status_v1
data_contract.partner_delivery_status_v2
data_contract.internal_order_case_v1
~~~

- V1 retains strictly approved fields/semantics.
- V2 adds/changes fields only after owner approval and tests.
- Recipients migrate gracefully under plan rather than abrupt breaking swaps.
- V1 gets deprecated and `REVOKE`d when retired.
- Never silently grant both V1 and a wider V2 without reviewing purpose.

### 18.3. Careful with `CREATE OR REPLACE VIEW`

PostgreSQL restricts column-list/shape alterations via `CREATE OR REPLACE`; incompatible edits require planned migrations. Never blindly run `DROP CASCADE` in production over active consumers/grants/dependencies—inspect the **dependency graph** and rollout plan.

### 18.4. View Names vs. Data Contracts

View names like `safe` or `anonymized` are claims, not evidence. Review actual **SQL definitions, data categories, recipients, row policies, transformations, and test results**.

## 19. Materialized Views: Copies Requiring Independent Lifecycles

**Materialized views** persist computed results rather than evaluating queries live. They are **physical data assets/replicas** carrying storage, owners, privileges, refresh schedules, backups, and retention.

### 19.1. Why Risks Differ from Logical Views

| Dimension | Logical View | Materialized View |
| --- | --- | --- |
| Dedicated storage | Usually no | Yes |
| Data freshness | Live source/query time | Bound to refresh point |
| Source row deletion | Reflects update on query | Persists stale rows until refresh/cleanup |
| RLS/privileges | Owner/invoker/engine dependent | Materialized object enforces separate privileges |
| Backups/copies | Covered in source DB backups | Materialized snapshots also persist |
| External exports | Via query | Via query and persisted tables |
| Source classification change | Review view logic/grants | Review stored contents, labels, lifecycle |
| Keys/region | Source storage | Target storage/keys/location |

### 19.2. PostgreSQL Illustration

~~~sql
-- Sandbox only; never materialize real PII for demos.
CREATE MATERIALIZED VIEW data_contract.demo_status_counts_mv
AS
SELECT
    status,
    COUNT(*) AS order_count
FROM app_private.delivery_orders
WHERE tenant_ref = 'TENANT-DEMO-1'
GROUP BY status
WITH DATA;
~~~

### 19.3. Refreshes Alone Do Not Solve Everything

After source rows are deleted or corrected, materialized views need **engine-appropriate refreshes/rebuilds** to clear stale values. Yet **exports, snapshots, caches, CDC streams, and partner copies** persist separately—never mark all targets deleted simply because a refresh finished.

### 19.4. Privileges on Materialized Views

Audit **`SELECT` on materialized objects**, refresh job/owner privileges, underlying source grants, KMS/IAM, direct BI access, and backup lifecycles. Elevated refresh jobs combined with flawed SQL can accidentally materialize restricted columns/rows.

### 19.5. When to Use Materialized Views

Use them to speed up approved aggregate metrics—while explicitly managing them as **physical copies with owners, purposes, classifications, retention, and deletion plans**, never as passive privacy controls.

## 20. Performance: Views Can Be Slow or Produce Unpredictable Plans

Views organize data governance cleanly, though performance depends on query structure and engine behavior:

- Narrow column projections cut bytes read/transferred.
- Optimizers may push `WHERE` predicates down into table scans.
- Complex `JOIN`s/aggregations consume CPU/I/O.
- **Security barriers** block certain predicate pushdowns.
- RLS policies and UDFs complicate query planning.
- Materialized views speed reads while introducing refresh/copy overhead.
- Base-table indexes must align with view predicates.
- Query plans can shift after migrations, indexing, or statistics updates.

### 20.1. Benchmark Under Realistic Workloads

Never judge performance using 10 rows and an admin login. Test with:

1. Synthetic datasets modeling realistic skew and cardinality.
2. Exact runtime roles and views.
3. Positive/negative queries across tenants and cases.
4. P50/P95 latency, bytes, CPU, I/O, and plan stability.
5. Impact of security barriers or RLS.
6. Peak traffic and concurrent multi-tenant mixes.
7. Zero raw SQL binds or phones logged during profiling.

### 20.2. Never Drop Protection Filters for Speed

If tenant `WHERE` clauses slow down queries, tune indexes, schemas, or scoped caches—**never grant roles raw full-table `SELECT`**. Optimizations must preserve authorization invariants.

### 20.3. Scope-Aware Caching

A cache storing tenant A view outputs must never serve tenant B merely because SQL text matches. Partition cache keys by **effective authorization scope and policy version**, invalidating on revocations, deletions, or reclassifications per risk.

## 21. Spring Boot: Separating View Reads from Table Writes

Java/Spring Boot services can separate **write services** holding narrow table mutation privileges from **reporting/query services** limited solely to approved views. This reinforces least privilege without replacing API security.

### 21.1. Layered Design

~~~mermaid
flowchart TD
    A[HTTP Controller] --> B[Authenticated principal + policy check]
    B --> C[Status Query Service]
    C --> D[View-only DB connection]
    D --> E[(data_contract approved view)]
    E --> F[(private base tables)]
    G[Write/Command Service] --> H[Separate writer DB identity]
    H --> F
    I[View/version access registry] --> C
    J[Audit/verification] --> B
    J --> D
~~~

### 21.2. Narrow DTOs

~~~java
import java.time.OffsetDateTime;

public record PartnerOrderStatus(
    String orderRef,
    String status,
    OffsetDateTime updatedAt
) {}
~~~

Never back reporting DTOs with a full `OrderEntity` holding phones, addresses, and notes while relying on Jackson `@JsonIgnore` to hide fields. If ORMs already `SELECT` the table, drivers and app RAM absorbed unnecessary raw fields.

### 21.3. Parameterized `JdbcTemplate` Query

~~~java
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.OffsetDateTime;
import java.util.List;
import org.springframework.jdbc.core.JdbcTemplate;

public final class PartnerStatusRepository {
    private final JdbcTemplate jdbcTemplate;

    public PartnerStatusRepository(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    public List<PartnerOrderStatus> listApprovedStatuses(
            int maxRows) {
        if (maxRows < 1 || maxRows > 100) {
            throw new IllegalArgumentException(
                "maxRows outside approved range");
        }
        return jdbcTemplate.query(
            """
            SELECT order_ref, status, updated_at
            FROM data_contract.partner_tenant_demo_1_v1
            ORDER BY updated_at DESC
            LIMIT ?
            """,
            ps -> ps.setInt(1, maxRows),
            (rs, rowNum) -> map(rs)
        );
    }

    private static PartnerOrderStatus map(ResultSet rs)
            throws SQLException {
        OffsetDateTime updated =
            rs.getObject("updated_at", OffsetDateTime.class);
        return new PartnerOrderStatus(
            rs.getString("order_ref"),
            rs.getString("status"),
            updated
        );
    }
}
~~~

This is an **illustrative Java/Spring JDBC example**, not a production endpoint. The view is fixed to `DEMO-1`; callers cannot inject tenant/view identifiers. Production multi-tenant architectures must implement **trusted mappings, server-side authorization, DB roles/RLS, or approved view provisioning**.

### 21.4. Check API Authorization Before Querying the DB

A DB role restricted to a view does not verify whether a specific web user may read records inside that tenant. Controllers/services must validate **actor, resource ownership, purpose, rate/bulk caps, and record scope** prior to calling repositories.

### 21.5. Connection Pools and Role Context

When pools share one service DB account across web users, the DB sees **one single principal** unless trusted per-transaction context binding is deliberately engineered. Never blindly `SET` a session variable from `request.tenantId` and call it safe RLS. Test pool reuse across exceptions, timeouts, rollbacks, and async flows.

## 22. ORMs, Lazy Loading, and Accidental Table Reads

Applications can define clean views while legacy ORM entities quietly hit base tables elsewhere.

### 22.1. Common Pitfalls

- JPA `findAll()` on `OrderEntity` loading unapproved phones/addresses.
- Lazy loading triggering `CustomerEntity` queries during JSON serialization.
- `EntityGraph` or `JOIN FETCH` silently widening reads.
- `Pageable` count queries running over broadly granted base tables.
- Admin dashboard native queries running `SELECT *`.
- Reporting connectors reusing DBA credentials instead of view-only roles.
- Stored procedures emitting raw unprojected rowsets.
- Hibernate SQL debug logging emitting bind values into telemetry.
- Flyway/Liquibase migration roles reused at runtime.
- Mocked repository tests missing live base-table queries.

### 22.2. Runtime Verification

Execute integration tests under the **view-only DB identity**, inspect **safe SQL statement logs free of bind values**, and confirm expected endpoints touch strictly the contract schema. Direct base-table queries must fail at the database under this role.

### 22.3. Mapping ORMs Over Views

Read-only entities can map to views in many ORMs, yet require care around **primary keys, immutability, caching, dirty checking, schema migrations**, and SQL generation. For narrow reports, explicit DTOs + `JdbcTemplate`/typed SQL often remain clearer.

### 22.4. Never Implement Admin Fallbacks

Never write logic like "If view `SELECT` is denied, fall back to querying the base table with the admin pool." That constitutes an **authorization downgrade**; fail closed with safe error codes and resolve permissions cleanly.

## 23. Views Across Analytics, Warehouses, and Exports

Views frequently bridge apps, BI, warehouses, and partners. Inspect paths extending **beyond the database**:

| Consumer/Path | How Views Help | Traps |
| --- | --- | --- |
| BI SQL client | Exposes contract fields only | Local exports, direct table roles, nested views |
| Dashboard | Governed aggregates/filters | Public share links or raw drill-downs |
| Scheduled CSV | Queries from views | File copies, email attachments, object storage retention |
| Cloud data share | Exposes curated views/datasets | Vendor-specific owner/export/security semantics |
| CDC connector | Can project via custom setups | Native CDC usually reads base WAL/raw tables |
| Search index | Indexes only needed fields when fed by views | Stored snippets, OCR, embeddings, stale versions |
| External API | Serializers read restricted views | App user-level authorization still needed |
| Test DB | Views over synthetic fixtures | Out-of-contract production clones |
| Data lake | Curated outputs | Underlying raw lake/source persists |
| AI feature store | Minimal features | Feature/model lineage and leakage |
| Notebooks/ETL | Analysts query approved views | Connectors reusing broad credentials |

### 23.1. SQL Views Do Not Automatically Filter Native CDC

Native CDC tails transaction logs/base tables; a **DB view does not sanitize CDC streams**. Configure connector filters, producer field projections, recipient contracts, and DLQ retention independently.

### 23.2. Exports Are Physical Copies

CSV/Parquet/XLSX files pulled from views require **owners, content-based classifications, recipients, locations, retention, encryption, and disposal**. Controlling `SELECT` on a view still requires governing **download/export and onward sharing**.

### 23.3. Cross-Filtering Can Leak via Dashboards

Aggregate dashboards with unrestricted filters let analysts isolate individual rows. Audit **drill-downs, calculated fields, cached extracts, export buttons, embedded links, and row policies**.

### 23.4. AI/RAG Must Respect Purpose Bounds

Feeding models from curated views does not guarantee prompts, outputs, logs, or vector indexes stay safe. Export strictly task-relevant fields; strip free text and identifiers; check providers, regions, and retention.

## 24. Auditing and Tracing View Access

Effective audits answer:

- Which DB actor/workload queried the view?
- Which service/role connection path ran?
- Which view/schema/version and approved purpose applied?
- Did API/DB return `ALLOW` or `DENY`?
- Were row/field scopes enforced?
- Were there bulk exports, anomalous query rates, or grant changes?
- Who altered view definitions, owners, or grants?
- After policy changes, which roles retain stale rights?
- Did any ETL/connector copy outputs externally?

### 24.1. Never Log Raw Query Parameters

SQL logs/APMs capturing bind parameters expose phones, `orderRef`s, and `customerRef`s. Log **sanitized operation IDs, `viewRef`, query classes, row-count bands, `traceId`, and `auditEventRef`**. Protect linkable audit metadata appropriately.

### 24.2. Database Audits Differ from Application User Audits

When all web traffic shares one service DB account, DB logs see only that service role. Tracing individual human access requires **application audits recording authenticated actors, authorized resource scopes, and outcomes**—never client-supplied IDs.

### 24.3. Sampled Traces Are Not Complete Audits

Distributed tracing frequently samples requests and drops events. Sensitive access tracking requires dedicated **policy-driven audit pipelines** storing minimal metadata with integrity protection—never rely on sampled `db.query` spans as complete evidence.

### 24.4. Securing Access to Audit Logs

Audit trails expose tenant/asset IDs, query patterns, and operational metadata. Apply strict RBAC, retention, and deletion/hold rules so audit stores do not become shadow copies of sensitive databases.

## 25. Retention, Deletion, and Corrections with Views

Logical views do not create separate base tables, yet copies accumulate around them:

- Base tables still hold raw rows.
- Materialized views preserve old refreshes.
- Exports and BI extracts create static copies.
- Read replicas/snapshots/backups keep historical state.
- Search/vector indexes persist source fields.
- CDC retries/DLQs retain change payloads.
- Misconfigured logs/audits store query inputs/outputs.

### 25.1. Source Deletion and View Visibility

When source rows update/delete, ordinary logical views reflect changes subject to DBMS transaction isolation/snapshots. Yet never assume caches, replicas, or open transactions update instantaneously—track **isolation, replication lag, active sessions, and downstream copies**.

### 25.2. Retention Does Not Mean Operational Read Rights

Records retained under preservation holds may **no longer be served to couriers or BI**. Operational views must filter/exclude records whose processing purpose ended while restricted vaults hold required preservation copies. Do not rely on `WHERE deleted_at IS NULL` in one view as your entire retention engine.

### 25.3. Soft Deletes, Tombstones, and Restores

Views respect active soft-delete flags, yet materialized views or CDC replays can bring old rows back. **Restores must reapply current deletion/correction/revocation ledgers and verify effective access before serving**.

### 25.4. Handling Classification Upgrades on Existing Views

If an `Internal` column gets upgraded to `Restricted`, audit every view exposing it even if SQL definitions did not change. You may need to **revoke grants, update projections, swap access roles, rotate service credentials, or invalidate exports**.

### 25.5. Data Accuracy Matters Too

If a `customerRef` is misassigned, status views can expose the wrong customer's record, causing real harm beyond privacy leaks. Corrections must propagate across **sources and derived copies**, not merely catalog tags.

## 26. When Are Views Alone Insufficient?

| Scenario | Why Views Alone Fall Short | Additional Control Needed |
| --- | --- | --- |
| Multi-tenant web identity | Views do not know the end user | App auth + RLS/trusted identity binding |
| Direct table grants | Readers bypass the view | Revoke/grant graph review + separate identities |
| Dynamic row assignments | Assignments shift rapidly | Authoritative policy decisions/row filters |
| Sensitive UDF errors | Errors/timing leak hidden values | Function and security-barrier reviews |
| Unstructured free text | Content defies schema labels | Field minimization, DLP/reviews |
| Raw CDC connectors | Tail WAL/base tables directly | Producer/CDC projections and queue policies |
| Bulk exports | Outputs leave DB control | Export approvals, DLP, retention |
| Materialized/cached data | Stale snapshots survive source edits | Refresh, expiry, delete/restore gates |
| DB admins/superusers | Bypass standard view barriers | Privileged access management and audits |
| Cross-source inference | Joins/aggregates re-identify | Query and recipient privacy reviews |
| External partners | Usage sits outside DB perimeter | Contracts, residency, onward-copy controls |
| Compromised app creds | Attackers inherit full service scope | Least-privilege scope, rotation, monitoring |
| SQL injection | Alters caller queries | Parameterized SQL, safe query builders |
| View schema drift | `SELECT *` rebuilds expose new columns | Versioned contracts, CI regression checks |
| Document/object sharing | SQL views cannot redact PDFs/OCR | Document redaction and object ACLs |
| AI prompts/outputs | Models create derived copies | Provider/export policies and model governance |

### 26.1. Thoughtful Defense in Depth

Not every database warrants ten redundant policy engines. Match controls to your **threat model**, assigning clear layers: classification, source ownership, DB roles/RLS, view contracts, application auth, export controls, and lifecycle. Verify whether a single failed control exposes raw fields.

### 26.2. When Workflows Need Writes

Logical views can be updatable under narrow DBMS rules, yet minimal-exposure views should usually stay **`SELECT`-only**. Route mutations through dedicated **command services** enforcing transactions, validation, and permissions rather than enabling view `UPDATE`/`DELETE`.

### 26.3. Be Honest About Privileged Insiders

Superusers and backup admins can often read underlying raw files outside views. Pair views with **privileged access controls, key separation, auditing, time-bound break-glass, and organizational controls**; views primarily constrain ordinary readers.

## 27. Data Contracts and Policy-as-Code for Views

Define data contracts ahead of SQL migrations:

~~~yaml
dataContractRef: partner_delivery_status_v1
sourceAssetRef: delivery_orders
sourceOwnerRef: ORDER_DATA_OWNER
approvedPurposeRef: delivery_status_reporting
recipientRoleRef: partner_status_reader
fieldCategoryRefs:
  - operational.status
  - business.opaque_order_reference
sensitivityRef: Confidential
allowedFields:
  - order_ref
  - status
  - updated_at
forbiddenFields:
  - customer_ref
  - recipient_phone
  - delivery_address
  - delivery_note
tenantScopeMode: fixed_partner_scope_demo
allowedActions: [SELECT]
baseTableDirectSelect: forbidden
viewSecurity:
  ownerRoleRef: reporting_view_owner
  securityBarrier: review_required
  rowPolicyRef: APPROVED_PARTNER_TENANT_SCOPE
  noUntrustedSessionTenant: true
  sqlFunctionReviewRequired: true
resultRestrictions:
  maxRowsPerRequest: 100
  bulkExport: separately_approved
version: 1
lifecycle:
  reviewOnClassificationChange: true
  reviewOnSchemaChange: true
  reviewOnRecipientChange: true
  reviewOnSourceDeletion: true
auditPolicyRef: safe_query_access_audit
~~~

This is **illustrative logic YAML**, not self-enforcing DBMS configuration. Never cite YAML as enforcement evidence while `GRANT`/RLS/queries still allow bypasses.

### 27.1. Contract Roles and Owners

- **Data owner:** approves fields, categories, and purpose.
- **DB owner/platform:** engineers roles, schemas, view ownership, RLS, and migrations.
- **Consumer owner:** documents tasks, query shapes, volumes, and retention.
- **Security/privacy:** reviews labels, inference, cross-tenant boundaries, and sharing.
- **Operations/SRE:** handles monitoring, performance, backups/restores, and incidents.
- **Verifier:** executes live permission probes using actual principals.

### 27.2. Never Auto-Downgrade Because Views Return Fewer Columns

A narrow three-column output can still identify individuals via `orderRef` or cross-dataset joins. View output classification depends on **actual content, linkability, and purpose**, not column count.

### 27.3. Versioned Releases Have Real Semantics

Adding a column in Contract V2 does not entitle V1 recipients to auto-upgrade. Require **owner approvals, migrations, updated grants, and negative tests** prior to release; ensure rollbacks never reopen stale excessive rights.

## 28. Migration Plan: Moving from Table `SELECT` to View `SELECT`

Never blindly revoke all table privileges on a running system without impact checks, nor leave broad table access open indefinitely after introducing views. Migrate in controlled stages with clear acceptance criteria.

### 28.1. Step 1 — Inventory Read Paths

- Which services, users, and roles connect to the DB?
- Which tables and columns do live queries access?
- Which credentials do BI/notebooks, dashboards, ETL, CDC, backups, migrations, and cron jobs use?
- Where do prepared queries, stored functions, ORM navigation, or lazy loads run?
- Do query logs, errors, or traces record sensitive parameters?
- Which roles hold direct/inherited `SELECT`, `CREATE`, `EXECUTE`, `BYPASSRLS`, or ownership?
- Does each consumer have a documented owner, purpose, and retention?

Never copy raw queries/results into audit artifacts just to build an inventory; capture **sanitized SQL fingerprints, object references, and privilege graphs**.

### 28.2. Step 2 — Design Contracts and Views

- Create explicit field/row view projections.
- Separate **reporting, status APIs, partners, support cases, and analytics**.
- Ground tenant/purpose filters in **authoritative sources**.
- Assess joins, UDFs, and aggregate inference.
- Choose view ownership and RLS/invoker semantics matching the DBMS.
- Define versioned names and deprecation schedules.
- Set latency goals and query budgets.
- Never label unreviewed outputs as `Public`.

### 28.3. Step 3 — Provision View-Only Roles and Test in Parallel

In sandboxes/staging (**avoiding raw production clones unless strictly authorized**), replicate runtime roles/connections and test:

- Authorized recipients `SELECT` views cleanly.
- Base-table `SELECT` under identical credentials fails.
- Out-of-contract columns remain inaccessible.
- Cross-tenant and expired assignments fail closed.
- Exports/APIs emit zero raw unapproved fields.
- View ownership and role inheritance pass review.
- Performance stays within budgets.
- Business accuracy holds without excess sensitive fields.

### 28.4. Step 4 — Switch Applications and Revoke Legacy Privileges

- Point repositories/BI tools to approved view versions.
- Switch connections to view-only credentials.
- Revoke unnecessary base-table grants and clean up inherited roles.
- Retire or rotate obsolete broad credentials.
- Lock down direct query access in consoles/notebooks.
- Monitor errors systematically—never fall back to admin `SELECT`.
- Block future broad grants in IaC/DB migration CI checks.

### 28.5. Step 5 — Effective Verification and Ongoing Review

Post-rollout, verify live access using **actual runtime credentials**, including fresh connections, pooled sessions, and direct SQL clients. Log per-role evidence and open gaps. If any recipient keeps direct `SELECT` via another role, status cannot be `FULLY VERIFIED`.

### 28.6. Safe Rollback Strategy

If a new view triggers latency or contract bugs, rollback must never reopen full-table `SELECT` to all readers. Fall back to an **earlier approved view version**, temporarily disable affected endpoints, or ship an owner-approved minimal projection patch.

## 29. SQL Probes: Testing View-Only Access in PostgreSQL

### 29.1. Inspecting View Metadata and Definitions

In a PostgreSQL sandbox, check:

~~~sql
-- List views in the contract schema.
SELECT
    table_schema,
    table_name,
    view_definition
FROM information_schema.views
WHERE table_schema = 'data_contract'
ORDER BY table_name;
~~~

For security-sensitive views, definitions expose column names and filter predicates; restrict execution to **authorized auditor/admin roles**. One `information_schema` query may omit engine-specific security flags or function dependencies; consult version-matched system catalogs.

### 29.2. Probing Effective Table Privileges

~~~sql
SELECT
  has_schema_privilege(
    'partner_status_reader',
    'data_contract',
    'USAGE'
  ) AS contract_schema_usage,
  has_table_privilege(
    'partner_status_reader',
    'data_contract.partner_tenant_demo_1_v1',
    'SELECT'
  ) AS can_select_approved_view,
  has_table_privilege(
    'partner_status_reader',
    'app_private.delivery_orders',
    'SELECT'
  ) AS can_select_source_table;
~~~

View-only expectations: `true`, `true`, `false`. These probes alone are partial; **role inheritance, ownership, `EXECUTE`, RLS, external paths, and privileged roles** still require inspection.

### 29.3. Confirming Output Columns Exclude Sensitive Fields

~~~sql
SELECT
  column_name,
  data_type
FROM information_schema.columns
WHERE table_schema = 'data_contract'
  AND table_name = 'partner_tenant_demo_1_v1'
ORDER BY ordinal_position;
~~~

Expected columns: `order_ref`, `status`, `updated_at`. No `recipient_phone`, `delivery_address`, or `delivery_note`—though schema metadata never proves row filtering works.

### 29.4. Practical Negative Tests

~~~text
Run with actual partner reader login:
  SELECT order_ref, status, updated_at
  FROM data_contract.partner_tenant_demo_1_v1;
  EXPECT: only tenant DEMO-1 rows

  SELECT recipient_phone
  FROM app_private.delivery_orders;
  EXPECT: permission denied

  SELECT *
  FROM data_contract.partner_tenant_demo_1_v1;
  EXPECT: only approved projected fields

  SELECT *
  FROM data_contract.some_unreviewed_view;
  EXPECT: denied unless independently approved

  EXPORT/BULK QUERY:
  EXPECT: limits and recipient policy enforced elsewhere
~~~

### 29.5. Verify Row Scope, Not Just Row Counts

Checking that "100 rows returned" proves nothing about isolation. Seed **synthetic canary tenants A and B with matching `orderRef`s** across lifecycle states and assert **zero tenant B rows** appear under tenant A credentials.

### 29.6. Mind Test Identities and Connection Pooling

`SET ROLE` simulates privileges in-session yet carries membership and GUC nuances; supplement tests using **real database login roles** and live pooling configurations. Test pools after exceptions and rollbacks to prevent context leakage.

## 30. Verification Ledger and Quality Metrics

Store granular per-view/per-recipient evidence instead of a boolean `isSecure` flag.

~~~json
{
  "reviewRef": "DB-VIEW-REVIEW-DEMO-021",
  "sourceAssetRef": "DELIVERY-ORDERS-DEMO",
  "viewRef": "PARTNER-STATUS-V1",
  "purposeRef": "delivery_status_reporting",
  "recipientRoleRef": "PARTNER-STATUS-READER",
  "classificationDecisionRef": "CLASSIFICATION-DEMO-V4",
  "checks": [
    {
      "checkCode": "VIEW_COLUMNS_ONLY",
      "result": "VERIFIED",
      "evidenceRef": "EVIDENCE-COLS-DEMO"
    },
    {
      "checkCode": "NO_DIRECT_TABLE_SELECT",
      "result": "VERIFIED",
      "evidenceRef": "EVIDENCE-BASE-DENY-DEMO"
    },
    {
      "checkCode": "TENANT_SCOPE_ISOLATION",
      "result": "VERIFIED",
      "evidenceRef": "EVIDENCE-TENANT-DEMO"
    },
    {
      "checkCode": "EXPORT_COPY_LIFECYCLE",
      "result": "PENDING_REVIEW",
      "evidenceRef": null
    }
  ],
  "overallState": "PARTIAL"
}
~~~

This is an illustrative record, not production evidence. `PARTIAL` is the accurate status when SQL paths pass verification while scheduled CSV exports remain pending review.

### 30.1. Clear Verification States

| State | Meaning |
| --- | --- |
| `DESIGNED` | SQL contract/grants drafted |
| `APPROVED` | Owner/policy approved scope |
| `DEPLOYED` | View/grants provisioned |
| `APPLIED` | Config/ACL/DBMS confirmed updates |
| `EFFECTIVE_ACCESS_VERIFIED` | Live allow and deny probes succeeded |
| `PRIVACY_REVIEWED` | Outputs, joins, and inference assessed |
| `PARTIAL` | Certain targets/paths await verification |
| `UNKNOWN` | Evidence missing |
| `CONFLICTED` | Owners/policies disagree |
| `REVOKED` | Privileges requested or removed per target state |
| `DISPOSED_VERIFIED` | Physical copies handled per evidence |

Never treat `DEPLOYED` or `GRANT SUCCESS` as verified security.

### 30.2. Metrics to Track

| Metric | Measurement Goal | Limitations |
| --- | --- | --- |
| `% view-only consumers` | Progress shrinking table privileges | Masks tenant gaps if RLS is broken |
| `Direct base SELECT grants` | Surfaces broad readers | Misses ownership/bypass/external channels |
| `Views using SELECT *` | Flags schema-drift exposure | Does not alone quantify leaked sensitivity |
| `Unknown owner/purpose` | Flags governance gaps | Prioritize by data risk |
| `View row-filter coverage` | Checks row policies per recipient | Mere `WHERE` presence is insufficient |
| `Sensitive column exposure` | Detects views holding out-of-purpose PII | Scanners suffer false negatives |
| `View schema change count` | Triggers timely re-reviews | Metadata edits do not always increase risk |
| `Query P95/CPU` | Spots post-migration slowdowns | Never drop authz to boost speed |
| `Wrong-tenant denied probes` | Detects tenant-isolation regressions | Synthetic tests cannot cover every edge case |
| `Materialized refresh lag` | Tracks freshness and stale deleted rows | Refreshing does not erase downstream exports |
| `Export volume by role` | Tracks bulk exfiltration risk | Legitimate batch jobs can be large |
| `View permission drift` | Catches altered grants/memberships | Requires action/owner triage |
| `Deletion propagation lag` | Checks whether deleted records linger | Source deletion never guarantees copy cleanup |
| `Unverified external consumers` | Highlights out-of-visibility paths | Inventories may remain incomplete |

### 30.3. Keep Sensitive Data Out of Metrics

Never attach customer emails or `orderRef`s as metric labels; emit **`viewRef`, role classes, policy revisions, data categories, result codes, and count bands**, keeping detailed audits strictly access-controlled.

## 31. Incident Response When a View Leaks Excess Data

Incidents occur when BI receives `SELECT` on a view accidentally rebuilt with raw phone numbers, or a role bypasses an API by querying base tables directly.

### 31.1. Response Workflow

1. **Detection:** DLP alerts, access audits, SQL probes, user reports, or query anomalies.
2. **Scoping:** identify `viewRef`/version, base tables, fields, tenants/records, recipients, and timeframes.
3. **Containment:** revoke excess grants/roles, throttle exports, or disable affected report endpoints cleanly without breaking unrelated services.
4. **Evidence preservation:** save query fingerprints, grants, migrations, policy versions, and access logs without dumping raw rows into tickets.
5. **Impact assessment:** distinguish unused broad grants from actual queries, downloads, or onward partner sharing.
6. **Code/DDL review:** inspect `SELECT *`, view owners, RLS, functions, sibling views, and ORM fallbacks.
7. **Downstream copy review:** audit BI extracts, CSV/XLSX files, CDC topics, object storage, emails, logs, and snapshots.
8. **Credential hygiene:** rotate/revoke exposed service accounts or tokens per scope.
9. **Root-cause fix:** repair contracts, grants, RLS, CI gates, minimization, and role isolation.
10. **Regression testing:** verify cross-tenant blocks, base-table denials, narrow fields, bulk caps, and restore behavior.
11. **Notifications/obligations:** follow governing policies, contracts, and applicable regulations without inventing ad-hoc deadlines.
12. **Close with evidence:** record per-path access remediation and per-target copy disposal; flag unknowns openly.

### 31.2. Never Blame One Missing `WHERE` Clause

Root causes frequently involve **runtime reuse of migration roles, inherited group grants, owner RLS bypasses, `SELECT *` views, privileged UDFs, or raw-source connectors**. Audit the entire privilege graph before declaring closure.

### 31.3. Restores Must Block Stale Grants

Pre-incident backups preserve outdated views and grants. Restore into an isolated zone and reapply **current classifications, role grants, RLS policies, and revocation/deletion ledgers** before allowing BI or app queries—never let restored stale roles touch raw data.

## 32. Case Study: Enforcing View-Only Access for Delivery Partners and Reporting

### 32.1. System Landscape

A logistics platform stores:

~~~text
delivery_orders(
  tenant_ref,
  order_ref,
  customer_ref,
  recipient_name,
  recipient_phone,
  delivery_address,
  delivery_note,
  status,
  delivery_zone,
  updated_at
)

delivery_assignments(
  tenant_ref,
  order_ref,
  courier_ref,
  assigned_at,
  ended_at
)

delivery_evidence(
  tenant_ref,
  order_ref,
  document_ref,
  pdf_object_ref,
  classification,
  hold_state
)

recipients:
  customer_api
  courier_mobile
  support_case_service
  partner_reporting
  bi_analytics
  backup_restore
~~~

### 32.2. Problematic Current State

1. Reporting roles hold full-table `SELECT` on `delivery_orders`.
2. Dashboards display status yet DB connectors pull wide column sets.
3. Partners share one read-only DB login across multiple contracts.
4. Tenant filtering sits inside client-side BI reports rather than DB enforcement.
5. Free-text `delivery_note` contains secondary phone numbers and sensitive remarks.
6. An old view uses `SELECT *` and remains accessible to an external group.
7. RLS is absent or bypassed via table-owner connection roles.
8. Materialized reporting views retain pre-deletion/pre-correction rows.
9. CSV exports sit in unowned SaaS folders.
10. CI clones production DBs directly for migration testing.
11. DR/backup restores risk reinstating legacy broad grants.
12. Partner BI needs solely status and time bands, never raw contacts.

### 32.3. Per-Recipient Data Contracts

| Consumer | Needed Data | Proper Boundary |
| --- | --- | --- |
| Customer status | User's own order status | Authenticated API + trusted record ownership |
| Courier app | Active assignment and essential drop-off fields | Case/assignment permission, time-bound |
| Support case | Assigned case and approved evidence | Role/case-bound API, protected raw logs |
| Partner status | Opaque `shipmentRef`/status/time | Recipient/tenant-scoped view, narrow `GRANT` |
| BI analytics | Zone/time buckets and counts | Aggregate view reviewed for inference |
| DR operator | Backups within recovery scope | Privileged isolated restore with audit |
| QA | Synthetic orders | Zero raw production data |

### 32.4. Target Views and Privileges

~~~text
app_private.delivery_orders
  |
  +--> data_contract.partner_status_v1
  |      fields: opaque_order_ref, status, updated_at
  |      rows: trusted partner/tenant boundary
  |      grants: partner_status_reader
  |
  +--> data_contract.bi_zone_counts_v1
  |      fields: zone, count, time_bucket
  |      privacy review: small groups / joins
  |      grants: bi_analyst_view_reader
  |
  +--> app support/courier authorized services
         case/assignment scoped; raw only if purpose allows

Separate identities:
  migration_admin != application_writer != partner_reader
  backup_operator != BI_reader
~~~

### 32.5. Rollout Plan

1. **Inventory** tables, data categories, grants, owners, and existing copies.
2. Confirm minimal fields required by partners/BI; keep customer contacts inside private schemas.
3. Source tenant/recipient/assignment logic from authoritative identity/contract systems.
4. Design `partner_status_v1` with explicit columns, row scope, and zero direct table access.
5. Design `bi_zone_counts_v1` with aggregates and small-group inference review.
6. Provision a dedicated low-privilege view owner and separate reader roles per DBMS rules.
7. Review **RLS owner/invoker/security-barrier semantics**; never trust raw session variables as tenant proof.
8. Build and test DDL/grants in a synthetic multi-tenant sandbox.
9. Migrate Spring/JDBC/BI queries to views; strip raw SQL parameter logging.
10. Revoke legacy direct `SELECT` and wide group memberships.
11. Inspect privileged paths including functions, materialized/legacy views, and backups.
12. Run negative tests with actual runtime logins and SQL clients.
13. Restrict/protect CSV exports, scheduled jobs, and SaaS copies.
14. Reconcile materialized refreshes, caches, and deletion/correction ledgers.
15. Rehearse restoring views/grants from older snapshots before production serving.
16. Record separate evidence for SQL views, APIs, BI exports, external recipients, and restores.
17. Enforce CI policy linting for new tables/columns/view grants and schema drift.
18. Monitor permission/label drift and review periodically per purpose.

### 32.6. Illustrative Rollout Evidence

~~~json
{
  "reviewRef": "DB-VIEW-ROLL-OUT-DEMO-023",
  "sourceAssetRef": "DELIVERY-ORDERS",
  "policyVersion": "VIEW-ACCESS-POLICY-V5",
  "targets": [
    {
      "targetRef": "PARTNER-STATUS-V1",
      "viewFieldsState": "VERIFIED",
      "baseTableAccessState": "DENIED_VERIFIED",
      "tenantIsolationState": "VERIFIED",
      "evidenceRef": "EV-PARTNER-DEMO"
    },
    {
      "targetRef": "BI-ZONE-COUNTS-V1",
      "viewFieldsState": "VERIFIED",
      "inferenceReviewState": "PENDING",
      "evidenceRef": "EV-BI-DEMO"
    },
    {
      "targetRef": "LEGACY-CSV-EXPORTS",
      "dispositionState": "EXTERNAL_COPIES_UNKNOWN",
      "evidenceRef": null
    },
    {
      "targetRef": "BACKUP-RESTORE-GATE",
      "policyReconciliationState": "PENDING_DR_TEST",
      "evidenceRef": null
    }
  ],
  "overallState": "PARTIAL"
}
~~~

This outcome is illustrative. Never mark the overall rollout `VERIFIED` while BI inference checks or copy cleanup remain pending.

### 32.7. Self-Check Questions

1. Does granting `SELECT` on a view automatically revoke `SELECT` on the base table?
2. Why is using `SELECT *` inside a data-contract view risky?
3. How do default views and `security_invoker` views differ in PostgreSQL?
4. Does RLS protect a phone column if the role still has full-table `SELECT`?
5. Why can `current_setting('app.tenant_ref')` fail as a tenant boundary?
6. What failures occur when a view joins two tables without a tenant key?
7. How do materialized views differ from logical views regarding retention and erasure?
8. Why do CSV exports pulled from a view still need separate governance?
9. Do security barriers eliminate all timing side channels?
10. When a `NOLOGIN` DB role holds view privileges, how do runtime connections acquire access?
11. Why might revoking a child role leave base-table privileges intact?
12. When web users share one DB service account, what must application auditing capture?
13. How can backup restores resurrect obsolete broad grants?
14. Why does dropping precision in a view not automatically anonymize outputs?
15. Which negative tests prove view-only enforcement?
16. If a view query slows down, should you grant an admin table `SELECT` role as a "quick fix"?

## 33. End-to-End Test Suite: Views Instead of Tables

| Test | Expected Result |
| --- | --- |
| Reporting role queries approved view | `SELECT` succeeds |
| Reporting role queries base table | Permission denied |
| Reporting role queries sensitive column | Permission denied or column absent |
| Reader inherits wide group role | Effective-access drift detected |
| `PUBLIC` retains direct table grants | Flagged and remediated |
| Role holds `CREATE` in private schema | Reviewed/denied per policy |
| Owner holds `BYPASSRLS` or superuser | Least-privilege check fails |
| Default view under owner with differing RLS | Effective rows match intended owner semantics |
| `security_invoker=true` lacking table grants | Catches intended isolation mismatch |
| View with `security_barrier` and leaky UDF | Side-channel/function review flags risk |
| User creates SQL function reading base tables | `EXECUTE`/owner audit catches path |
| `SELECT *` view inherits new column | CI schema regression fails |
| Recreated view loses row predicate | Negative tenant isolation test fails |
| Tenants A and B share identical `order_ref` | Zero cross-tenant join leakage |
| Client spoofs `tenant_ref=B` | Cannot bypass trusted server authorization |
| Untrusted `SET app.tenant_ref` | Rejected as authoritative DB identity |
| Status view returns `recipient_phone` | Field-contract test fails |
| Masked last-4 digits + unique timestamp | Triggers privacy/re-identification review |
| Aggregate bucket of size 1 | Not automatically labeled `Public` |
| Joining two approved views | Combined inference reviewed |
| SQL injection in filter parameter | Parameterized SQL + minimal DB role hold |
| ORM `findAll()` hits base table | Denied at runtime by DB privileges |
| `EntityGraph` pulls `CustomerEntity` | SQL capture catches unapproved read |
| JPA lazy load serializes street address | API contract test fails |
| SQL bind values logged in APM | Raw values stripped/blocked |
| App uses view-only DB connection | Correct restricted login verified |
| App connects with migration credentials | CI/runtime identity check fails |
| Connection pool reused across tenants A → B | Zero cross-tenant leakage |
| Report query omits `LIMIT` | Query budget/consumer check flags unbounded read |
| View `JOIN` duplicates order rows | Accuracy/cardinality test catches fan-out |
| Materialized view stale after deletion | Refresh/cleanup check flags drift |
| CDC producer tails raw table | Separate minimization/contract review triggered |
| BI CSV exported to shared folder | Copy lineage/permission/retention enforced |
| Search index adds OCR fields from view | Triggers derived-data classification review |
| Read replica holds wider role | Effective privileges verified per replica |
| Migration alters view owner | Owner/grant policy regression catches drift |
| Column upgraded to `Restricted` | Every downstream view re-reviewed |
| Record under legal hold | Source protected against blind erasure |
| Source deletion triggered | Serving views and downstream targets reconcile |
| Restore brings back old policy version | Current grants/RLS/deletions reapplied |
| Security audit relies on sampled traces | Flagged as incomplete audit coverage |
| Slow view query | Optimized without opening base-table privileges |
| View emits `unknown` data category | Restricted/reviewed; never `Public` default |
| User holds clearance for wrong purpose | Denied at app/contract layer |
| Partner requests an additional column | Requires new version, approval, and verification |
| Old view version deprecated | Grants revoked; remaining callers checked |
| Direct SQL console access by contractor | Blocked from base tables |
| Error message embeds raw note | Error sanitized to safe code |
| DB function `search_path`/trust bug | Code and privilege audit catches issue |
| Schema rename/drop breaks dependencies | Safe migrations; zero broad fallback |
| BI dashboard raw-row drill-down | Export/inference controls restrict path |
| Developer clones prod DB for tests | Synthetic/exception governance enforces policy |
| Unknown external snapshot | Marked `PARTIAL`/`UNKNOWN`, never `VERIFIED` |

### 33.1. Given–When–Then Scenarios

~~~text
Given:
  - user partner only needs delivery status
  - role is partner_status_reader
  - base table contains phone/address
When:
  - user queries partner_status_v1
Then:
  - only approved status fields are returned
  - direct SELECT on private table is denied
  - other tenant rows are not visible

Given:
  - app uses pooled DB sessions for tenants A and B
  - client sends tenant_ref manually
When:
  - caller B requests a record belonging to A
Then:
  - server-side authorization denies access
  - DB row scope remains correct
  - log/audit does not leak raw record

Given:
  - table receives new Restricted field after migration
  - view contract version is unchanged
When:
  - schema change CI runs
Then:
  - view field list is compared with approval
  - no new raw field is exposed automatically
  - downstream export/API DTO regression tests pass

Given:
  - source row was deleted or corrected
  - a materialized view and BI CSV already exist
When:
  - lifecycle reconciliation runs
Then:
  - logical serving path reflects approved state
  - materialized/export copies are processed separately
  - overall VERIFIED only after per-target evidence
~~~

## 34. Common Mistakes

**Mistake 1 — "Creating a view blocks the table."** If readers still hold direct `SELECT` or inherited grants, views get bypassed.

**Mistake 2 — "A view is safer than a table even with `SELECT *`."** Projecting all fields achieves zero column minimization.

**Mistake 3 — "`WHERE tenant_ref` is enough."** Client-supplied tenants or mutable session variables provide no authoritative boundary.

**Mistake 4 — "RLS always evaluates as the API end user."** Shared DB service accounts or owner-evaluated views execute under different DB principals.

**Mistake 5 — "Turning on `security_invoker=true` automatically makes views secure."** It depends on underlying grants, RLS, and tests, and can break view-only isolation.

**Mistake 6 — "`security_barrier` stops all leakage."** It governs specific optimizer reorderings, not all controls or side channels.

**Mistake 7 — "Masking phones produces anonymous data."** IDs, timestamps, and zones still permit linkage.

**Mistake 8 — "Aggregates contain no personal data."** Small groups and differencing leak individual facts.

**Mistake 9 — "Materialized views hold no independent data."** They are physical copies with their own lifecycles.

**Mistake 10 — "ORMs using DTOs never read excess PII."** ORMs frequently load full entities prior to DTO mapping.

**Mistake 11 — "Restricting BI to a view prevents exports."** Readers can still download query outputs unless export governance exists.

**Mistake 12 — "DB audit logging the service account suffices."** Identifying web actors requires authoritative application auditing.

**Mistake 13 — "Deleting at the source clears dashboards automatically."** Caches, materialized views, CSVs, and backups persist independently.

**Mistake 14 — "Blindly running `DROP/REPLACE VIEW` fixes issues fast."** Breaks dependencies, grants, and live consumers.

**Mistake 15 — "Naming a schema `app_private` hides it."** Schema names enforce zero access control if grants stay wide.

**Mistake 16 — "Revoking the child role removes all access."** Inherited memberships, `PUBLIC`, owners, or definer functions remain.

**Mistake 17 — "Fixing permission errors by switching to an admin account."** Silently dismantles least privilege.

**Mistake 18 — "Classifying a view as safe based on its name is enough."** Evaluate actual columns, purpose, and joinability.

**Mistake 19 — "Share one view across all partners."** Different contracts demand separate fields, tenants, and actions.

**Mistake 20 — "One `SELECT` omitting phones proves every path is safe."** Run negative tests across base tables, UDFs, exports, replicas, and restores.

## 35. Pre-Production Deployment Checklist

- **Source inventory:** Base tables, columns, data categories, sensitivity, owners, lineage.
- **Purpose:** Every consumer defines clear tasks and field/row needs.
- **View contract:** Versioned name, approved fields, row/purpose scope, `recipientRef`.
- **No `SELECT *`:** Explicit projections paired with schema diff checks.
- **Tenant scope:** Trusted DB/app identity; never trust client-supplied tenants.
- **Database roles:** View-only readers separated from writers/admins/backups.
- **Effective grants:** Audited `SELECT`, `USAGE`, `CREATE`, `EXECUTE`, role memberships, and `PUBLIC`.
- **Owner:** Dedicated low-privilege view owner; avoid superuser ownership unless required.
- **Invoker/definer:** Explicit choice verified under target DBMS/version rules.
- **RLS:** Audited owner/bypass/`FORCE RLS` behavior and row predicates.
- **Functions:** Reviewed `SECURITY DEFINER`, `search_path`, dynamic SQL, errors, and privileges.
- **Security barrier:** Evaluated for optimizer/UDF/timing behavior, never sold as a silver bullet.
- **Field classification:** Raw phones/addresses/free text omitted per purpose.
- **Masking:** Transformations never equated automatically with anonymization.
- **Joins/inference:** Small groups, timestamps, cross-tenant keys, and aggregates reviewed.
- **View dependencies:** Audited nested views, stored procedures, roles, and schema grants.
- **Read/write split:** Runtime query connections never reuse migration/admin credentials.
- **Spring Boot:** Repositories query strictly views; DTOs omit raw unapproved fields.
- **Pooling:** Session/tenant context never bleeds across connection reuse.
- **SQL injection:** Parameter binding and static query templates enforced.
- **Auditing:** Actor/decision/`viewRef`/scope logged safely without raw binds.
- **Monitoring:** Tracks permission drift, DDL changes, slow queries, and export volume.
- **Performance:** P95/CPU/plans tested on synthetic load; optimizations preserve authz.
- **Materialized copies:** Separate refreshes, classifications, retention, and ACLs.
- **Exports:** BI CSVs/APIs/webhooks/CDC governed by recipient and field contracts.
- **Replicas:** Read replica/DR roles and inherited labels re-evaluated.
- **Retention:** Serving view filters separated from preservation holds.
- **Deletion:** Per-target status tracked across source, materialized views, indexes, exports, and backups.
- **Restores:** Reapply current grants, RLS, classifications, and deletion ledgers.
- **CI:** Migration linting, new-column reviews, and schema/version regression tests.
- **Negative tests:** Wrong tenant, base-table denials, and hidden field denials verified.
- **Revocation:** Legacy roles, tokens, and deprecated views revoked cleanly.
- **Evidence:** `TEST PASS` artifacts record version, identity, method, and timestamp.
- **Unknowns:** Unverified copies/paths stay `PARTIAL`/`UNKNOWN`.
- **Next review:** Triggered upon source schema, purpose, role, recipient, or classification changes.

## 36. Summary

**Views instead of tables** provide a vital mechanism to **restrict database read access by column, row, purpose, and recipient**, rather than granting `SELECT` across tables full of sensitive attributes. It aligns cleanly with the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module's classification and minimization principles: expose strictly necessary fields, govern SQL paths, and constrain downstream outputs.

A dependable rollout sequence follows: **inventory data and categories → confirm purpose/tenant/recipients → write versioned views with explicit fields/row scopes → select DBMS-appropriate owner/invoker/RLS semantics → grant `SELECT` solely on views while revoking base tables → integrate Spring Boot/BI under low-privilege identities → test positive/negative access and inference → monitor grant/schema drift → govern exports, materialized copies, retention, deletions, and restores → document per-path evidence**.

Protection is truly effective only when **recipients read strictly the view contract and cannot reach base tables or other tenants' records via any bypass path**, while off-DB copies remain independently governed. Successfully creating a view does not mean data is anonymized, all permissions are locked down, or every copy is erased; unverified areas must stay transparently marked **`PENDING`, `PARTIAL`, or `UNKNOWN`**.
