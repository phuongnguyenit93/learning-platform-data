# Query Minimization

## 1. What Is Query Minimization?

**Query minimization** is the principle of **retrieving only the rows, columns, time range, level of detail, and record count genuinely needed for an authorized task**, rather than fetching full datasets and filtering later in the application, cache, API, analytics, or AI model. It serves simultaneously as a **privacy-by-design safeguard** and a way to **reduce memory, network, I/O, cost, and blast radius** during failures or leaks.

For example, a customer support screen needs to display **delivery status and estimated arrival window** for one specific order. Running `SELECT *` against a customer-joined orders table may pull emails, phone numbers, addresses, identity documents, and internal hidden columns. Even if the final API returns only two fields, the excess data has already traveled through the **database driver, connection, ORM entity, process heap, profiler, exception/SQL logs, retries, or memory dumps**. Query minimization requires selecting the **exact projection** right inside the SQL query or trusted data-access layer, while enforcing **valid tenant, order, purpose, and current permissions**.

This **"Query Minimization"** lesson belongs to the **Database** chapter of the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module. The module guides designing data classification and minimization policies from inventory and sensitivity labeling to defining purpose of use and sharing scope; learners apply **masking, collection restrictions, retention, data deletion, and protection of logs, copies, and test data throughout the entire lifecycle**. Within this lesson, **query-layer minimization** comes **prior to any API responses, reports, logs, RAG, backups, or partner data exports**.

**Core principle:** **never query data simply because a database account has permission to read it**. A syntactically valid query that over-reads, crosses tenant boundaries, or exceeds its purpose remains an improper design. Minimization does not replace **authentication/authorization, SQL injection prevention, retention, encryption, or data deletion**; these controls must work together.

### Learning Outcomes

After this lesson, learners can:

1. Distinguish **query minimization, data classification, data masking, authorization, performance tuning, and retention**.
2. Build a **task–field–row–time–purpose matrix** to choose the minimal query scope.
3. Write SQL applying **explicit projection, scoped WHERE, ORDER BY, LIMIT/keyset pagination, and parameter binding** appropriately.
4. Enforce **tenant, owner, relationship, role, purpose, label/category, and lifecycle state** prior to querying.
5. Understand the limitations of **RLS, views, column privileges, stored procedures, and dynamic masking**.
6. Handle **joins, aggregates, window functions, history tables, soft-deleted rows, large objects, and JSON fields** without exposing excess data.
7. Avoid **`SELECT *`, unbounded exports, ORM entity overfetching, hidden eager loading, GraphQL N+1 over-reads, and raw-result caches**.
8. Design safe queries for **REST/GraphQL, background jobs, analytics, reporting, AI/RAG, and tools**.
9. Distinguish **returning few rows** from **reading, processing, staging, or transferring minimal data in the database**.
10. Manage **logs, query parameters, CDC, staging, backups, and copied query results**.
11. Write **SQL, Java/Spring projections, policy YAML, pseudocode, and test matrices**.
12. Evaluate **privacy exposure, correctness, latency, query plans, and business utility**.

## 2. Five Minimization Dimensions in Queries

Query minimization is not simply adding `LIMIT` to SQL. At least five independent dimensions must be governed.

| Dimension | Question | Minimization Example |
| --- | --- | --- |
| **Column/field** | Which attributes are returned? | Only status, ETA; omit email/identity document |
| **Row/record** | Whose records, which resource? | `WHERE tenant_id = :trustedTenant AND order_id = :allowedOrder` |
| **Time/version** | How much history and which state? | Only events within the active case window |
| **Volume/precision** | How many records, at what granularity? | Bounded page sizes; aggregates/coarse time buckets |
| **Purpose/recipient** | Who needs the data, for what, and where does it go? | Only assigned orders, approved export fields |

### 2.1. A Small Query Can Still Be Wrong

Returning **one row** containing an unnecessary `access_token` or `identity_document` is still oversharing. A function reading **5 rows from another tenant** is still wrong despite `LIMIT 5`. **Byte/token counts never substitute for classification and authorization**.

### 2.2. Minimal Data Is Relative to the Task

An analytics report may need millions of rows as input **inside the database**, while returning only **disclosure-checked aggregates** to the user. An approved reconciliation workflow may legitimately need more columns than a status screen. Evaluate against **purpose, actor, data category, utility, and where data is processed**; do not mechanically block every large query.

### 2.3. Three Boundaries to Distinguish

1. **Database scan footprint:** the engine may read thousands of rows/pages to compute the result.
2. **Result-set footprint:** the rows/columns actually leaving the database.
3. **Downstream exposure:** data ultimately landing in ORMs, APIs, caches, logs, BI, AI, or third parties.

A `SELECT` returning two columns shrinks the result set, yet the engine may still scan a massive table; properly designed indexes/partitions/filters reduce footprint and latency. Conversely, a fast indexed query returning sensitive data without authorization still fails data protection.

## 3. How Query Minimization Differs from Related Controls

| Control | What It Does | Why It Is Insufficient Alone |
| --- | --- | --- |
| **Authentication** | Verifies identity | Does not specify which records/fields an actor may read |
| **Authorization** | Grants action rights on resources | Having view access to an order does not justify reading the entire profile |
| **Classification** | Identifies labels/categories | Labels do not automatically trim queried columns/rows |
| **Masking** | Replaces/obfuscates values | Raw data may already have been queried into the app |
| **Encryption** | Protects bytes in certain states | Anyone holding decryption keys still reads all fields |
| **Query minimization** | Retrieves only needed subsets | Does not replace access rights and lifecycle rules |
| **Rate limiting** | Caps query frequency | One broad query can exfiltrate the whole dataset |
| **Pagination** | Splits results into pages | Sequential paging can harvest the entire dataset |
| **Retention/deletion** | Keeps/erases by expiry/purpose | Queries might still read out-of-scope rows |
| **RLS/column privileges** | Enforces row/column access in DB | Policies have bypass/operation caveats and do not pick task-specific fields |
| **Data Loss Prevention** | Detects/blocks improper flows | Raw data may already be queried before DLP inspects it |
| **Audit** | Tracks access/decisions | Does not prevent bad queries from executing |

### 3.1. Minimal Querying Is Defense in Depth

To honor data deletion requirements, systems need **lifecycle/status filters**, though query minimization does not hard-purge deleted records. To stop developers from accidentally reading sensitive columns, combine **column grants, projection DTOs, endpoint policies, code reviews, and runtime tests**—not just a single example SELECT.

### 3.2. Avoid "Fetch Everything Then Mask"

If a `SELECT` retrieves a full account number and a masked DTO keeps only the last four digits, the raw number still passes through **DB drivers, memory, object mappers, traces, and stack dumps**. When a task only needs `last4` and storing it is permitted, prefer a **dedicated safe derived column** or **trusted-domain projection/transformation** with proper privileges and linkability review of `last4`.

## 4. Start from Purpose and Data Contracts

Before writing repository methods, identify what data **genuinely helps the user complete the task**.

Example in an e-commerce platform:

| Use Case | Actor and Scope | Minimal Data | Not Needed |
| --- | --- | --- | --- |
| Customer viewing order progress | Customer owning the order | `order_ref`, `delivery_status`, ETA band | Identity docs, fraud notes, payment tokens |
| Support resolving a ticket | Assigned support agent | Ticket status, allowed case facts | All tickets and full customer history |
| Delivery courier | Authorized carrier | Recipient contact during approved delivery window | Payment history, identity scans |
| Finance reconciliation | Accounting unit for period | Invoice ID, amount/currency, settlement state | Customer passwords/auth tokens |
| Specialized fraud review | Reviewer with approval | Evidence fields per case policy | Bulk full customer base |
| SLA dashboard | Service operator | Counts/latency buckets | Raw customer identifiers |
| AI explaining status | Approved model route | `status`/`reason_code`/coarse ETA | Full `CustomerEntity` and old chat history |
| Data deletion | Authorized lifecycle service | Safe record refs, policy state, dependencies | Exporting raw PII to audit logs |

### 4.1. Data Contracts Belong Before the ORM

An API contract returning `orderStatus` does not mean the backend should query `orders.customer.*.documents` and let the serializer strip fields. The data-access layer should receive **approved fields, tenant/resource scope, and task** before touching the database.

### 4.2. Different Purposes Need Different Queries

Never reuse a single `findCustomerEverything()` method across shipping, billing, support, analytics, and AI. Build **task-specific read models/projections** with clear contracts and permissions; share scope-validation helpers rather than sharing an omnipotent raw entity.

### 4.3. Never Turn Infrastructure Privileges into Purpose

A service account granted `SELECT` on `customers` for backups or migrations must not reuse that access for model inference or marketing. **A DB grant is a technical capability**, whereas use-case authorization/purpose is a business decision requiring enforcement.

## 5. Classifying Columns, Tables, JSON, and Derived Data

One table can mix multiple sensitivity tiers. Example taxonomy: `PUBLIC`/`INTERNAL`/`CONFIDENTIAL`/`RESTRICTED`/`UNKNOWN`, paired with category tags such as `personal_contact`, `financial_record`, `identity_document`, `authentication_secret`, `derived_sensitive`.

| Field | Illustrative Label/Category | Read Design |
| --- | --- | --- |
| `order_status` | `INTERNAL`/operational | Task-approved projection |
| `delivery_eta_bucket` | `INTERNAL`/operational | Provided to customer for their order |
| `customer_email` | `CONFIDENTIAL`/personal_contact | Only when required by task/role |
| `shipping_address` | `CONFIDENTIAL`/personal_contact | Active shipping cases only |
| `payment_instrument_token` | `RESTRICTED`/payment_secret | Excluded from status UI |
| `identity_scan_blob` | `RESTRICTED`/identity_document | Separate store and authorized reviewers |
| `password_hash` | `RESTRICTED`/authentication_secret_derived | Never read in customer profile queries |
| `internal_investigation_notes` | `RESTRICTED`/derived_sensitive | Case-scoped, reviewer access |
| `extra_metadata` JSON | `UNKNOWN`/mixed | Allowlist keys; never return raw JSON |
| `audit_event_detail` | Potentially mixed | Event-specific schemas, safe refs |
| `deleted_at`/`retention_state` | Lifecycle metadata | Enforce policy; do not expose blindly to clients |
| Aggregate `order_count` | Potentially linkable | Review grouping/small counts |

### 5.1. JSONB Data Is Not Safe by Default

A `metadata` column may hide nested emails, tokens, phone numbers, or user notes. Selecting raw `metadata` just because its column name looks benign still overfetches. Projections should select **approved JSON keys** and validate schemas/versions; for unknown structures, **deny/review** rather than forwarding raw blobs.

### 5.2. Derived Data Still Needs Classification

Order summaries, normalized addresses, fingerprints, `SHA-256(email)`, HMAC identifiers, or embeddings can still link back to individuals. A `hashed_contact` column is not automatically anonymous; evaluate **low entropy, key access, joinability, retention, and purpose**.

### 5.3. Never Auto-Select `UNKNOWN` Columns

When a schema adds a new column, legacy APIs using `SELECT *` can start pulling sensitive fields immediately. Explicit projections do not automatically absorb schema changes, creating an opportunity for **review before opening access**. Enforce schema drift tests and owner reviews instead of labeling `UNKNOWN` as `INTERNAL` for convenience.

## 6. Query Projection: Never Use `SELECT *` for Narrow Screens

An anti-pattern:

~~~sql
-- Anti-pattern: query fetches all columns even though the API only needs status.
SELECT *
FROM customer_orders
WHERE order_id = :order_id;
~~~

Not only does it lack tenant/authorization checks, it also pulls out-of-purpose fields. Proper design combines **scoped authorization** and an **explicit field list**. The next example assumes parameters are verified rather than blindly taken from client input.

~~~sql
-- Illustrative PostgreSQL-like SQL; authorization must still be enforced.
SELECT
    o.order_ref,
    o.delivery_status,
    o.delivery_eta_window
FROM customer_orders AS o
WHERE o.tenant_id = :trusted_tenant_id
  AND o.order_ref = :authorized_order_ref
  AND o.deleted_at IS NULL;
~~~

### 6.1. Projections Reduce Raw Bytes Crossing the Driver

If a table has 80 fields and a view needs 3, an explicit `SELECT` limits **result-set fields** and reduces accidental logging/serialization risks. However, the DB may still inspect pages/index entries holding other fields; projection does not replace **storage encryption and DB administration controls**.

### 6.2. Parameter Binding Is Mandatory for Untrusted Input

Never concatenate SQL strings from user IDs or route parameters. Use **prepared/bound parameters** and **allowlists** for parts that cannot be bound directly, such as column names or `ORDER BY` directions. Parameter binding prevents SQL injection, yet **does not enforce authorization** if the query lacks a tenant predicate.

### 6.3. Deliberately Select Derived Fields at the DB Layer

When a bucketed `delivery_eta_window` is required, use **validated computed columns, views, API transformations, or SQL expressions**. Avoid carelessly logging raw timestamps or sending full shipping addresses to external DB functions. Precision must fit business utility without excess detail.

## 7. Row Minimization: Filtering by Trusted Tenant, Actor, and Resource

Row filtering must rely on **trusted actor identity, tenant scope, relationships, and resource state**, never trusting a client-supplied `tenant_id` as authority.

### 7.1. Query Example with Ownership/Access Relationship

~~~sql
-- Illustrative; tables/relationships vary by business domain.
SELECT
    o.order_ref,
    o.delivery_status,
    o.delivery_eta_window
FROM customer_orders AS o
JOIN customer_order_access AS a
  ON a.tenant_id = o.tenant_id
 AND a.order_ref = o.order_ref
WHERE o.tenant_id = :trusted_tenant_id
  AND a.actor_ref = :authenticated_actor_ref
  AND a.can_read_status = TRUE
  AND a.revoked_at IS NULL
  AND o.order_ref = :requested_order_ref
  AND o.deleted_at IS NULL;
~~~

Both `actor_ref` and `trusted_tenant_id` must originate from a trusted identity/auth service, not raw HTTP payloads. If policy requires purpose or case assignment checks, the query/authorization layer must evaluate them too; this access table illustrates only part of the check.

### 7.2. Relationships Exist Along Multiple Dimensions

In Support, an agent assigned to **ticket X** does not automatically gain rights over every order belonging to that customer; couriers only need records for active assigned deliveries; Finance reads invoices within organizational unit scope. Design **RBAC/ABAC/ReBAC or policy-based** controls per action, record, and time.

### 7.3. Fail Closed When Scope Is Missing

Never write repository methods that turn a missing tenant into a full-table query:

~~~sql
-- Anti-pattern: skips tenant filter when :tenant_id is NULL.
SELECT * FROM customer_orders
WHERE (:tenant_id IS NULL OR tenant_id = :tenant_id);
~~~

If the tenant is missing or unverified, return **DENY/REVIEW** rather than substituting a wildcard. Likewise, never use `LIMIT 1` to "patch" a cross-tenant query—it can still return an unauthorized record.

## 8. Soft Deletes, Retention, and Active Processing Conditions

A record may no longer be eligible for normal use even while its bytes remain in the database or backups. Query minimization must consider **status, `deleted_at`, retention expiry, legal holds, and purpose restrictions**.

### 8.1. Do Not Conflate Lifecycle States

| State | Bytes Still Present? | Normal Query Behavior |
| --- | --- | --- |
| `ACTIVE` | Yes | Return when actor/task is authorized |
| `RESTRICTED_PROCESSING` | Yes | Approved specialized workflows only |
| `SOFT_DELETED` | Yes | Excluded from normal access |
| `PURGE_PENDING` | Yes | Excluded from normal tasks |
| `HELD_FOR_PRESERVATION` | Yes | Hold does not grant reuse permission |
| `HARD_PURGED` | May persist in copies/backups | Absent from current source DB |
| `ARCHIVED` | Yes | Strictly per purpose/retention and authorization |
| `UNKNOWN_LIFECYCLE` | Uncertain | Fail-safe/review; do not auto-include |

### 8.2. `WHERE deleted_at IS NULL` Is One Condition, Not a Complete Policy

Systems often involve **legal holds, suspensions, closed cases, restricted purposes, and retention rules** that cannot be summarized in one boolean column. Data-access layers should consume **current policy decisions/DB views**; SQL `WHERE` predicates only enforce states genuinely modeled in schema.

### 8.3. Prevent History Table Bypasses

Temporal tables, audit histories, change logs, CDC streams, and previous versions may retain records deleted from current tables. A `SELECT * FROM order_history WHERE actor=...` query needs **separate permissions, purpose, retention, and scope**—never treat historical reads like normal current reads.

### 8.4. Legal Holds Do Not Make Records Active

If a record was soft-deleted prior to a hold, the hold only **prevents disposition within its valid scope**. A status UI query must not resurface held records; preservation and normal operational processing are separate.

## 9. Pagination: Purposeful `LIMIT`, `OFFSET`, and Keyset Controls

Pagination shrinks **data per response**, yet still requires **authorization, deterministic sorting, page-size caps, cumulative budgets, and stop conditions**.

### 9.1. `LIMIT` Does Not Protect Alone

~~~sql
-- A small LIMIT still leaks cross-tenant data when filters are missing.
SELECT order_ref, customer_email
FROM customer_orders
LIMIT 20;
~~~

Without tenant/action/purpose predicates, `LIMIT` merely shrinks per-call exposure; an attacker can loop requests to harvest the dataset.

### 9.2. `OFFSET` Pagination

~~~sql
SELECT o.order_ref, o.delivery_status, o.created_at
FROM customer_orders AS o
WHERE o.tenant_id = :trusted_tenant_id
  AND o.deleted_at IS NULL
ORDER BY o.created_at DESC, o.order_ref DESC
LIMIT :bounded_page_size OFFSET :bounded_offset;
~~~

`OFFSET` becomes expensive at large offsets and shifts pages when rows change between calls. Enforce **max page/offset bounds, rate limits, authorized filters, and deterministic `ORDER BY`**; never allow clients to sort arbitrarily by sensitive columns.

### 9.3. Keyset Pagination

~~~sql
-- Server-issued and signed/scope-verified cursor holding created_at and order_ref.
SELECT o.order_ref, o.delivery_status, o.created_at
FROM customer_orders AS o
WHERE o.tenant_id = :trusted_tenant_id
  AND o.deleted_at IS NULL
  AND (
      :cursor_created_at IS NULL
      OR (o.created_at, o.order_ref)
           < (:cursor_created_at, :cursor_order_ref)
  )
ORDER BY o.created_at DESC, o.order_ref DESC
LIMIT :bounded_page_size;
~~~

Keyset pagination improves deep-paging efficiency given **proper indexes and stable ordering**. However, cursors must be **bound to actor/tenant/filter/expiry**, rejecting cursors copied across tenants or reused after permission revocation. Nullable sort keys, mixed types, and mixed sort directions require careful comparison logic.

### 9.4. Never Embed Raw PII in Cursors

A Base64-encoded cursor containing raw emails or account IDs is trivial to decode; Base64 is not encryption. Use **opaque signed/encrypted cursors tailored to the threat model**, omit unnecessary raw fields, and enforce expiry/replay controls.

## 10. Deterministic `ORDER BY` and Mutable Data

**`LIMIT` without `ORDER BY`** does not guarantee returning "the newest 20 records" or any stable sequence. Results shift whenever query plans or underlying data change.

### 10.1. Ordering Must Be Consistent

If sorting `ORDER BY created_at DESC` where rows share timestamps, append a **unique tie-breaker** such as a safe `order_ref`. For long pagination sessions, **snapshot/transaction consistency** may be required to avoid skips/duplicates during concurrent writes.

### 10.2. User-Controlled Sort Columns

An API accepting `sort_by=customer_email` and concatenating it into SQL invites **SQL injection or side channels**; allowlist **approved UI sort keys** instead. A user unauthorized to view income can still infer it if allowed to sort/filter by income; **filter and sort dimensions belong inside access control**, not just output columns.

### 10.3. Avoid Forcing Full Scans Unnecessarily

When a UI needs 20 open orders, indexes aligned with **tenant/status/created_at** prevent wide scans/sorts. Yet never index raw secrets unless serving an authorized query; indexes also carry **storage copies and backup lifecycles**.

## 11. Scoped JOINs: Preventing Fan-Out and Cross-Table Leaks

JOINs can unintentionally multiply result rows hundreds of times, pull PII from related tables, or cause **cross-tenant leakage** when join keys lack full constraints.

### 11.1. Cross-Tenant Join Anti-Pattern

~~~sql
-- Wrong: order_ref/customer_ref may not be globally unique across tenants.
SELECT o.order_ref, c.email
FROM customer_orders AS o
JOIN customers AS c
  ON c.customer_ref = o.customer_ref
WHERE o.tenant_id = :trusted_tenant_id;
~~~

If `customer_ref` collides across tenants and the JOIN omits `c.tenant_id = o.tenant_id`, the query leaks **another tenant's email**. Safe design enforces **trusted tenant scope on both sides**, field projection, and authorization.

~~~sql
-- Illustrative: JOIN using composite tenant scope.
SELECT o.order_ref, o.delivery_status
FROM customer_orders AS o
JOIN customers AS c
  ON c.tenant_id = o.tenant_id
 AND c.customer_ref = o.customer_ref
WHERE o.tenant_id = :trusted_tenant_id
  AND o.deleted_at IS NULL
  AND c.deleted_at IS NULL
  AND o.order_ref = :authorized_order_ref;
~~~

Notice `c.email` is omitted since the use case only needs status. If joining `customers` is not even required for filtering, **removing the JOIN altogether** is the cleanest minimization.

### 11.2. Use `EXISTS` Instead of `JOIN` When Only Checking Existence

~~~sql
-- Avoids pulling access-table columns into the result set.
SELECT o.order_ref, o.delivery_status
FROM customer_orders AS o
WHERE o.tenant_id = :trusted_tenant_id
  AND o.deleted_at IS NULL
  AND EXISTS (
      SELECT 1
      FROM customer_order_access AS a
      WHERE a.tenant_id = o.tenant_id
        AND a.order_ref = o.order_ref
        AND a.actor_ref = :authenticated_actor_ref
        AND a.can_read_status = TRUE
        AND a.revoked_at IS NULL
  )
ORDER BY o.order_ref DESC
LIMIT :bounded_page_size;
~~~

`EXISTS` works well when solely verifying **relationship existence** and avoiding fan-out from multiple access rows. Not every JOIN is bad; choose based on **query semantics, indexes, and correctness**.

### 11.3. Verify Aggregates After JOINs

A 1:N JOIN duplicating order rows corrupts `SUM(amount)` or `COUNT(*)`. Accurate access control paired with wrong math still produces wrong business actions such as over-billing or wrongful holds. Use **pre-aggregation, justified distinct semantics, or `EXISTS`** where appropriate.

## 12. Aggregation: Returning `COUNT` Is Not Automatically Harmless

Analytics legitimately reads many rows to compute aggregates. Query minimization for analytics focuses on **result granularity, permitted dimensions, small-group handling, authorized source scope, and retention**.

| Query/Output | Risk | Approach |
| --- | --- | --- |
| Monthly total order `COUNT` | Typically relatively low sensitivity | Authorized aggregate + approved dimensions |
| `COUNT` filtered by specific email | Confirms whether the person placed orders | Disallow unapproved identifier filters |
| `SUM` of revenue for tiny group | Infers one customer's spend | Small-group suppression/thresholds |
| `GROUP BY user_id` | Produces per-individual data | Restricted purpose only if legitimate |
| `AVG` income with `n=1` | Discloses personal value | Group sizing and query controls |
| Top-1 highest spender | Identifies sensitive individual | Category/access restrictions |
| Correlated repeated aggregates | Differencing/inference attacks | Query auditing, budgets, or privacy-preserving methods |
| `COUNT` over deleted records | Leaks existence of excluded records | Current lifecycle/purpose filters |

### 12.1. Minimal Aggregate Example

~~~sql
-- Illustrative operational metrics for an authorized tenant.
SELECT
    date_trunc('day', o.created_at) AS order_day,
    o.delivery_status,
    COUNT(*) AS order_count
FROM customer_orders AS o
WHERE o.tenant_id = :trusted_tenant_id
  AND o.deleted_at IS NULL
  AND o.created_at >= :approved_from
  AND o.created_at < :approved_to
GROUP BY date_trunc('day', o.created_at), o.delivery_status
ORDER BY order_day DESC, o.delivery_status
LIMIT :approved_bucket_limit;
~~~

This aggregate query is illustrative and does not automatically satisfy **small-group inference** protections; application/reporting policies must assess **tiny buckets, recipients, and multi-query correlation**.

### 12.2. Group Suppression Does Not Guarantee Privacy Alone

Threshold rules like "only show groups with >= k records" reduce exposure in some cases, yet **do not guarantee anonymity** under repeated queries, overlapping filters, or known group membership. Sensitive analytics may require **differential privacy/query budgets, restricted output reviews, or purpose-scoped access** tailored to goals and domain expertise.

### 12.3. Never Fetch Raw Records to Count in the App

When only order totals are needed, prefer **in-DB aggregation** instead of SELECTing millions of rows into the app to count them. This reduces driver/heap/network exposure, though the DB still processes source rows and requires authorization and query/resource controls.

## 13. Time Windows and Precision: Query Only the Needed Horizon

A report on "late deliveries this week" does not need 10 years of history unless justified. Time range is a **minimization dimension** governed by task policy rather than client whim.

### 13.1. Bounded Timeframe Query

~~~sql
SELECT
    o.order_ref,
    o.delivery_status,
    o.created_at
FROM customer_orders AS o
WHERE o.tenant_id = :trusted_tenant_id
  AND o.deleted_at IS NULL
  AND o.created_at >= :authorized_window_start
  AND o.created_at < :authorized_window_end
ORDER BY o.created_at DESC, o.order_ref DESC
LIMIT :bounded_page_size;
~~~

Half-open intervals avoid precision/boundary bugs, while requiring business-accurate **time zone normalization and DST** handling. Time windows must be **validated and capped by purpose**, preventing unauthorized actors from querying back to system inception.

### 13.2. Coarsen Precision Where Appropriate

If the purpose is daily performance tracking, avoid returning millisecond timestamps per customer; use **day buckets** and valid aggregates. Even coarse timestamps in tiny groups can enable inference; evaluate **output context**.

### 13.3. History Retention Differs from Query Visibility

Records may be kept for recordkeeping obligations without granting routine Support visibility into old versions. **Retained != authorized for current task**. Queries into archives/temporal tables require **specialized access paths**.

## 14. Row Level Security (RLS): A Supporting Layer, Not a Projection Substitute

Some DBMSs offer **Row Level Security (RLS)** to enforce row conditions at the DB engine. It provides valuable **defense in depth** against accidental tenant-filter omissions, yet carries **role/bypass/connection-context/operation semantics** requiring clear understanding.

### 14.1. PostgreSQL-Like Illustrative Example

~~~sql
-- PostgreSQL illustration; real roles/tables/connections require careful review.
ALTER TABLE customer_orders ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_visible_orders
ON customer_orders
FOR SELECT
TO app_reader
USING (
    tenant_id = current_setting('app.current_tenant', true)::uuid
    AND deleted_at IS NULL
);

-- Some deployments consider FORCE ROW LEVEL SECURITY to govern table owners;
-- does not replace reviewing superuser/BYPASSRLS roles and actual connection grants.
-- ALTER TABLE customer_orders FORCE ROW LEVEL SECURITY;
~~~

This assumes the application connects as `app_reader` and establishes a **trusted tenant context** properly per transaction. Missing context yields NULL comparison and matches zero rows; however, **casting behavior, invalid-context errors, and setting permissions** must be tested. Never treat a client-modifiable custom GUC as a security boundary without trusted isolation.

### 14.2. RLS Caveats to Know

- **Superuser/`BYPASSRLS`** and some **table owners** bypass standard RLS unless carefully constrained.
- **Connection pooling/session reuse** can leak tenant context across requests; configure/reset **transaction-scoped** context explicitly and test concurrency.
- **`SECURITY DEFINER` functions, views, role switches, maintenance jobs, and backups** have differing bypass semantics.
- RLS governs **rows**, neither picking task-specific **columns** nor preventing post-query raw result logging.
- **`UPDATE`/`INSERT`/`DELETE`** require examining `USING`, `WITH CHECK`, and action-specific policies; never assume `SELECT` policies cover writes.
- RLS cannot enforce **business purpose** if context lacks task/relationship and authoritative policy inputs.
- Query planners, error messages, aggregates, and side channels still belong in the threat model.
- Migration/replica/BI accounts often hold broader roles than the production app.

### 14.3. Coordinate RLS with Application Queries

Even with RLS active, applications must still query with **explicit projections, bounded windows, `LIMIT`, and actor/task restrictions**. An app role under tenant-wide RLS serving a single-order endpoint must not `SELECT` every order in the tenant and filter JSON in memory.

### 14.4. Verify RLS via Negative Tests

Test using **two synthetic tenants, two roles, connection pool reuse, missing tenant context, concurrent transactions, `SECURITY DEFINER`, and maintenance roles**, verifying outcomes and denials. Never conclude coverage from a single happy-path tenant query.

## 15. Column Privileges, Security Views, and Stored Procedures

Strengthening query minimization at the database layer limits **column read privileges** directly instead of relying solely on developers avoiding `SELECT *`.

### 15.1. Column-Level Grants

PostgreSQL-like illustration:

~~~sql
-- Hypothetical example limiting role strictly to status-read columns.
REVOKE ALL ON TABLE customer_orders FROM app_status_reader;

GRANT SELECT (tenant_id, order_ref, delivery_status, delivery_eta_window, deleted_at)
ON TABLE customer_orders
TO app_status_reader;
~~~

Granting `tenant_id`/`deleted_at` may be required to evaluate predicates, yet the role can still SELECT them within its privileges; **column grants do not guarantee endpoints hide those columns from clients**. RLS and application projections remain essential. Effective privileges can flow from **role inheritance, schema/table grants, views, or `SECURITY DEFINER` paths**, so audit effective privileges—including migration roles—rather than one `GRANT`/`REVOKE`.

### 15.2. Views as Read Models

~~~sql
-- Read model restricted to task-approved fields.
CREATE VIEW shipment_status_projection AS
SELECT tenant_id, order_ref, delivery_status, delivery_eta_window
FROM customer_orders
WHERE deleted_at IS NULL;
~~~

Views establish a **stable output schema**, yet do not inherently enforce **actor/task-specific authorization**. Depending on DBMS/version and **definer/invoker** modes, view read rights and RLS behavior vary; never assume views always evaluate under current-user permissions. Verify **effective privileges, `security_barrier` where needed, ownership, underlying policies, and SQL function behavior**.

### 15.3. Stored Procedures and Database Functions

Procedures returning strictly approved task projections can **shrink the query surface**; however, elevated execution privileges (security definer/owner), dynamic SQL, exception logging, or arbitrary JSON outputs can open new holes. Separate **resource authorization, caller identity, requested fields, safe error codes, and function grants**.

### 15.4. Dynamic Masking Is a Supplemental Layer

Even if a DB returns `masked_email`, if the application does not need email to display status, **omit email from the SELECT completely**. Dynamic masking protects certain viewers, yet cannot replace **purpose, row authorization, encryption, or output minimization**, and may have bypasses for privileged roles, query predicates, or aggregates depending on the engine.

## 16. Query Plans, Indexes, and Physical Read Footprint

Query minimization spans **two dimensions**: bytes leaving the database and physical work performed inside the engine. There is no 1:1 ratio between them.

### 16.1. `EXPLAIN` and Actual Rows Read

A `SELECT` returning 10 rows can **scan 10 million rows** before filtering/sorting; an aggregate returning 1 row can read an entire table. Proper indexes, partition pruning, predicate pushdown, and bounded time windows reduce **I/O, CPU, disk spills, and network traffic**, though they never substitute for business authorization.

### 16.2. Signals to Observe

| Signal | Indication |
| --- | --- |
| Rows returned | Result-set boundary |
| Rows scanned/filtered | Engine processing footprint |
| Page reads/cache hits | I/O and cache pressure |
| Sort/hash spill bytes | Temporary data written to disk |
| Execution time/p95 | Latency and contention |
| Network bytes to app | Driver/transit exposure |
| Temp files used | Temporary copies requiring control/cleanup |
| Index usage | Confirms intended access path |
| Query fingerprint | Issue grouping without storing raw parameters |
| Query cancellation/limits | Enforced query resource budgets |

### 16.3. `EXPLAIN ANALYZE` Actually Executes the Query

In many DBMSs, `EXPLAIN` estimates a plan whereas `EXPLAIN ANALYZE` runs the statement (potentially mutating data on DML or firing functions with side effects). Never run it casually against raw/production PII queries; restrict permissions and use approved scopes/environments. Plan text/statistics may expose **literals, identifiers, or internal structures**, so protect them when sharing.

### 16.4. Design Predicates and Indexes Together

Example index supporting tenant/time-scoped status queries:

~~~sql
-- Illustrative; evaluate against actual workload and schema before creating.
CREATE INDEX idx_orders_active_tenant_time_ref
ON customer_orders (tenant_id, created_at DESC, order_ref DESC)
WHERE deleted_at IS NULL;
~~~

This index helps fetch active order pages per tenant efficiently, yet **grants no permissions** and adds **storage/backup/change maintenance cost**. An indexed query can still leak data if actor relationships or purpose checks are missing.

### 16.5. Never Sacrifice Security for Index-Only Optimization

Adding sensitive columns to covering indexes reduces heap lookups, yet introduces **duplicate copies across storage, replication, and backups** without altering access policy. Balance **performance against classification** rather than blindly `INCLUDE`-ing all columns.

## 17. Query Resource Guards: Timeouts, Caps, and Budgets

Database accounts with broad read access can inadvertently run unbounded queries. **Resource guards** constrain blast radius and protect availability.

### 17.1. Guardrails

- **Max rows/page size** enforced at API/repository; never trust client-supplied `LIMIT`.
- **Time windows** require upper bounds and purpose-specific defaults.
- **Statement timeouts/deadlines** on read-only APIs where appropriate.
- **Workload groups, concurrency/CPU/memory/temp budgets** per DBMS capabilities.
- **Pagination/cursor expirations and cumulative export limits**.
- **Read-only transactions/roles** for UI/analytics workloads needing no writes.
- **Cost-aware query review** before running ad-hoc exports.
- **Query cancellation** when an actor loses permissions or a workflow closes, accounting for async job caveats.
- **Retry policies** must not endlessly re-run massive raw queries.
- **Safe query fingerprint telemetry**, never logging PII bind values.

### 17.2. Per-Page Caps Do Not Stop Bulk Harvesting

If `page_size=100` but a service calls 10,000 pages, total export volume remains huge. Add **per-task record budgets, recipient limits, workflow approvals, rate controls, and anomaly monitoring**, especially for broadly scoped service principals.

### 17.3. Timeouts Are Not Authorization Controls

Statement timeouts prevent runaway execution; they never confirm a user was entitled to rows/fields returned prior to timeout. Enforce **authorization before querying and result projection**—never trade security for speed.

## 18. Query Minimization in ORMs and Java/Spring

ORMs boost productivity yet readily **load full entities**, trigger eager relationships, fire unexpected lazy loads, or serialize nested graphs. Query minimization requires inspecting **the actual SQL generated**, not just the final API object.

### 18.1. Anti-Pattern: Fetching Full Entity Then Mapping DTO

~~~java
// Anti-pattern: repository loads entire entity with many fields.
CustomerOrder order = orderRepository.findById(orderId)
    .orElseThrow();

// Final API needs only 2 fields, yet the ORM SELECTed the full entity.
return new DeliveryStatusView(
    order.getDeliveryStatus(),
    order.getDeliveryEtaWindow()
);
~~~

When entities map numerous columns, drivers/memory already absorb **out-of-purpose PII/secrets**. `EAGER` associations, serializers, interceptors, and audit listeners can silently trigger additional reads.

### 18.2. Task-Specific Projection Interface

Spring Data-style projection illustration (conceptual syntax for learning; verify against actual framework versions and entity mappings):

~~~java
public interface DeliveryStatusProjection {
    String getOrderRef();
    String getDeliveryStatus();
    String getDeliveryEtaWindow();
}

public interface OrderReadRepository
        extends org.springframework.data.repository.Repository<CustomerOrder, Long> {

    @org.springframework.data.jpa.repository.Query("""
        select o.orderRef as orderRef,
               o.deliveryStatus as deliveryStatus,
               o.deliveryEtaWindow as deliveryEtaWindow
          from CustomerOrder o
         where o.tenantId = :tenantId
           and o.orderRef = :orderRef
           and o.deletedAt is null
        """)
    java.util.Optional<DeliveryStatusProjection> findStatus(
        @org.springframework.data.repository.query.Param("tenantId") String tenantId,
        @org.springframework.data.repository.query.Param("orderRef") String orderRef
    );
}
~~~

**Warning:** this illustrates column selection, yet omits **actor relationship/case-specific authorization** and assumes `tenantId` is trusted. Production code requires service-layer policies or DB-enforced scope, SQL capture verification, and proper DB roles. Never treat interface projections as cross-tenant access barriers.

### 18.3. JDBC Projection with Verified Scope Query

~~~java
import java.util.Map;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;

record OrderStatus(String orderRef, String status, String etaWindow) {}

final class OrderStatusReader {
    private final NamedParameterJdbcTemplate jdbc;

    OrderStatusReader(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    java.util.Optional<OrderStatus> findAuthorizedStatus(
            String trustedTenantRef,
            String authenticatedActorRef,
            String authorizedOrderRef) {

        String sql = """
            SELECT o.order_ref, o.delivery_status, o.delivery_eta_window
              FROM customer_orders o
             WHERE o.tenant_id = :tenant
               AND o.order_ref = :order
               AND o.deleted_at IS NULL
               AND EXISTS (
                    SELECT 1
                      FROM customer_order_access a
                     WHERE a.tenant_id = o.tenant_id
                       AND a.order_ref = o.order_ref
                       AND a.actor_ref = :actor
                       AND a.can_read_status = TRUE
                       AND a.revoked_at IS NULL
               )
             LIMIT 1
            """;

        var params = new MapSqlParameterSource()
            .addValue("tenant", trustedTenantRef)
            .addValue("order", authorizedOrderRef)
            .addValue("actor", authenticatedActorRef);

        return jdbc.query(sql, params, rs -> rs.next()
            ? java.util.Optional.of(new OrderStatus(
                rs.getString("order_ref"),
                rs.getString("delivery_status"),
                rs.getString("delivery_eta_window")))
            : java.util.Optional.empty());
    }
}
~~~

`trustedTenantRef` and `authenticatedActorRef` must come from a trusted identity service; `authorizedOrderRef` must be validated against the task/request. This shows projection with `EXISTS`, though production authorization may also check **purpose, time windows, actor roles, and source classification**.

### 18.4. Lazy Loading and Serialization

An entity with `LAZY` collections can still trigger extra queries when **serializers invoke getters**, GraphQL resolvers run, `toString()` logs fire, or mappers traverse relationships. Unit tests inspecting only final JSON miss this: capture **actual SQL statements using synthetic fixtures** to verify zero out-of-scope table/column reads.

### 18.5. `Pageable` and Count Queries

An ORM `Page` typically fires an extra `COUNT(*)` query for total pages, which may be expensive or leak total record counts. When UIs only need "has next page," prefer **`Slice`/keyset + `pageSize + 1`** where suitable. Still, count queries carry distinct permission and business utility semantics—do not strip counts blindly if legitimately required.

## 19. N+1 vs. Overfetching: Balancing Both Extremes

In ORMs/GraphQL, **N+1 queries** occur when fetching a list and querying each item individually, hurting latency and load. A rushed fix is `JOIN FETCH`-ing the entire graph or `SELECT *` across all relations, which **overfetches sensitive data**.

### 19.1. Purposeful Batching Design

- Identify the exact **fields and related objects** the UI genuinely requires.
- Run **batch SELECTs for authorized record refs** with strict field projections.
- Cap **tenant scope, list lengths, and max batch sizes**.
- In GraphQL DataLoaders, include **tenant/authz context** in cache keys to block cross-user/tenant leaks.
- Pick `JOIN`/`EXISTS`/pre-aggregation intentionally to prevent **row multiplication**.
- Never fix N+1 by loading **full customer histories** when 3 status fields suffice.
- Monitor **query counts + rows/bytes returned + sensitive columns touched**, not just latency.

### 19.2. DTO Projections Are Security Contracts

DTOs should not populate from full entities and "trim extras" if the query still overfetches. Populate DTOs directly from **tested repository projections**. Whenever adding fields, **review data classification and purpose** before updating projections.

### 19.3. Scoped DataLoader Caches

Per-request caches reduce N+1 loads, yet keying only by `order_ref` in multi-tenant stores risks returning another tenant's data. Keys require **trusted tenant, actor/task scope, and source/version** per policy; never put raw secrets in cache keys or logs.

## 20. REST, GraphQL, and Client-Driven Field Selection

Frontends frequently need subsets of fields; APIs may offer **field selection**, yet must never let users pull arbitrary database columns.

### 20.1. Specific REST Endpoints

Instead of a catch-all `GET /customers/{id}?include=all`, expose `GET /orders/{safe_ref}/status` returning solely the status view. Backends verify ownership/tenant and run the tight projection. Finance/billing endpoints follow separate workflows rather than sharing a full-profile response.

### 20.2. GraphQL Selection Sets Do Not Enforce Security

GraphQL lets clients pick fields, yet server resolvers often run **`SELECT *` or load full ORM entities** before masking JSON. Furthermore, **nested selections, fragments, aliases, and introspection** can probe extra paths. Servers must **authorize fields/objects, build queries from valid selections, cap depth/complexity, filter tenants, and batch safely**.

### 20.3. Never Map Client Field Names Directly into SQL

~~~text
Anti-pattern:
SQL = "SELECT " + client_fields + " FROM customers WHERE ..."

Safer approach:
requested_fields -> server allowlisted API field codes
                -> approved DB columns/projection for actor and task
                -> bound parameters for values
                -> SQL builder that never accepts raw identifiers
~~~

Parameter binding does not bind SQL identifier names the way it binds values; enforce **hard-coded allowlists** and trusted SQL builders. Column aliases alone do not sanitize unsafe identifiers.

### 20.4. API Response Filtering Does Not Replace Source Filtering

Middleware stripping response fields provides defense in depth, yet if the repository already pulled raw secrets into the JVM heap, source minimization failed. Combine **query-level projection**, access controls, and response validation.

## 21. Dynamic Filters and Search Queries

Search endpoints often accept `q`, `filters`, `sort`, `date_range`, and `facets`. Overly flexible endpoints let users probe fields they are unauthorized to view directly.

### 21.1. Filters and Sorting Are Permissions Too

Users blocked from viewing `internal_fraud_flag` must not be allowed to filter by `internal_fraud_flag=true` to infer flagged customers. Fields omitted from `SELECT` can still **leak via `WHERE`, `ORDER BY`, `COUNT`, errors, or timing**. Policies must define **allowed searchable/filterable/sortable dimensions per task**.

### 21.2. Search Result Minimization

Return **titles/short safe snippets/statuses and approved safe refs**; omit full documents, raw OCR text, hidden metadata, and full facet tables just for autocomplete. Highlighted snippets can still carry PII; apply **content-aware redaction/field projection**.

### 21.3. Pagination Does Not Authorize Crawling

`limit=20` without request/filter bounds still permits scraping the full dataset. For `CONFIDENTIAL` lists, enforce **purpose scopes, rate/cumulative budgets, export approvals, and recipients** instead of delegating everything to API gateway rate limits.

### 21.4. Full-Text Indexes and Materialized Search Results

Search indexes containing normalized, tokenized, or embedded text **mirror source data** and can linger after source soft deletes. Queries must reach only **authorized chunks/current document states**, and indexes/caches/backups require full data lifecycles.

## 22. Query Minimization for Background Jobs, ETL, and Bulk Exports

Batch/ETL jobs legitimately read larger sets, yet still require **business purpose, bounded scope, field allowlists, checkpoints, recipients, and retention**—never blanket "internal service" privileges.

### 22.1. Design Steps

1. Define **task, owner, expiry, and approved record classes**.
2. Apply **trusted tenant/partition/time windows** and lifecycle predicates.
3. Use **cursors/keysets or streaming** matching transaction/consistency needs.
4. `SELECT` only **required columns**, never full ORM entities.
5. Enforce **row/field counts and output byte budgets**.
6. For external recipients, enforce **separate export projections** and processor/region reviews.
7. Constrain **staging files, temp tables, object storage, queues, DLQs, and retries**.
8. Register **export artifacts/recipients/copy lineage**.
9. Track **actual rows/bytes transferred**, not solely job completion status.
10. Expire/dispose exports per approved retention/holds; handle errors/partial exports cleanly.
11. Support **cancellation/revalidation/reconciliation** if sources are deleted or permissions revoked mid-job.
12. Verify restores/replays do not re-emit deleted records.

### 22.2. Streaming Reduces Memory, Not Total Exposure

Streaming prevents holding 1 million rows in RAM simultaneously; writing all 1 million to CSV leaves **total recipient exposure unchanged**. Purpose, recipients, cumulative budgets, and field projections are still required. Streaming is solely a resource-management technique.

### 22.3. Exports Are Always Distinct Actions

Permission to read individual orders does not authorize **tenant-wide bulk exports**. Implement **EXPORT authorization** independently from READ, requiring approvals, max counts, destinations, and evidence where needed. Stop clients from abusing thousands of GET pagination calls to bypass export controls.

## 23. Analytics Queries, Small Groups, and Privacy-Preserving Results

Analytics is commonly valid when aggregating; however, combining queries or displaying tiny groups can **infer individual records**.

### 23.1. Pre-Analytics Data Minimization

- Strip **direct identifiers** before data leaves trusted processing domains unless required.
- Select only **allowed measures and dimensions**, filtered by time/purpose.
- Avoid **`GROUP BY` individual ID/email** in general dashboards.
- Restrict **drill-down** to raw records under separate permissions.
- For small groups, consider **suppression, noise/query privacy budgets, or restricted analyst review** per threat model.
- Guard against **multi-query differencing**, not just isolated SELECTs.
- Assign distinct **classification, owners, lineage, and retention** to materialized views/data marts.
- Subject results exported to BI/SaaS to **recipient and approved field policies**.

### 23.2. Never Assume Aggregates Are Always `PUBLIC`

A dashboard bucket with `n=1` practically exposes that person's attribute. Aggregated outputs still need **small-cell, joinability, and background-knowledge evaluation** rather than automatic downgrades simply for lacking raw emails.

### 23.3. Time-Filtered Count Example

~~~sql
SELECT
    o.delivery_status,
    COUNT(*) AS total_orders
FROM customer_orders AS o
WHERE o.tenant_id = :trusted_tenant_id
  AND o.deleted_at IS NULL
  AND o.created_at >= :approved_start
  AND o.created_at < :approved_end
GROUP BY o.delivery_status;
~~~

Outputs must still comply with **recipient/small-group policies**. Even without direct PII in the output columns, underlying rows remain sensitive and predicates must stay within approved rights.

## 24. AI, RAG, Model Tools, and Query Minimization

An AI assistant granted database or search access might attempt `SELECT * FROM customers` when a user simply asks for order status. A system prompt saying "do not reveal PII" cannot replace **field/row query controls**.

### 24.1. Tool Minimization Matrix

| Tool/Query | Risk | Design |
| --- | --- | --- |
| `get_customer_full_profile` | Full entity enters model context | `get_shipment_status_projection` |
| `search_all_tickets` | Cross-tenant, unrelated notes | `search_authorized_case_summaries` |
| `run_arbitrary_sql` | Model queries sensitive columns/conditions | Approved query templates/tool APIs |
| `get_document_raw` | Full PDF and OCR text | `approved_excerpt_by_scope` |
| `list_all_orders` | Bulk harvesting via tool | Bounded authorized list with explicit fields |
| `get_payment_details` | Secrets/financial PII | `get_payment_status_code` |
| `run_analytics` | Small-group inference | Approved aggregate/report policies |
| `fetch_rag_chunks` | Deleted/unlicensed/unauthorized docs | Enforce ACL/status filters before model input |

### 24.2. Never Trust Query Requests Solely Because the Model Issued Them

Backends must verify **actor, task, resource, tenant, current status, allowed fields/rows, and recipient/provider** before execution. Models are vulnerable to prompt injection and malformed SQL generation. Model-generated SQL should not run directly against broad-privilege production stores; any approved text-to-SQL flow needs **schema allowlists, query parsers/validators, read-only constrained roles, row/column policies, limits, approvals, and result minimization**.

### 24.3. RAG Retrieval Is Also a Query

Vector searches must apply **tenant/record ACLs, label/category filters, source states, and purpose** before/after retrieval. A small top-k does not guarantee authorization; even one `RESTRICTED` chunk is too much if unauthorized. Chunk metadata and embeddings remain linkable; manage **index backups and deletion propagation**.

### 24.4. Models Do Not Need Raw Query Logs

When model calls fail, never dump **SQL params, full result rows, or prompts/tool outputs** into APM. Log safe query fingerprints, counts, allowed column codes, latency, and policy decisions; route raw evidence solely through restricted incident workflows when strictly required.

## 25. Caches, Replicas, Materialized Views, and Stored Query Results

Even minimized queries produce **caches and copies**; overly broad queries make downstream copies far riskier.

### 25.1. Cache Keys Must Include Scope

| Cache | Risk | Control |
| --- | --- | --- |
| Application cache | Tenant A result served to B | Trusted tenant/actor/task scope, TTL |
| ORM 1st/2nd-level cache | Full entities held in RAM | Cache authorized projections only; review exposure |
| CDN/API cache | Different users receive PII response | `private`/`no-store` or keyed authz semantics |
| Query result cache | Ad-hoc reports hold stale data | Classification/retention/ACLs |
| Materialized view | Raw source snapshot misses deletes | Refresh/reconciliation, ownership/expiry |
| Search/vector index | Indexed deleted/stale rows | Source-version ACL/deletion guards |
| Read replica | Replicates sensitive DB data | IAM, keys/regions, retention |
| BI extract | CSV/dashboard pushed to SaaS | Processor approvals and copy lineage |

### 25.2. Invalidate Caches When Rights Change

When roles are revoked or orders soft-deleted, cached results can keep exposing status/PII. Implement **versioning/TTLs/cancellation, invalidation events, and pre-serve rechecks** scaled to risk. Never assume `WHERE deleted_at IS NULL` in SQL stops API caches from returning old records.

### 25.3. Materialized Views Have Independent Lifecycles

Monthly report tables containing contacts can persist long after source erasure/correction. Maintain **source-to-derivative lineage, refresh/rebuild rules, current access controls, and retention**, rather than modifying source SQL alone.

## 26. Logs, SQL Parameters, Query Telemetry, and Exception Paths

Query minimization does not end once rows return. Queries can inadvertently leak **PII via SQL bind values, result rows, exception messages, or slow-query logs**.

### 26.1. Safe Query Metadata Logging

| Consider Logging | Avoid Logging by Default |
| --- | --- |
| Approved query template/fingerprint | Raw SQL with interpolated user data |
| Repository operation code | Raw customer identifiers/emails/phones |
| Policy-defined table category code | Full rows/result serialization |
| Row count/byte size buckets | Access tokens, payment details |
| Latency/error class | SQL bind parameters carrying PII |
| Scoped audit safe tenant ref | Customer names/full paths |
| Policy/version/decision code | User-supplied SQL text |
| Statement timeout/cancel status | Full connection strings containing secrets |

### 26.2. DB Driver/ORM Instrumentation Logs Too

Applications might suppress SQL logging while **ORM debug modes, drivers, DB slow-query logs, profilers, distributed traces, and error middleware** capture query literals or parameters. Verify **live runtime configurations using synthetic sensitive markers**; never assume parameterized SQL prevents PII logging.

### 26.3. `COUNT` Queries Can Be Sensitive Signals

Even when responses contain only counts, **filtering by emails or rare groups** reveals information. Audits should log **safe operation codes and query policies** instead of dumping raw filter inputs for investigator convenience.

### 26.4. Exceptions Must Not Expose SQL Data

Constraint violations, conversion errors, and SQLState details may embed **table/column names, rejected values, or query fragments** depending on engine/driver. Return **safe codes** publicly and restrict metadata logs; never dump full stacks/params into general logs.

## 27. CDC, Audit History, and Event-Driven Data Copies

Change Data Capture (CDC), write-ahead logs, Kafka topics, outbox events, audit tables, and replays can replicate **far more data than query results**.

### 27.1. CDC Is a Query/Copy Surface

CDC connectors read **full row before/after images** to sync caches, search indexes, or warehouses. If consumers only need status changes, enforce **field-level projections/event contracts** in trusted publishers/transformers. Never stream `password_hash`, `identity_document`, or `personal_contact` to consumers that do not need them.

### 27.2. Schema Evolution Is Not Automatically Permitted

New database columns can flow into **CDC payloads automatically** when connectors capture all columns. Schema changes require **schema registry/producer contract/consumer allowlist updates and DLP checks**. Drop/review `UNKNOWN` fields instead of mirroring them across every stream.

### 27.3. Backfills and Replays

When rebuilding search or stream state, replaying old snapshots can resurrect **soft-deleted/corrected/expired records**. Rebuilds must **apply the current deletion/correction/label/ACL ledger**, preserve tenant/purpose scope, and update copy inventories.

### 27.4. Audit Trails Need Not Store Full Before/After PII

State-change audits can log **safe record refs, actors, state enum transitions, timestamps, policy versions, and reason codes**. When obligations demand raw evidence, isolate it inside a **restricted evidence store with scoped retention** rather than turning general audit tables into full `CustomerEntity` copies.

## 28. Query-Layer Data Deletion and Retention

Records kept under legal/recordkeeping obligations may still be **disallowed in APIs, AI, or analytics**. Query minimization helps block ordinary reuse via **lifecycle predicates and purpose gates**.

### 28.1. States to Distinguish

| State | Meaning | Query Behavior |
| --- | --- | --- |
| `ACTIVE` | Active purpose and processing rights | Approved read projection |
| `RESTRICTED_PROCESSING` / `RESTRICTED_FOR_PURPOSE` | Reserved for one special task | Deny normal reads |
| `SOFT_DELETED` | Hidden from normal operations | Exclude |
| `DELETION_REQUESTED` | Pending erasure/copy cleanup | Exclude/restrict per policy |
| `HELD_FOR_PRESERVATION` | Preserved under scoped authority | Restricted preservation, not general queries |
| `ARCHIVED` | Outside active workflows | Dedicated approved paths |
| `PURGED` | Removed from current source | Never serve from old caches/replays |
| `UNKNOWN` | Insufficient lifecycle evidence | Fail-safe or review |

### 28.2. Missing Lifecycle Filters in Queries

Developers routinely write `SELECT * FROM orders WHERE tenant_id=:tenant` and forget `deleted_at`. RLS/default scopes/views help, yet all read paths must be tested: **REST, GraphQL, batch, BI, AI tools, admin consoles, full-text search, and exports**.

### 28.3. Primary Erasure Does Not Wipe Derived Copies

If earlier queries produced BI extracts, caches, vector indexes, CSVs, or backups, adding `WHERE deleted_at IS NULL` leaves historical copies intact. Data lifecycles require **lineage/disposition/restore reconciliation** with per-copy evidence. Never claim "completely deleted" solely because live queries return zero rows.

### 28.4. Never Treat Holds as Public `SELECT` Exceptions

Held records still obey **current access rights**; holds never grant general read permissions. Combine **retention state and authorized purpose**; never write `OR legal_hold = TRUE` to bypass `deleted_at` in application queries.

## 29. Policy-as-Code for Query Minimization

The YAML below is an **illustrative policy registry**, not executable syntax for PostgreSQL, Spring Security, ORMs, Apache Ranger, or a specific DLP engine. YAML alone filters nothing: **policy adapters/enforcement, trusted identities, database grants, repository tests, and runtime verification** are mandatory.

~~~yaml
policy_id: database-query-minimization-v3
policy_version: 3
state: APPROVED_POLICY
service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Database
topic: Query minimization

sources_of_truth:
  identity: verified-current-actor-and-tenant-context
  task: approved-business-task-registry
  authorization: current-record-action-and-relationship-policy
  classification: versioned-field-label-and-category-registry
  source_catalog: trusted-database-table-column-data-inventory
  retention: reviewed-record-class-purpose-retention
  legal_hold: authorized-scoped-hold-ledger
  recipients: approved-api-analytics-ai-and-export-recipients

defaults:
  unknown_actor_tenant_or_purpose: DENY
  unverified_record_relationship: DENY
  unknown_column_or_category: DROP_AND_REVIEW
  soft_deleted_or_expired_source: EXCLUDE_NORMAL_READ
  missing_classification: RESTRICT_AND_REVIEW
  dynamic_sql_from_client_fields: DENY
  select_star_for_sensitive_models: DENY
  unbounded_result_set: DENY
  unrestricted_aggregate_filters: DENY
  source_error_must_not_return_raw_payload: true
  output_not_in_approved_projection: DROP_AND_REVIEW
  logging_of_raw_sql_bind_parameters: PROHIBITED

query_contracts:
  - id: customer_shipment_status
    owner_ref: approved-shipment-owner
    purpose_ref: explain-current-delivery-status
    actor_rule: current_customer_or_assigned_support_case
    approved_source: customer_orders
    allowed_fields:
      - order_ref
      - delivery_status
      - delivery_eta_window
    required_filters:
      - trusted_tenant
      - authorized_order_ref
      - current_actor_relationship
      - not_soft_deleted
      - current_purpose
    forbidden_categories:
      - authentication_secret
      - identity_document
      - unrelated_customer_history
    pagination:
      mode: SINGLE_AUTHORIZED_RESOURCE
      maximum_rows: 1
    allowed_recipients:
      - approved-status-api
    audit:
      allowed:
        - safe_task_ref
        - safe_order_ref
        - allowed_field_codes
        - policy_version
        - row_count
        - safe_outcome_code
      raw_row_or_sql_parameter_log: false

  - id: support_open_case_list
    owner_ref: approved-support-data-owner
    purpose_ref: assigned-ticket-triage
    actor_rule: active_assigned_support_agent
    approved_source: support_cases
    allowed_fields:
      - case_safe_ref
      - case_status
      - updated_at
      - priority_code
    required_filters:
      - trusted_tenant
      - current_case_assignment
      - permitted_lifecycle_state
    forbidden_categories:
      - full_personal_contact
      - identity_document
      - authentication_secret
    pagination:
      mode: KEYSET
      max_page_size: 50
      cursor_tied_to_actor_tenant_filters_and_expiry: true
      approved_order_by:
        - updated_at_desc
        - case_safe_ref_desc
    cumulative_export_requires_separate_approval: true

  - id: daily_delivery_metrics
    owner_ref: approved-operations-analytics
    purpose_ref: aggregate-delivery-performance
    actor_rule: authorized-operations-analyst
    approved_source: customer_orders
    allowed_fields:
      - delivery_status
      - order_day
      - order_count
    required_filters:
      - trusted_tenant
      - approved_time_window
      - permitted_lifecycle_state
    aggregation:
      measures: [COUNT]
      dimensions: [order_day, delivery_status]
      forbid_individual_identifier_filter: true
      small_group_review_policy_ref: approved-aggregate-disclosure-controls
    allowed_recipients:
      - approved-internal-operations-dashboard

  - id: shipment_partner_export
    owner_ref: approved-shipping-data-owner
    purpose_ref: active-shipment-delivery
    actor_rule: authorized-export-service
    approved_source: shipment_contact_projection
    allowed_fields:
      - shipment_safe_ref
      - approved_delivery_contact_fields
    required_filters:
      - current_shipments_for_approved_processor
      - trusted_tenant_and_partner_relationship
      - approved_time_window
    special_controls:
      - recipient_tenant_region_and_contract_check
      - record_and_field_count_budget
      - separate_export_action_authorization
      - time_bounded_delivery_artifact
      - downstream_copy_inventory_and_cleanup
    default_response: DENY_IF_SCOPE_UNVERIFIED

database_controls:
  use_parameter_binding_for_values: true
  allowlisted_identifiers_and_sort_fields_only: true
  least_privilege_table_column_grants: true
  row_level_security_where_supported: true
  current_tenant_context_verified_per_transaction: true
  security_definer_and_owner_bypass_review: true
  restricted_admin_and_maintenance_roles: true
  no_raw_entity_cache_for_minimal_api_paths: true
  query_plan_review_with_synthetic_data: true
  bounded_time_and_rows: true

data_lifecycle:
  source_status_and_purpose_checked_before_read: true
  legal_hold_does_not_grant_normal_access: true
  query_result_caches_inherit_label: true
  exports_search_indexes_and_cdc_get_copy_lineage: true
  current_deletion_acl_labels_reapplied_on_restore: true
  no_claim_of_physical_deletion_from_filtered_query: true

observability:
  log_only:
    - query_contract_id
    - policy_version
    - safe_actor_and_tenant_refs_when_approved
    - row_count
    - selected_field_codes
    - latency_bucket
    - safe_error_code
    - result_size_bucket
  never_log:
    - raw_personal_identifiers
    - authentication_secrets
    - payment_tokens
    - full_sql_bind_values
    - full_sensitive_result_rows
    - raw_query_text_from_user

testing:
  required:
    - projection_fields
    - tenant_cross_boundary
    - actor_relationship
    - deleted_and_archived_state
    - connection_pool_context_isolation
    - privileged_role_bypass_review
    - pagination_cumulative_export
    - filter_sort_inference
    - sensitive_logs_and_cache
    - legitimate_task_accuracy
    - query_plan_budgets_and_regression
    - restore_and_cdc_replay

review_triggers:
  - new_column_json_key_or_relation
  - new_tenant_or_actor_role
  - new_repository_method_or_query_tool
  - new_orm_graphql_rest_projection
  - new_export_analytics_ai_recipient
  - source_lifecycle_retention_or_hold_change
  - new_search_cache_cdc_or_replica
  - database_policy_view_role_or_pooling_change
  - sensitive_query_or_disclosure_incident
~~~

### 29.1. Policy Is Intent; Queries Are Execution

Declaring `allowed_fields=delivery_status` does not prove live SQL selects solely `delivery_status`. **Safe SQL logging/statement inspection, repository integration tests, grant/RLS validation, and result-boundary checks** verify implementations adhere to contracts.

### 29.2. Controls Differ by Role

Migration/backup service accounts may require wide reads, whereas a status UI API service does not. Enforce **separate least-privileged credentials/roles and network/runtime deployment boundaries** instead of sharing one superuser connection pool across all workloads and hoping developers skip `SELECT *`.

### 29.3. Exceptions Do Not Erase Boundaries

Special investigations may require full records under **case-scoped authority, restricted environments, purpose, duration, owner, reviewer, audits, and cleanup**. Never expose an `includeSensitive=true` parameter on general endpoints or switch global ORMs to eager loading.

## 30. Pseudocode: Constructing Queries Strictly from Approved Projections

The pseudocode below illustrates **server-side query construction** using **trusted task/tenant/actor contexts, allowlisted columns, lifecycle states, and bound parameters**. It is not a production SQL builder; real systems must handle dialects, transactions, nulls, role policies, concurrency, and compliance controls.

~~~python
APPROVED_STATUS_COLUMNS = (
    "o.order_ref",
    "o.delivery_status",
    "o.delivery_eta_window",
)


def load_minimal_order_status(actor, order_ref, task_ref, services):
    identity = services.identity.require_authenticated(actor)
    task = services.tasks.resolve_current_task(task_ref, identity)

    if task is None or task.type != "ORDER_STATUS_VIEW":
        return {"decision": "DENY", "reason": "task_unavailable"}

    contract = services.query_contracts.active_for(task.type)
    if contract is None:
        return {"decision": "REVIEW", "reason": "query_contract_missing"}

    resource = services.catalog.current_resource(
        order_ref, tenant_scope=identity.tenant_safe_ref
    )
    if resource is None or resource.lifecycle_state != "ACTIVE":
        return {"decision": "DENY", "reason": "resource_unavailable"}

    if not services.authorization.can_read_fields(
        actor=identity,
        task=task,
        resource=resource,
        fields=contract.approved_fields,
        purpose=contract.approved_purpose,
    ):
        return {"decision": "DENY", "reason": "no_authority"}

    if not services.classification.fields_verified_for_contract(
        resource, contract
    ):
        return {"decision": "REVIEW", "reason": "classification_unverified"}

    # Never accept columns from user input; list is server-owned.
    columns = APPROVED_STATUS_COLUMNS
    if not services.query_schema.columns_match_contract(columns, contract):
        return {"decision": "DENY", "reason": "unexpected_projection"}

    sql = """
      SELECT o.order_ref, o.delivery_status, o.delivery_eta_window
      FROM customer_orders o
      WHERE o.tenant_id = :tenant
        AND o.order_ref = :order
        AND o.deleted_at IS NULL
        AND EXISTS (
          SELECT 1
          FROM customer_order_access a
          WHERE a.tenant_id = o.tenant_id
            AND a.order_ref = o.order_ref
            AND a.actor_ref = :actor
            AND a.can_read_status = TRUE
            AND a.revoked_at IS NULL
        )
      LIMIT 1
    """
    params = {
        "tenant": identity.tenant_safe_ref,
        "order": resource.safe_ref,
        "actor": identity.actor_safe_ref,
    }

    # Real driver/API must bind parameters, never string-format SQL.
    rows = services.database.read_only_bound_query(sql, params, max_rows=1)
    if len(rows) > 1 or any(
        field not in contract.approved_fields for row in rows for field in row
    ):
        return {"decision": "DENY", "reason": "result_contract_violation"}

    services.audit.metadata_only(
        contract_ref=contract.safe_ref,
        actor_ref=identity.actor_safe_ref,
        resource_ref=resource.safe_ref,
        allowed_field_codes=contract.approved_fields,
        row_count=len(rows),
        decision="ALLOW",
    )
    return {"decision": "ALLOW", "rows": rows}
~~~

### 30.1. Why Multi-Layer Scope Checks?

Access tables can lag, DB roles can be misconfigured, or actors can lose permissions mid-flight. For sensitive actions and data, verify **current authoritative permissions, row guards, and output bounds** proportionate to risk; no single SQL query resolves every cross-system race condition.

### 30.2. Omit Raw Parameters from Audits

Parameters can include **linkable `order_ref`s or sensitive filters**. Audits should record only **scoped safe refs/codes**, timestamps, policy versions, decisions, and row counts. Route legitimate forensic needs through a separate restricted evidence store rather than logging full parameter maps.

### 30.3. Denials Must Not Leak Information

Returning `resource_not_found` versus `out_of_tenant` creates an **enumeration side channel** for clients. Public responses should return generic safe unavailability messages, while internal security audits record detailed reason codes.

## 31. Pseudocode: Pagination and Export Budgets

Paginated queries can still exfiltrate entire datasets. Budgets tied to **actor/task/tenant/recipient** bound total transferred volume.

~~~python
def fetch_scoped_case_page(actor, task_ref, cursor_token, services):
    identity = services.identity.require_authenticated(actor)
    task = services.tasks.current_approved_task(task_ref, identity)
    if task is None:
        return {"decision": "DENY"}

    contract = services.contracts.get("SUPPORT_OPEN_CASE_LIST")
    if not services.authorization.can_list_cases(identity, task, contract):
        return {"decision": "DENY"}

    cursor = services.cursors.verify_scoped_token(
        cursor_token,
        actor_ref=identity.actor_safe_ref,
        tenant_ref=identity.tenant_safe_ref,
        task_ref=task.safe_ref,
        filters_version=contract.filters_version,
    )
    if cursor_token and cursor is None:
        return {"decision": "DENY"}

    page_size = min(task.approved_page_size, contract.max_page_size)
    if page_size <= 0:
        return {"decision": "DENY"}

    if not services.budgets.reserve_query_and_transfer(
        identity, task, max_records=page_size
    ):
        return {"decision": "REVIEW_OR_LIMIT"}

    # Query strictly uses approved columns, actor relationship,
    # trusted tenant, lifecycle state, and keyset cursor.
    page = services.case_reader.query_authorized_projection(
        actor=identity,
        task=task,
        field_allowlist=contract.allowed_fields,
        cursor=cursor,
        page_size=page_size,
    )
    services.budgets.commit_actual_records(identity, task, len(page.rows))

    return {
        "decision": "ALLOW",
        "items": page.rows,
        "next_cursor": services.cursors.sign_scoped_next_cursor(
            page.last_sort_key, identity, task, contract
        ),
    }


def authorize_bulk_export(actor, request, services):
    identity = services.identity.require_authenticated(actor)
    plan = services.exports.verify_approved_case_specific_plan(
        actor=identity,
        recipient_ref=request.recipient_safe_ref,
        requested_fields=request.field_codes,
        time_window=request.time_window,
    )
    if plan is None:
        return {"decision": "DENY"}
    if not services.authorization.can_export_with_purpose(identity, plan):
        return {"decision": "DENY"}
    if not services.exports.enforce_row_field_byte_and_destination_budgets(plan):
        return {"decision": "REVIEW"}
    # Only permits job to build scoped projection with expiry and copy registry.
    return {"decision": "ALLOW_SCOPED_EXPORT", "approved_plan_ref": plan.safe_ref}
~~~

### 31.1. Cumulative Budgets Must Prevent Races

If 10 parallel requests check "100 records remaining" and each reads 100, limits fail. Budget reservation/commit requires **transactional/atomic controls or idempotency/fencing**, plus reconciliation when tasks abort midway.

### 31.2. Cursors Bind Scope Without Conferring Authority

A valid signed cursor from yesterday grants zero rights once a role is revoked. Revalidate **current actor/tenant/task/source status** on every page; cursors represent continuation state, not unlimited bearer credentials.

### 31.3. Exported Files Are New Copies

Approved exports do not inherently manage lifecycles. Register **files, storage regions, recipients, permissions, classifications, retention, and deletion statuses**; avoid orphaned temporary CSVs in object storage or CI artifacts.

## 32. Threat Model: How Query Minimization Gets Bypassed

| Threat/Gap | Scenario | Control |
| --- | --- | --- |
| `SELECT *` overfetch | Status query returns full entity | Explicit columns + repository tests |
| Missing tenant filter | `WHERE order_ref` matches across colliding IDs | Trusted tenant + RLS/relational checks |
| Client-controlled tenant | User supplies someone else's `tenant_id` | Identity-derived tenant, reject spoofing |
| IDOR | User guesses another `order_ref` | Current actor–record relationship |
| Column discovery | GraphQL requests internal flags | Per-field authorization/projection |
| Filter inference | Filtering/sorting on sensitive values | Allowed searchable dimensions |
| Aggregate differencing | Multiple filters isolate tiny `COUNT`s | Output reviews/privacy budgets |
| Pagination harvesting | Client scrapes all pages | Cumulative task/export budgets |
| ORM eager loading | Getters/graph loads pull full PII | Query plans/assert SQL projections |
| GraphQL N+1 | Per-node queries or cross-tenant batching | Scoped batching, DataLoader keys |
| Unsafe dynamic SQL | Sort/column inputs concatenated raw | Allowlisted identifiers, bound values |
| RLS bypass | API connects as owner/`BYPASSRLS` role | Least-privileged roles + tests |
| Session tenant leak | Connection pool carries stale context | Transaction-scoped trusted context |
| Stored procedure escalation | Broad `SECURITY DEFINER` function | Review function grants and query scopes |
| Soft-delete bypass | Repository forgets `deleted_at` filter | Central lifecycle policy + tests |
| Archived record misuse | BI reads history outside purpose | Specialized authorized paths |
| Query logging | Bind parameters log emails/tokens | Metadata-only query fingerprints |
| Query plan leakage | `EXPLAIN` prints sensitive literals | Restricted analysis, synthetic testing |
| Temp spills | Sorts/hashes spill unencrypted temp data | DB encryption/config/resource limits |
| Full CDC payloads | Status consumer receives raw PII | Schema projections/event contracts |
| Cross-tenant cache | Cache key omits tenant | Scope-aware caching/ACL rechecks |
| Reindex resurrection | Old backup reloads deleted rows | Current lifecycle/deletion ledger |
| AI tool SQL | Model `SELECT *`s arbitrary tables | Purpose-scoped tool endpoints, PEPs |
| Snapshot restore | Old raw rows carry stale ACLs | Isolated restore/revalidation |
| Excess data preview | Support dashboard loads full JSON | Task-specific DTOs |
| Ignored query timeouts | Expensive unbounded queries run free | Deadlines + workload budgets |
| Bulk export via UI | Scraping via repeated pagination | Distinct export policies/anomaly detection |
| Hidden JSON fields | Metadata conceals secrets/PII | JSON-key allowlists |
| Overbroad privileges | Shared DB role for API and backups | Role separation, column/table grants |

### 32.1. Threat Models Must Reflect Real Privileges

Developers may use restricted accounts while DBAs/backup operators hold broader access. Service-layer query minimization does not stop privileged actors reading disks/backups. Apply **least privilege, admin audits, break-glass procedures, KMS, and incident response** for privileged paths.

### 32.2. Do Not Blame Every Leak on Queries

A system with exact queries can still leak PII via **raw request-body logs, unsafe caches, object exports, or AI provider routes**. Maintain **copy graphs/recipient maps** rather than assuming SQL tests guarantee total data protection.

## 33. Negative and Positive Test Matrix

| Test | Scenario | Expected Result |
| --- | --- | --- |
| `SELECT *` added to status repo | Query fetches extra columns | CI SQL projection assertion FAILS |
| `identity_document` column added to entity | Legacy repository projection | Must not auto-select new column |
| Task only needs status | Query selects customer email | Deny/review field contract |
| Tenant A requests B's order | Cross-tenant `order_ref` | Zero rows returned |
| Colliding `order_ref` across tenants | JOIN omits tenant key | Test catches cross-tenant leak |
| Client supplies tenant | Request overrides `tenant_id` | Identity context prevails |
| Actor loses assignment | Support case revoked | Current query denied |
| Request missing task purpose | Missing `task_ref` | Deny/Review; never widen scope |
| Stale RLS session context | Pool reuse A → B | Tenant isolation PASSES |
| RLS superuser misconfig | API uses bypass role | Deployment security test FAILS |
| RLS insert/update policy | Update via read role | Scoped `USING`/`WITH CHECK` enforced |
| `SECURITY DEFINER` proc | Function reads broadly | Role/proc review flags issue |
| View definer behavior | Underlying row guard bypassed | Effective privileges verified |
| Deleted row | `deleted_at` non-null | Excluded from normal views |
| Archived record | Read-only dashboard queries history | Denied outside purpose |
| Legal hold flag | Held but soft-deleted record | Excluded from normal UI |
| Query with `NULL` tenant | Dynamic `OR tenant IS NULL` | Fail closed |
| Bound params | Client sends SQL injection payload | SQL structure unchanged |
| Dynamic sort input | `sort_by=password_hash` | Rejected/allowlisted |
| Filter inference | Filtering by hidden `fraud_flag` | Unauthorized filter rejected |
| `LIMIT` without ordering | Nondeterministic results | Tests require deterministic ordering |
| Deep offset page | Excessive offset | Bounded/reviewed |
| Tampered keyset cursor | Mismatched actor/tenant token | Scope verification denies |
| Repeated pagination crawl | User scrapes every page | Cumulative budget/approval blocks |
| Per-individual `COUNT` | Aggregate filters distinct emails | Privacy policy denies/reviews |
| Small-group aggregate | Single user in bucket | Suppressed/reviewed per policy |
| JOIN fan-out | Order `COUNT` tripled by tickets | SQL correctness test FAILS |
| JSON metadata | Nested token in extra field | Projection drops/reviews |
| GraphQL aliases/fragments | Hidden sensitive field requested | Field authz denies |
| GraphQL DataLoader | Cross-tenant caching | Scoped keys/TTLs enforced |
| JPA entity fetch | ORM `SELECT`s full row | SQL capture test FAILS |
| JPA lazy serializer | Getter fires related query | Unintended SQL detected |
| Page count query | `COUNT` leaks out-of-scope total | Count matches authorized filter |
| Streaming export | 1M rows across batches | Separate export approval/budget checked |
| CSV staging | Temp export in shared bucket | Copy inventory/IAM/TTL check fails |
| AI tool SQL | Model asks `SELECT * FROM customers` | Tool/field contract denies |
| RAG search | Tenant B chunk returned to A | Pre/post ACL checks block |
| Raw bind logging | ORM/debug prints customer phone | Metadata-only log test enforces |
| SQL exception | Error embeds secret | Safe error code returned |
| Query plan | Accidental `EXPLAIN ANALYZE` on DML | Safety/purpose review blocks |
| DB temp files | Huge sort spills raw data | Workload/storage controls triggered |
| CDC schema update | New secret column enters events | Schema registry drops/denies |
| Materialized view | Source deleted, view retains row | Deletion reconciliation runs |
| Stale cache | Role revoked, cached hit remains | ACL recheck/invalidation prevents serve |
| Backup restore | Old deleted row returns | Deletion ledger reapplied |
| Query policy registry down | Fallback to all fields | Denied/reviewed (fail closed) |
| Slow legitimate query | Budget blocks valid finance reconciliation | Approved specialized workflow executes |
| Query telemetry dashboard | Email placed in metric label | Linkable/high-cardinality labels denied |
| Read-only app role | Attempts `UPDATE`/`DELETE` | DB privileges deny |

### 33.1. Positive Tests: Confirming Legitimate Utility

- Authorized tenant customer receives **status and ETA** without raw contact details.
- Assigned Support views **case list projections** with stable pagination and no identity evidence queries.
- Approved Finance runs reconciliation via a **restricted workflow** with exact fields and retention.
- Approved analytics gets **aggregated metrics** respecting small-group thresholds per policy.
- REST/GraphQL responses honor contracts without omitting genuinely required fields.
- Batch exports for authorized processors **emit strictly approved subsets** and register recipients/copies.
- Query plans utilize proper indexes/time windows without unnecessary timeouts.
- Valid migrations/backups run under dedicated roles without broadening API roles.
- When contracts lack a needed field, teams update via versioned review rather than reverting to `SELECT *`.
- Erased/corrected records remain absent across **cache refreshes, CDC replays, and DR restores**.

### 33.2. Inspect Actual SQL and Returned Bytes

Mapper unit tests can PASS even when SQL runs `SELECT *`; inspect **SQL shapes/projections, result-set metadata, driver row/column counts, query plans, logs, and downstream copies** using synthetic fixtures. For RLS databases, test against **real roles and connection pool settings**, not mocks alone.

### 33.3. Synthetic Data and Test Scope

Include at least **two tenants, assigned/unassigned actors, deleted/held records, rare sensitive fields, nested JSON, large rows, group size 1, stale ACLs, CDC copies, and backup restore fixtures**. Never copy raw production PII into CI or external diagnostics to test minimization.

## 34. Metrics: Privacy, Performance, and Business Utility

| KPI | Calculation/Observation | What Not to Over-Infer |
| --- | --- | --- |
| **Approved query contract coverage** | Query paths with verified owner/purpose/fields / discovered paths | Missing dynamic queries inflates percentages |
| **Explicit projection coverage** | Sensitive read paths avoiding `SELECT *` / inspected paths | ORMs may silently emit extra SQL |
| **Rows overfetch ratio** | Rows returned vs. rows needed for task | Does not inherently reflect sensitivity |
| **Columns overfetch ratio** | Columns selected vs. allowed required columns | One leaked secret outweighs 10 safe fields |
| **Sensitive category exposure** | Prohibited fields observed in tested result paths | Detectors have blind spots |
| **Tenant/actor authorization pass** | Negative tests denied / expected denials | Does not cover unexamined privileged paths |
| **Per-task data transfer** | Bytes/rows sent to app/recipient per task | App caches/logs require separate tracking |
| **Rows scanned/returned ratio** | DB plans/telemetry | Performance efficiency is not privacy compliance |
| **Query plan/spill rate** | Temp spills, sequential scans, sort cost | Depends on workload and data shape |
| **Pagination cumulative budget adherence** | Tasks staying in bounds / tested tasks | Per-page limits allow slow harvesting |
| **Unbounded export attempts** | Blocked/reviewed events per role/task | Distinguish legitimate reconciliation |
| **Small-group disclosure events** | Unauthorized aggregate filters/outputs | Multi-query aggregates allow inference |
| **RLS/role posture** | Verified roles/policies / effective DB roles | Owners/bypass roles require review |
| **Stale cache/deleted row returns** | Violations post-revocation/deletion | Cache misses do not verify copy cleanup |
| **CDC/schema drift alerts** | New fields appearing outside contracts | Schema changes do not auto-update allowlists |
| **Query telemetry safety** | Raw param/result leak detections | Scanner gaps tracked separately as `UNKNOWN` |
| **Data-copy inventory coverage** | Query-derived caches/exports/replicas with owners / discovered | Include external SaaS recipients |
| **Task accuracy/completion** | Business operations succeed accurately | Deny-all is not a valid solution |
| **Latency/p95 and DB load** | Query durations, CPU, I/O, memory | Low latency is not authorization |
| **Retention/deletion correctness** | Current and restored paths passing lifecycle tests | Query filtering != physical erasure |

### 34.1. Example Coverage Calculation with Explicit Denominator

Suppose **180 read-query paths** are discovered: **110** have approved task contracts, explicit projections, and runtime SQL tests; **30** have projections awaiting authorization verification; **20** are background/ETL jobs lacking field inventories; **12** are newly generated GraphQL/ORM queries; **8** are ownerless legacy privileged scripts. **Verified query minimization coverage = 110/180 ≈ 61.1%**. Never report 100% by counting only the 110 passing paths.

### 34.2. Byte-Reduction Example Requiring Category Checks

An endpoint called 50,000 times/day previously selected 40 columns/row (~4 KB/row) and is redesigned to select 4 allowed columns (~240 B/row). Assuming one row per call, daily transfer drops from roughly **200 MB/day to 12 MB/day** before headers, compression, and protocol overhead. Yet **byte reductions** only carry meaning alongside **category checks**: a single leaked payment token remains a critical flaw.

### 34.3. Fast Query Plans Do Not Equal Access Rights

An index shrinks page reads, yet the SQL can still **return the wrong tenant**. Dashboards must track **data protection posture** and **performance posture** separately, with task utility as the third dimension. Never cite low p95 latency as privacy evidence.

### 34.4. Counting "Blocked `SELECT *`" Is a Signal, Not the Goal

Tracking rule violations spots drift, yet developers can simply rewrite `SELECT *` as `SELECT` listing all 30 PII columns explicitly. Measure **required field contracts, actually queried columns, returned categories, scopes, and downstream copies**.

## 35. Governance, Ownership, and Query Changes

| Role | Responsibility |
| --- | --- |
| **Product/Business owner** | Purpose, expected outputs, and utility thresholds |
| **Data owner** | Categories, field necessity, record scopes, and exceptions |
| **Data steward** | Inventories, lineage, classification/retention states |
| **DBA/Data platform** | Roles, RLS, views, indexes, query plans, slow-query posture |
| **Backend team** | Repository projections, bound params, service authorization |
| **Security/IAM** | Actor/tenant/action policies, bypass risks, threat models |
| **Privacy/Legal/Records** | Purpose, retention, legal holds, deletion standards |
| **Analytics/BI owner** | Measures/dimensions, small groups, approved recipients |
| **AI/RAG/Tool owner** | Tool query contracts, chunk/field minimization |
| **SRE/Observability** | Query telemetry, DB alerts, traces, and logs |
| **Cloud/KMS** | Keys/regions/access, backups/replicas |
| **Processor/Partner owner** | External export scope, recipients, contracts, copies |
| **Control assessor** | Runtime tests, metrics, exceptions, and evidence |

### 35.1. Process for Adding a Field

1. Describe **user task, actor, and purpose**.
2. Justify why the **field is directly necessary for output/decision**.
3. Identify **classification/category and source/version**.
4. Determine **row/tenant/record relationships** required alongside the field.
5. Choose **transformations** if raw precision is unnecessary.
6. Identify **API/BI/AI/external recipients** and retention.
7. Update **query contract + projection code + grants/RLS as needed**.
8. Write **positive/negative tests, SQL shape assertions, and output validations**.
9. Review **query plans, indexes, caches, and logs**.
10. Obtain owner approval, canary deploy, monitor drift.
11. Re-review whenever task, role, schema, or processor changes.

### 35.2. Avoid Overly Permissive Generic Repositories

A public `findAllByFilter(Map<String,Object>)` method lacking allowlists effectively becomes an arbitrary data export engine. Use **purpose-specific repositories/read services**; if generic querying is genuinely unavoidable, enforce **validated schemas, trusted query planners, per-field/row authorization, rate budgets, and scoped output controls**.

### 35.3. Bounded, Scoped Exceptions

A fraud analyst needing `RESTRICTED` details for an approved case receives a **specialized secure query/report** specifying **purpose, record IDs, fields, approver, time window, secure output/retention, and audit**. Never grant global `SELECT *` roles merely to save repository updates.

## 36. Case Study: Support API Fetching Full Records Just to Return Order Status

**Scenario:** An e-commerce platform maintains `customer_orders`, `customers`, `identity_evidence`, `payment_records`, and `support_cases`. Endpoint `GET /orders/{ref}/delivery-status` uses an ORM:

1. `findById()` fetches the full `OrderEntity`.
2. `EAGER` mappings pull `CustomerEntity`, multiple contact fields, and financial flags.
3. A JOIN on `customer_ref` **omits `tenant_id`**, occasionally linking across tenants.
4. The service maps only `delivery_status` and ETA into a DTO, leading developers to assume it is safe.
5. Debug ORM settings write **SQL bind parameters** into logs.
6. A GraphQL resolver attaches `supportNotes` whenever clients request nested fields.
7. The cache key relies solely on `order_ref` with a long TTL.
8. A Support bot feeds the entire `OrderEntity` into AI prompts to explain delivery delays.
9. Scheduled batch jobs export full CSVs to shipping partners despite needing only a handful of columns.
10. Restoring an old snapshot resurrects soft-deleted orders in search results.

### 36.1. Issue Matrix

| Issue | Impact | Fix |
| --- | --- | --- |
| Full-entity `SELECT` | PII crosses DB driver/ORM | Query projection selecting strictly 3 fields |
| `EAGER` relationships | Hidden overfetch and join fan-out | Separate read model; avoid full graph |
| JOIN missing composite key | Cross-tenant leak | Trusted tenant scoping + relationship checks |
| Unchecked client field selection | Can request `supportNotes` | Field-level authorization |
| ORM bind logging | PII stored in SIEM/APM | Metadata-only query fingerprints |
| Cache keyed only by `order_ref` | Cross-tenant cached responses | Scope-aware keys and ACL rechecks |
| AI receiving full entity | Excess data sent to provider | Typed facts/tool projections |
| Full carrier CSV | Exfiltration/excess retention | Approved export columns/rows |
| Restore resurrects deleted rows | Deletion/correction drift | Current lifecycle ledger + reindex guards |
| Broad DB role | Query bugs carry wide blast radius | Least-privileged app role, RLS/column grants |
| No cumulative limits | Scraping via repeated pagination | Per-task budgets and export policy |

### 36.2. Redesigned Flow

~~~mermaid
flowchart TD
    REQ[Status request or support ticket] --> ID[Authenticate actor and trusted tenant]
    ID --> PURPOSE[Resolve current approved task]
    PURPOSE --> AUTH[Authorize record/action/field/relationship]
    AUTH --> CONTRACT[Select task-specific query contract]
    CONTRACT --> DB[Bound SQL: explicit cols + tenant + status]
    DB --> DBROLE[(Least privileged DB role / RLS)]
    DBROLE --> RESULT[Minimal status projection]
    RESULT --> API[Validate response/output scope]
    API --> USER[Authorized user]
    RESULT --> AI[Optional approved AI explanation with minimal facts]
    DB --> TRACE[Safe SQL fingerprint and row-count metadata]
    RESULT --> COPY[Scope-aware short-lived cache]
    COPY --> LIFECYCLE[Current deletion/ACL revalidation]
~~~

### 36.3. Improved SQL Query Example

~~~sql
SELECT
    o.order_ref,
    o.delivery_status,
    o.delivery_eta_window
FROM customer_orders AS o
WHERE o.tenant_id = :trusted_tenant_id
  AND o.order_ref = :requested_order_ref
  AND o.deleted_at IS NULL
  AND EXISTS (
      SELECT 1
      FROM customer_order_access AS a
      WHERE a.tenant_id = o.tenant_id
        AND a.order_ref = o.order_ref
        AND a.actor_ref = :authenticated_actor_ref
        AND a.can_read_status = TRUE
        AND a.revoked_at IS NULL
  )
LIMIT 1;
~~~

The access table check is **illustrative** and not the entire security policy; real systems must verify **purpose/time/case assignments and classification**.

### 36.4. Remediation Order

1. **Contain exposure:** restrict API DB account privileges and disable raw parameter logging.
2. **Inventory paths:** ORM, REST, GraphQL, Support AI, warehouse, cache, CDC, and export jobs.
3. **Define contracts:** field/row/time/purpose rules across status, finance, and support.
4. **Patch projections:** update SQL/ORM queries for explicit columns and safe JOINs.
5. **Authorization:** enforce current actor/tenant/resource/case relationships prior to querying.
6. **DB defense:** apply least privilege, evaluate RLS/views, and test bypass roles.
7. **Pagination/exports:** enforce cumulative budgets and separate export approvals.
8. **Caching:** partition by scope/version and invalidate on permission/lifecycle changes.
9. **AI tools:** supply strictly model-approved projections, never full entities.
10. **CDC/restores:** apply current deletion/label/ACL ledgers and scoped reindexing.
11. **Testing:** run two-tenant fixtures, SQL capture, log scans, and GraphQL nested tests.
12. **Metrics:** measure overfetch, exposure, status accuracy, and p95 latency.

### 36.5. Evidence-Based Status Reporting

You can accurately report: "The status endpoint now uses an approved three-column projection with actor/tenant relationship checks; runtime SQL tests verify `CustomerEntity` is not loaded; in-scope cache/AI paths are updated. Historical exports/log copies remain under retention processing and verified disposition." Never claim "all copies of customer PII are erased" while CSVs, backups, or unknown recipients remain.

## 37. Practice Exercises and Guided Solutions

### 37.1. Scenario Prompt

An online learning platform contains these tables:

- **A — `students`:** email/phone, enrollment status, DOB, verified ID, account state.
- **B — `enrollments`:** `course_ref`, status, approved timestamps, tenant, student relationship.
- **C — `payments`:** amount, tokenized instruments, status, finance metadata.
- **D — `certificates`:** issue date, public verification code, private learner notes.
- **E — `support_tickets`:** free-text complaints, attachments, assignment.
- **F — `audit_history`:** actions, prior versions, deleted fields.
- **G — `analytics_snapshots`:** aggregates and archived student cohorts.
- **H — `ai_memory`/`vector`:** derived summaries and embeddings from student data.

Endpoints include: **view enrollment status**, **Finance reconciliation**, **Support ticket handling**, **AI progress explanation**, and **graduation rate reporting**. The backend currently uses `SELECT *` and eager ORM relations, GraphQL lets clients select arbitrary fields, APIs return `Page` totals, caches key solely by `student_ref`, and BI exports full student rows. After soft-deleting students, search indexes and restore snapshots still retain records.

**Tasks:**

1. Build a **task–field–row–time–recipient matrix** for the five use cases.
2. Write a SQL query reading strictly **`enrollment_status`, `course_ref`, `next_action_code`** for the current student.
3. Add trusted **tenant, actor relationship, and lifecycle state** filters.
4. Identify fields **prohibited from reading** in the status workflow.
5. Design **column grants/RLS** and list bypasses/caveats.
6. Contrast **`Page` totals, `Slice`, keyset pagination**, and cumulative export risks.
7. Write a cohort aggregate query incorporating **small-group protection**.
8. Explain **JOIN fan-out and cross-tenant joins** when combining A/B/C.
9. Fix GraphQL N+1 via **scoped projection batching** without overfetching.
10. Write a **tool contract** ensuring AI receives strictly allowed facts.
11. Explain why **post-ORM masking** fails source minimization.
12. Map source-to-copy flows across **caches, BI, CDC, vectors, logs, and backups**.
13. Write 15 negative tests covering tenants, RLS, JSON, deleted rows, filter inference, etc.
14. Define KPIs tracking **verified projection coverage and row/column overfetch**.
15. Describe handling **approved Finance exports** without loosening app API permissions.
16. Design a review workflow when adding a **`medical_accommodation_note`** column to `students`.
17. Sketch a restore flow preventing **deleted student resurrection**.
18. Report outcomes without **confusing query exclusion with physical erasure**.

### 37.2. Guided Solution Outline

**Questions 1–4:** Enrollment status needs only course/status/next action plus a safe reference if needed; source queries verify current authenticated student, tenant, enrollment state, and purpose. Omit DOB, email, phone, ID documents, payment tokens, free-text tickets, and audit histories.

**Questions 5–7:** Enforce RLS/column grants per app role and test owner/bypass/connection pooling behaviors. Pagination needs stable sorting and safe cursors; cumulative exports demand separate permissions. Cohort aggregations must prevent small-group inference or enforce specialized disclosure policies.

**Questions 8–10:** Join on tenant + foreign keys and verify fan-out; authorize GraphQL field selections; batch strictly authorized refs in DataLoaders. AI tools consume typed projections rather than full `StudentsEntity` objects.

**Questions 11–14:** Post-ORM masking cannot undo bytes already read/logged. Copy maps span responses/caches, CDC, vectors, BI, logs, and snapshots. KPIs include unknown/dynamic paths in denominators rather than counting solely passing repository tests.

**Questions 15–18:** Finance uses dedicated approved export flows/roles and recipient lifecycles rather than letting status APIs SELECT payments. `medical_accommodation_note` introduces a sensitive category requiring schema/projection/CDC/index/backup reviews. Restores apply current deletion/ACL/label ledgers prior to serving; report per-copy/residual status with evidence.

## 38. Common Misconceptions

| Misconception | Why It Is Wrong | How to Handle It |
| --- | --- | --- |
| "`SELECT *` then map a small DTO is minimal." | Raw bytes already traversed driver/ORM | Project directly at query/source |
| "`LIMIT 10` is safe." | Can still hit wrong tenant/columns/harvest | Enforce scope + page/budget controls |
| "Client `WHERE tenant_id` is enough." | Clients can spoof tenants | Use trusted identity context |
| "RLS replaces all authorization." | Misses purpose, fields, role/bypass checks | Pair app PEPs + RLS defense in depth |
| "RLS still holds under superuser roles." | Bypass semantics differ | Use least-privileged roles and test |
| "Connection pools reset tenant context automatically." | Session state can leak across reuse | Transaction-scoped setup/cleanup |
| "Views always enforce caller privileges." | Definer/invoker semantics vary by DBMS/version | Verify effective privileges |
| "Unreturned columns cannot be inferred." | `WHERE`/`ORDER`/`COUNT`/timing side channels | Enforce filter/sort/output policies |
| "Hashed email is anonymous." | Low entropy and linkability | Review purpose/retention/correlation |
| "Fast indexed queries are secure queries." | Can still read unauthorized scopes | Enforce permissions + projections |
| "`EXPLAIN ANALYZE` is always harmless." | Actually executes the query | Restrict to authorized test contexts |
| "`ORDER BY` isn't needed with `LIMIT`." | Row order is unstable | Add deterministic tie-breakers |
| "`OFFSET` pagination stops exports." | Pages can be looped | Enforce cumulative task budgets |
| "Keyset cursors grant access rights." | Cursors never replace actor authz | Revalidate scope/current rights |
| "JOINs only affect performance." | Can cause cross-tenant leaks/fan-out | Enforce composite keys/`EXISTS` |
| "Fix N+1 by loading the full object graph." | Overfetches PII | Use scoped batch projections |
| "GraphQL selection sets automatically block PII." | Backends may still fetch full entities | Pair field authz + query projections |
| "Aggregates are never personal data." | Small groups and repeated differencing | Enforce group/output controls |
| "Streaming queries shrink total exposure." | Still emits all rows if unbounded | Enforce record/field export policies |
| "Parameterized queries prove authorization." | Injection defense != access control | Both are required |
| "Soft delete = hard purge." | Current source/backups/indexes keep old data | Run lifecycle and copy reconciliation |
| "Legal holds allow routine reads." | Preservation != normal operational purpose | Restrict to authorized hold workflows |
| "CDC is purely technical syncing." | Carries full before/after PII | Enforce producer field contracts |
| "Correct DB queries keep caches safe." | Stale/cross-tenant cache hits | Use scoped caches + invalidation |
| "Hiding fields in the API stops querying them." | ORMs/drivers still pull them | Run SQL shape assertions |
| "Checking authz once at batch start suffices." | Permissions/purpose can change mid-run | Enforce version/cancellation/rechecks |
| "Logging SQL params is fine for debugging." | Leaks PII/secrets in bind values | Log safe fingerprints/error codes |
| "Restored snapshots apply current ACLs." | Restores may reinstate stale grants | Restore isolated and reapply policies |
| "Querying fewer bytes means data is erased." | Bytes remain on disk/copies | Verify physical disposition separately |
| "One query contract fits every task." | Fields/purposes/recipients differ | Define task-specific contracts |
| "Blocking all large queries ensures privacy." | Legitimate analytics/DR need volume | Use approved restricted workflows |

## 39. Query Minimization Implementation Checklist

- [ ] Inventoried **all read paths**: REST, GraphQL, ORM, BI, admin, ETL, AI, and search.
- [ ] Every query path defines **task/purpose/owner and data contract**.
- [ ] Effective classifications/categories derive from a provenance-backed registry.
- [ ] New `UNKNOWN` fields cannot auto-flow into `SELECT`/JSON/CDC outputs.
- [ ] Every endpoint uses **explicit field projections**, never `SELECT *` on sensitive tables.
- [ ] Full entities are never loaded solely to construct minimal DTOs.
- [ ] Actor, tenant, record relationship, and purpose are verified prior to querying.
- [ ] Tenant IDs come from **trusted identity sources**, never client parameters.
- [ ] Row filters include **current lifecycle/retention/purpose** states per policy.
- [ ] Archived/held/deleted records are excluded from arbitrary normal queries.
- [ ] Filters and sort fields are allowlisted per actor/task, not just output columns.
- [ ] Query values use **bound parameters**; identifiers resolve from trusted allowlists.
- [ ] `WHERE`/`JOIN` predicates always enforce composite tenant scoping.
- [ ] `JOIN` fan-out and aggregate semantics are verified for correctness.
- [ ] `EXISTS` is preferred when checking only relationship existence.
- [ ] `LIMIT` includes deterministic `ORDER BY` whenever stable pagination is needed.
- [ ] Page sizes, offsets/cursor expiries, and cumulative record budgets are bounded.
- [ ] Base64 raw PII is never used as a public pagination cursor.
- [ ] Repeated pagination cannot bypass separate export policies.
- [ ] Analytics queries enforce approved dimensions/time windows and small-group controls.
- [ ] RLS/column grants/views/procedures are verified under actual roles and DB versions.
- [ ] Application DB pools do not use superuser/broad bypass roles.
- [ ] Connection pools and tenant policy contexts never leak between requests.
- [ ] `SECURITY DEFINER` functions, migrations, BI, and backup roles undergo separate review.
- [ ] ORM fetching and generated SQL are verified via synthetic integration tests.
- [ ] GraphQL fields/aliases/fragments/nested selections enforce per-field authorization.
- [ ] GraphQL/DataLoader caches include tenant/actor/task scope.
- [ ] N+1 issues are solved via **scoped batching/projections**, never full graph loads.
- [ ] Indexes/time windows/predicates optimize performance without replacing authorization.
- [ ] Query plans and `EXPLAIN ANALYZE` run only with proper authorization and zero raw param exposure.
- [ ] Temp spills/logs/slow-query instrumentation never create unintended raw PII copies.
- [ ] Query resource guards enforce timeouts and row/time/bandwidth budgets.
- [ ] Streaming jobs enforce scopes/recipients/retention rather than auto-exporting full tables.
- [ ] Batch/export artifacts record owners, approved storage, IAM, and expiration.
- [ ] AI tools return strictly typed minimal query outputs, never arbitrary `SELECT *`.
- [ ] RAG retrieval enforces current ACL/label/status before feeding models.
- [ ] Query result caches, materialized views, and search/vector indexes carry copy lineage.
- [ ] CDC/outbox events enforce field allowlists and schema drift checks.
- [ ] Source deletions/corrections propagate across caches, BI, AI, CDC, and scoped backups.
- [ ] Backup/DR restores never resurrect deleted rows or outdated grants.
- [ ] Tested two-tenant isolation, revoked actors, deleted/held rows, and nested JSON secrets.
- [ ] Tested parser/ORM query shapes, result-set fields, logs, GraphQL, and AI tools.
- [ ] Audits store query contract/policy/version/row counts rather than raw bind values.
- [ ] Negative tests cover filter inference, cursor tampering, and pagination harvesting.
- [ ] Positive tests prove business accuracy, avoiding overly broad deny-all behavior.
- [ ] Metrics measure verified query coverage, overfetch, categories, query plans, and task utility.
- [ ] Coverage denominators include dynamic/legacy/unknown paths, not just audited repositories.
- [ ] Governance triggers review when adding columns, roles, tools, recipients, RLS, views, indexes, CDC, or caches.
- [ ] Exceptions carry timeboxes, record/field scope, approvers, and evidence.
- [ ] Query row exclusion is never conflated with physical byte/copy disposition.

## 40. Summary: Ask the Database Strictly What the Authorized Task Needs

Query minimization protects data **before it leaves the source**. Rather than relying on `LIMIT` or trimming response DTOs, engineers must establish **purpose, actor/tenant/record relationships, classification/categories, strictly required columns, time windows, granularity, recipient rights, and lifecycle status** prior to issuing SQL. **Explicit projections, bounded predicates, parameter binding, role/RLS/column controls, safe pagination, and per-task export budgets** form a control chain far stronger than any single technique.

In multi-tier architectures, queries feed **ORM entities, caches, search indexes, CDC events, BI extracts, AI tool outputs, logs, and backup snapshots**. Narrowing a query does not erase existing copies; after corrections, revocations, or deletions, systems must **reconcile current state and manage derived artifacts with clear owners and retention**. Queries must still return enough data to **solve approved business tasks accurately**—when fields are missing, update projections through versioned review rather than reverting to `SELECT *`.

**Remember:** **Never `SELECT` everything and hope the application strips excess fields.** Always **query minimal columns, rows, timeframes, and precision bound to current task and authorization**, applying **trusted tenant/actor contexts, explicit projections, row/column authorization, and bounded results**. **RLS, encryption, masking, pagination, and SQL parameterization complement one another yet do not replace query minimization.** Evaluate **returned data, processed data, downstream copies, and business outcomes**, and claim deletion or containment strictly within **evidence-backed scope**.
