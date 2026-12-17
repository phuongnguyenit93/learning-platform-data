# Key Stability, Size, and Mutability

An online store uses email addresses to identify customers. Initially, this approach seems reasonable: emails are readable, usually do not collide across accounts, and are available at sign-up. One day, however, a customer asks to change their email address, while the old address is already recorded in orders, payment history, support tables, and events sent to external systems. Changing a piece of contact information suddenly becomes a multi-place update problem.

That scenario raises three important questions when choosing a **key** in a relational database:

1. **Stability:** Will the key remain unchanged throughout the object's lifecycle, or might business rules require changing it?
2. **Size:** How much space does the key occupy in tables, foreign keys, and indexes, and how does it affect querying?
3. **Mutability:** When a key must be edited, an identification policy changes, or you migrate from one key type to another, how must the system protect data relationships?

This lesson belongs to the **Keys and Identifiers** chapter, within the fundamentals of database management systems, tables, relationships, integrity constraints, and SQL. The goal is not to pick one universally best key type, but to know how to **assess change risk and operational cost before a key becomes the coupling point of the entire system**.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish **candidate keys**, **primary keys**, **foreign keys**, **natural keys**, **surrogate keys**, and **composite keys**.
- Evaluate keys by **uniqueness, stability, size, identification scope, and generation mechanism**.
- Explain why email addresses, phone numbers, product codes, or employee codes may be unsuitable as primary keys even if currently unique.
- Compare `BIGINT`, UUIDs, and text keys across different scales and identifier-generation patterns.
- Analyze the impact of key changes on foreign keys, indexes, transactions, APIs, caches, and integrated systems.
- Design a controlled key migration that preserves referential integrity with live data.

## 2. What Is a Key in the Relational Model?

In the relational model, keys help **distinguish tuples** and **establish relationships** between data. In SQL, keys are usually realized as a column or group of columns with corresponding constraints.

| Concept | Meaning | Example |
|---|---|---|
| **Candidate key** | A **minimal** attribute set that can uniquely identify a row per business rules. | `customer_id` or `account_code` if both are unique and qualify. |
| **Primary key (PK)** | The key chosen as the main identifier of rows in a table. | `customers.customer_id`. |
| **Alternate key** | A candidate key not chosen as the primary key. | `customers.account_code` when `customer_id` is the PK. |
| **Foreign key (FK)** | A column or group of columns referencing an eligible key in another table or the same table. | `orders.customer_id` points to `customers.customer_id`. |
| **Natural key** | Formed from attributes carrying business meaning. | Organization-issued customer code, product `sku`. |
| **Surrogate key** | An identifier created primarily to identify a record, carrying no business meaning. | Sequence/identity IDs, UUIDs. |
| **Composite key** | A key consisting of two or more attributes. | `(order_id, line_no)` of an order line. |

**A candidate key must be minimal:** if `customer_id` alone is already unique, `(customer_id, email)` is also unique yet **is not a minimal candidate key** if adding `email` is unnecessary to distinguish rows.

In SQL, `PRIMARY KEY` requires both uniqueness and non-`NULL` components. `UNIQUE` also enforces uniqueness, though `NULL` rules can differ by DBMS; a `UNIQUE` constraint on a nullable column should not automatically be assumed to be a candidate key meeting all theoretical conditions. Clearly define the domain, `NOT NULL` requirements, and comparison semantics during evaluation.

### Example: Stable Primary Key, Business Key Still Protected

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    account_code VARCHAR(30) NOT NULL UNIQUE,
    email VARCHAR(254) NOT NULL,
    full_name VARCHAR(150) NOT NULL
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    placed_at TIMESTAMP NOT NULL,
    FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id)
);
```

The `customer_id` and `order_id` values in this example are **supplied by the application or a DBMS ID generator before insertion**; the `CREATE TABLE` snippet does not configure auto-generation yet. Syntax for `IDENTITY`, `AUTO_INCREMENT`, sequences, and timestamp types depends on the DBMS.

Here:

- `customer_id` is the **technical primary key**.
- `account_code` is a **business identifier** protected with `UNIQUE`.
- `email` is **contact information**; the system may allow changes, permit shared emails across accounts, or require uniqueness depending on business rules. Never assume emails are always unique.
- `orders.customer_id` links orders to customers **independently of name or email changes**.

Core principle: **the primary key can be a stable technical identifier, while important business codes still get uniqueness constraints when needed**. Choosing a surrogate key does not mean skipping duplicate checks on business attributes.

## 3. First Criterion: Key Stability

### 3.1. Stability Means "Rarely Changing Over the Record's Lifecycle"

A stable key retains its value as the object is created, updated, transitions states, and is used across other systems. That does not mean a key is absolutely "frozen": even technical identifiers may need changes during database merges or architectural migrations. However, **the less a key changes, the fewer referencing places need modification**.

| Key Candidate | Why Might It Change? | Stability Assessment |
|---|---|---|
| Personal email | User changes email, loses access to address, account policy changes. | Usually poorly suited as a long-term PK. |
| Phone number | Number changes, carrier reassignment, multiple contact numbers. | Usually unstable and introduces country normalization issues. |
| Company-issued employee code | May change on department transfers, HR mergers, or coding scheme updates. | Code governance rules must be verified. |
| SKU code | May change when adjusting product catalogs, suppliers, or categorization. | Business-meaningful, not inherently immutable. |
| System-generated `BIGINT` | Without embedded semantics, can remain fixed per record. | Usually a stable choice within the ID generation scope. |
| Generated & persisted UUID | Created at recording time, independent of business attributes. | Usually stable; duplicate and generation rules still apply. |
| `(order_id, line_no)` | Line numbers may change if renumbered during sorting. | Stable **if** `line_no` is an immutable line identifier, not a display position. |

**Uniqueness at the present moment differs from stability over time.** A `UNIQUE` `email` column with no duplicates today may still need edits tomorrow. Do not pick a primary key simply because "it already exists and is currently unique."

### 3.2. What Happens If Email Is Used as the Primary Key?

Suppose the initial design is:

```text
customers
  email (PK)
  full_name

orders
  order_id (PK)
  customer_email (FK -> customers.email)
```

When a customer changes their email, order records referencing the old email must remain valid. There are at least two technical ways to handle this:

- **Update the primary key and foreign keys** via a synchronized workflow, possibly using `ON UPDATE CASCADE` if supported by the DBMS and constraints.
- **Do not use email as the primary key**; store a fixed `customer_id` and update only the `email` column.

The first approach can work within one DBMS, but when email also lives in **caches, URLs, exported files, event messages, history tables, or external services**, foreign key cascades do not automatically fix those places. You must account for everything outside the DBMS as well.

The second approach decouples **customer identity** from **mutable contact details**, making it far easier to manage as the system evolves.

### 3.3. Keys Should Avoid Embedding Mutable Business Semantics

A design like `order_id = 'HN-2026-000145'` is readable, yet becomes painful if an order transfers regions, annual code conventions change, or branches merge. You do not need to drop such codes; store it as a **display `order_number`** while keeping an internal `order_id` stable.

```text
order_id      = 501245           (technical identifier)
order_number  = HN-2026-000145   (business display code)
```

When using a technical identifier, the system still needs a mechanism ensuring `order_number` is unique within its defined scope (system-wide or per branch), if required by business rules.

### 3.4. Stability and History Are Not the Same Problem

When an email changes, some screens must show the customer's **current email**; some documents may need to retain the **email address used when placing the order**. Therefore, both may be needed simultaneously:

- `orders.customer_id`: stable customer reference.
- `orders.contact_email_at_order`: snapshot of contact info at order placement time.

Do not use historical email addresses as the primary linking key; nor should you assume a foreign key alone satisfies historical snapshot requirements. **Identity and snapshot data serve two distinct purposes.**

## 4. Second Criterion: Key Size

### 4.1. Where Does Size Matter?

Keys appear repeatedly: once in the parent table, many times in **foreign keys**, as well as in **indexes**, `JOIN` operations, logs, and payloads between application and DBMS.

Suppose there are one million orders across one hundred thousand customers. If `orders` uses a foreign key of an email roughly 40 bytes long instead of an 8-byte `BIGINT`, the foreign key values alone in order rows grow substantially. Indexes and internal structures incur related overhead as well.

However, **you cannot multiply key length by row count to compute exact disk size**. Actual storage depends on encoding, NULL bitmaps, row headers, page layout, compression, fill factor, indexes, and how the DBMS stores keys.

### 4.2. Comparing Common Key Types

| Key Type | Typical Representation Size | Strengths | Trade-offs |
|---|---|---|---|
| Signed 32-bit `INTEGER` | 4 bytes | Compact; common; widely compatible. | Positive range is limited; requires growth forecasting. |
| Signed 64-bit `BIGINT` | 8 bytes | Compact compared to many string keys; huge value range. | Centralized generation may require allocation/coordination; sequential IDs can be guessed. |
| 128-bit binary UUID | 16 bytes of identifier data | Distributed generation; tiny collision risk with proper strategy. | Larger than `BIGINT`; generation order affects indexes. |
| Standard string UUID `xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx` | 36 display characters | Readable/shareable in APIs and logs. | Text storage can cost more than binary, depending on DBMS and charset. |
| `VARCHAR` holding email/SKU | Variable length | Business-meaningful, human-readable. | Can be long, mutable, and dependent on collation/normalization. |
| Composite key with multiple columns | Sum of components plus overhead | Can express natural relationships or uniqueness scopes. | Foreign keys and `JOIN` predicates carry multiple columns; column order affects indexes. |

Numbers in this table are **typical data-type representation sizes**, not exact per-record byte footprints in every DBMS. For instance, a native UUID column typically stores identifier data more compactly than a `CHAR(36)` string. Even `CHAR(36)` varies in storage footprint across storage engines, encodings, and DBMSs.

### 4.3. Illustrating Scale Impact

Suppose a referenced key is stored **10 million times**, comparing two representations with raw key payloads of **8 bytes** vs. **16 bytes**:

```text
BIGINT:   10,000,000 ×  8 bytes ≈  80 MB of raw key data
UUID:     10,000,000 × 16 bytes ≈ 160 MB of raw key data
Diff:                           ≈  80 MB of raw key data
```

This calculation uses decimal MB and **excludes** row headers, page headers, indexes, compression, buffers, WAL logs, or keys duplicated across DBMS structures. Real impact must be measured with capacity tools and query plans in your target system.

A minor difference at one million rows can become significant at billions of rows, especially when keys appear in many child tables or indexes. Conversely, for small tables, **stability, correctness, and operational simplicity** usually outweigh saving a few bytes.

### 4.4. Keys and Index Mechanics

Many DBMSs use **B-tree/B+tree** structures for primary keys or standard indexes. Key size can influence how many entries fit per page and how much data must be read when traversing indexes.

Distinguish implementation details:

- In some engines, such as **InnoDB**, the primary key defines the **clustered index** organization and primary key values also appear inside secondary index entries. A wide primary key can enlarge secondary indexes.
- In other engines, such as standard PostgreSQL heap tables, secondary index entries do not copy the primary key via that same mechanism; storage costs must be assessed per product.
- Secondary indexes for looking up `email` or `sku` may still be necessary even when they are not the primary key.

**There is no law that "shorter keys always produce faster queries."** Short keys help storage efficiency, yet performance also depends on value distribution, index type, query shapes, write frequency, caching, and DBMS storage architecture.

## 5. Key Generation: Sequential, Random, or Time-Ordered?

### 5.1. Auto-Increment Integers

A common approach uses `IDENTITY`, `AUTO_INCREMENT`, sequences, or equivalent DBMS mechanisms to issue IDs.

Advantages:

- `INTEGER`/`BIGINT` types are compact and easy to use as foreign keys.
- Increasing IDs are generally friendly to sequential index insertions in many cases.
- Simple when applications have one ID source or DBMS-managed allocation.

Limitations and notes:

- Auto-generated IDs **are not gapless sequential numbers**: rollbacks, aborted transactions, sequence caching, or allocation errors can leave gaps.
- Do not use auto-increment IDs as **legally compliant invoice numbers** if business rules demand a separate numbering and audit workflow.
- When multiple independent nodes issue IDs, use range partitioning, an ID service, or another mechanism to avoid duplicates.
- Sequential IDs can leak relative order or scale if exposed publicly; **they are not an authentication/authorization mechanism**.

For a signed 64-bit `BIGINT`, the standard maximum positive value is `9,223,372,036,854,775,807`. Though huge, it remains a **finite domain** that requires management when special allocation strategies are used.

### 5.2. UUID v4 and Time-Sortable UUIDs

A **UUID** is a 128-bit identifier widely used to generate IDs across multiple processes without central sequential allocation, provided proper algorithms are followed.

- **UUID v4** relies primarily on random bits. Collision probability is tiny with a strong randomness source, yet not a **mathematical guarantee against ever colliding**. `PRIMARY KEY`/`UNIQUE` constraints are still needed to catch collisions if they occur.
- **UUID v7** combines a timestamp component with remaining bits, designed so values tend to sort chronologically. Strict monotonic ordering under concurrent generation or clock shifts still depends on implementation. For B-trees, ordering traits can be advantageous compared to random v4 keys.
- Formats such as ULID also provide sortable identifiers, though they are **not identical** to UUIDs and require checking storage, comparison, library, and generation support in the target system.

Use UUID v7 or similar formats only when the DBMS, drivers, and libraries have solid support. Timestamp fields inside identifiers can leak approximate creation times; UUIDs in general **do not replace secret tokens and do not grant access permissions**.

### 5.3. Insertion Order and Index Fragmentation

When inserting into a B-tree:

- **Monotonically increasing** keys typically concentrate writes near the end of the structure, benefiting locality and caching in many workloads.
- **Random** keys can scatter writes across many pages, increasing I/O pressure, page splits, or cache misses in certain configurations.
- However, increasing keys under very high concurrent write load can also create **contention hot spots** at the tail of the index. How the DBMS distributes writes and index types determines real effects.

Never assert that UUID v4 is always slow or sequential IDs are always fast. Measure **INSERT throughput, index size, lock contention, p95/p99 latency, and maintenance costs** on real workloads.

## 6. Third Criterion: Key Mutability

### 6.1. Primary Keys Can Change, But the Cost Extends Beyond One Row

In SQL, a primary key is a stored value and can in principle be updated if constraints, privileges, and the DBMS permit. However, **updating an already-referenced key** impacts:

1. **Foreign keys:** child tables hold the old value.
2. **Constraints and indexes:** the DBMS must re-verify uniqueness and update access structures.
3. **Transactions:** multi-row updates must be coordinated; may cause lock waits, conflicts, or large writes.
4. **APIs and URLs:** object IDs exposed to clients can become long-lived identifiers in bookmarks or integrations.
5. **Caches and event queues:** old keys may linger in cache keys, unprocessed messages, retries, or audit logs.
6. **Reporting warehouses and data replicas:** synced data may arrive late; two systems might temporarily use different keys.

Therefore, a good key is usually chosen so **routine business changes do not entail changing identity relationships**.

### 6.2. Does `ON UPDATE CASCADE` Solve Everything?

Consider an example using a business code as the key:

```sql
CREATE TABLE products_by_sku (
    sku VARCHAR(40) PRIMARY KEY,
    name VARCHAR(150) NOT NULL
);

CREATE TABLE order_items_by_sku (
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL,
    sku VARCHAR(40) NOT NULL,
    PRIMARY KEY (order_id, line_no),
    FOREIGN KEY (sku)
        REFERENCES products_by_sku(sku)
        ON UPDATE CASCADE
);
```

If the DBMS supports `ON UPDATE CASCADE` on that constraint, when `products_by_sku.sku` changes inside a transaction, the DBMS updates related foreign key values per the cascade policy. This protects **referential integrity within the DBMS**.

Still, trade-offs remain:

- **Many child rows** may need updating, increasing write volume and transaction duration.
- Modified keys may appear in indexes and other tables.
- Cascading updates **do not automatically fix IDs stored in other services' data, caches, or exported files**.
- Such constraints may not exist or work as expected in NoSQL databases or certain distributed configurations.

When SKUs can change, an easier-to-manage option is using a fixed `product_id` as the primary key and keeping `sku` as a business attribute with a uniqueness constraint if needed.

### 6.3. When a Key Must Change, Plan the Migration

A classic need is **migrating from email as primary key to a technical `customer_id`** without losing order history.

Assume the legacy system has:

```text
customers(email PK, full_name, ...)
orders(order_id PK, customer_email FK -> customers.email, ...)
```

Target model:

```text
customers(customer_id PK, email UNIQUE, full_name, ...)
orders(order_id PK, customer_id FK -> customers.customer_id, ...)
```

A conceptual phased roadmap typically looks like:

1. **Audit dependencies:** list every foreign key, query, API, cache, event, and external integration using `email` as an identifier; identify duplicate/invalid tuples.
2. **Expand schema:** add `customer_id` on the parent table and populate unique IDs; add `customer_id` on child tables along with transition indexes while keeping old columns.
3. **Backfill existing data:** map each `orders.customer_email` to the exact `customers.customer_id`; resolve invalid emails, deleted customers, or unmatched cases without misassigning IDs.
4. **Sync writes during transition:** ensure new orders carry valid `customer_id`; if dual-writing is needed, control atomicity, race conditions, and consistency. Implementation depends on application/DBMS.
5. **Enforce and verify constraints:** once data is complete, add `NOT NULL`, foreign keys, or required constraints; verify row counts and unmatched records.
6. **Switch applications and integrations:** use `customer_id` for links; keep `email` for contact/lookup. If external systems used email as ID, agree on the new identifier contract and compatibility window.
7. **Swap primary key and clean up legacy columns:** only after all dependents have migrated and a rollback plan exists, switch primary key constraints, drop old foreign keys, and remove obsolete columns.

This is a **phased migration pattern**, not a SQL script that runs identically on every DBMS. Adding columns, building indexes, swapping PK/FKs, table locks, DDL rollback behavior, and online migrations behave differently across DBMSs. On live systems serving traffic, measure lock duration and define stop/rollback checkpoints.

### 6.4. Example Verification Query Before Cutover

Once both parent and child tables have `customer_id` backfilled, check for unmatched orders:

```sql
SELECT o.order_id, o.customer_email
FROM orders AS o
LEFT JOIN customers AS c
  ON c.customer_id = o.customer_id
WHERE o.customer_id IS NULL
   OR c.customer_id IS NULL;
```

This snippet assumes the tables are in an **intermediate state** where both `orders.customer_email` and `orders.customer_id` exist. If the query returns rows, investigate and fix them before enforcing `NOT NULL`/FK.

An extra check compares old emails against parent emails **at migration time**. However, if emails are allowed to change during backfill, that check must be designed alongside the sync mechanism rather than treating every post-change email difference as a broken link.

## 7. Composite Keys: When Should Multiple Columns Be Kept?

### 7.1. Composite Keys Represent a Scoped Identifier

An order line item can be identified by **order ID and line sequence number**:

```sql
CREATE TABLE order_items (
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (order_id, line_no)
);
```

In this table, `line_no = 1` can appear in **many** orders; only the pair `(order_id, line_no)` is unique. This is a reasonable **composite key** if line numbers are issued **stably and never renumbered** after deletion or display reordering.

If users can drag-and-drop reorder lines, it is better to store a separate `display_position` so reordering never mutates keys. You can also choose a surrogate `order_item_id` if order lines need to be referenced by many other tables via one compact ID.

### 7.2. Multi-Tenant Identification

Suppose each customer company is a `tenant`, and `customer_code` is unique only **within each tenant**. Then the business key is `(tenant_id, customer_code)`, not `customer_code` alone.

```sql
CREATE TABLE tenant_customers (
    tenant_id BIGINT NOT NULL,
    customer_code VARCHAR(40) NOT NULL,
    full_name VARCHAR(150) NOT NULL,
    PRIMARY KEY (tenant_id, customer_code)
);
```

This model has a **clear uniqueness scope**. If a child table uses a foreign key to this table, it must reference all relevant components:

```sql
CREATE TABLE tenant_orders (
    tenant_id BIGINT NOT NULL,
    order_id BIGINT NOT NULL,
    customer_code VARCHAR(40) NOT NULL,
    PRIMARY KEY (tenant_id, order_id),
    FOREIGN KEY (tenant_id, customer_code)
        REFERENCES tenant_customers(tenant_id, customer_code)
);
```

This composite constraint protects the order–customer relationship within the same tenant at the DBMS layer. The application **must still enforce authorization** so tenant A users cannot access tenant B orders; having `tenant_id` in a key does not replace authentication and access control.

Composite keys can widen foreign keys and indexes, yet allow business codes to share values across independent scopes. Deciding between a composite key and a global technical `customer_id` requires assessing `tenant_id` stability, cross-tenant customer moves, and query patterns.

## 8. Natural Keys vs. Surrogate Keys: Asking the Right Questions

### 8.1. No Single Answer Fits Every Table

| Scenario | Typically Appropriate Design | What to Verify |
|---|---|---|
| Customer with mutable email | Technical `customer_id` as PK; email as attribute with its own rules. | Must email be unique? If so, define normalization and collation. |
| Product with warehouse-managed SKU | Stable `product_id` as PK; `sku` can be `UNIQUE`. | Can SKUs be reused, changed, or issued per supplier? |
| User–role junction table | Can use `(user_id, role_id)` as PK. | Can the same pair appear multiple times over time or context? |
| Order line items | `(order_id, line_no)` or `order_item_id`. | Do other tables reference individual lines? Are line numbers renumbered? |
| Country/currency code tables | Business codes can serve as keys if stability rules fit. | Can codes change, retire, or require history tracking? |
| Data created across offline devices | UUID or another distributed ID strategy. | Are sync, duplicate detection, and ID re-mapping on import needed? |
| Multi-tenant systems | Scoped composite keys or global surrogate with scoped constraints. | Are tenant boundaries and permissions protected across tables? |

Sometimes a **natural key is great**: if the domain is small, codes are tightly governed, stable, and exist independently of the object, using the code as the key simplifies the model. Yet "natural" does not automatically mean "reliable long term."

### 8.2. Technical Identifiers Do Not Replace Business Rules

Suppose each company allows only **one account per employee code**. Adding `employee_id BIGINT PRIMARY KEY` does not prevent two rows from sharing `employee_code`. Add a uniqueness constraint in the right scope:

```sql
CREATE TABLE employees (
    employee_id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    employee_code VARCHAR(40) NOT NULL,
    full_name VARCHAR(150) NOT NULL,
    UNIQUE (tenant_id, employee_code)
);
```

This design separates two responsibilities:

- **`employee_id`** preserves stable references.
- **`UNIQUE (tenant_id, employee_code)`** enforces the business rule against two employees sharing a code in one tenant.

If an employee code can be reused after an employee leaves, an unconditional `UNIQUE` may be unsuitable. In that case, clarify how status, history, and temporal uniqueness scope are modeled—for example, using conditional uniqueness mechanisms if the DBMS supports them.

## 9. Key Stability in APIs and Distributed Systems

### 9.1. Do Not Confuse IDs with Access Permissions

A URL like `/orders/501245` identifies an order. However, **knowing an ID does not mean being permitted to view the order**. The application must verify the caller's identity and permissions for every order, even when using hard-to-guess UUIDs.

Sequential IDs make enumeration easier; UUIDs make guessing harder in many situations, yet **they are not an authorization control**. Never use public IDs as passwords or access tokens.

### 9.2. Identifiers Across System Boundaries

In a multi-service architecture, a customer may have identifiers in CRM, billing, and sales apps. Never assume `customer_id = 123` in two systems represents the same person.

A mapping table may be needed:

```text
customer_identity_mapping(
    local_customer_id,
    external_system,
    external_customer_key
)
```

A reasonable unique key for a link might be `(external_system, external_customer_key)`, depending on system policy. Merging two customers or syncing data requires recognition, verification, and deduplication rules; **you cannot join records merely because their numeric IDs match**.

### 9.3. Global vs. Scoped Identifiers

An `order_id` may only be unique within one database; if two branches generate numbers starting from 1, importing data produces colliding IDs.

Possible options:

- Issue IDs at a **central source** for all branches.
- Partition **ID ranges/namespaces** by branch or tenant.
- Generate **UUIDs** across nodes with a suitable strategy.
- Use a **composite key** such as `(branch_id, local_order_id)`.

Each option trades off size, complexity, generation order, and stability when changing branches. The scope of "unique" must be **explicitly stated**: within a table, a tenant, a system, or across multiple systems.

### 9.4. IDs and Idempotency Keys Serve Different Purposes

An **order's primary key** identifies a created order. An **idempotency key** can identify **a business request** to avoid creating two orders when a customer double-clicks or an app retries after a timeout.

The two keys can relate, yet **must not be treated as identical merely because both are identifier strings**. Applications typically need storage for processed requests alongside proper constraints so a single request never produces multiple outcomes, even under concurrency or network failures.

## 10. A Practical Key Selection Workflow

Before finalizing keys for a new table, answer these questions:

1. **What does a row represent?** A customer, an email, an order, or an order line? Without defining the entity clearly, you cannot choose the right key.
2. **What is the uniqueness scope?** System-wide, per tenant, per order, or per year? Is history required or code reuse allowed?
3. **Can candidate attributes change for business reasons?** Emails, SKUs, phone numbers, branch codes, and display sequence numbers must all be reviewed.
4. **Where is the key used?** How many child tables, indexes, APIs, event records, reports, caches, and external services rely on it?
5. **What are the record volume and growth rate?** Is key width significant relative to storage, caches, and `JOIN`/`INSERT` volume?
6. **Where is the key generated?** One DBMS, multiple servers, offline devices, or data imports? How must the generator handle collisions?
7. **Are there business rules needing protection independent of the PK?** If using a surrogate key, you still need `UNIQUE`, `NOT NULL`, or appropriate constraints on natural codes.
8. **If the key ever changes, is there a safe migration path?** Check backfills, constraints, transitional states, historical data, and integration compatibility.

### Illustrative Trade-off Matrix

| Criterion | Internally Generated `BIGINT` | Binary UUID | Email/SKU as PK | Composite Key |
|---|---|---|---|---|
| Business independence | Good if issued immutably | Good if issued immutably | Depends on email/SKU rules | Depends on stability of each component |
| Typical size | Small (8 bytes) | Larger (16 bytes) | Variable and potentially long | Depends on total component size |
| Distributed generation | Needs coordination or range partitioning | Convenient with suitable generation algorithm | Depends on business code issuer | Convenient if scopes are cleanly partitioned |
| Human readability | Moderate | Harder to read | Easy to recognize meaning | Can be understandable in context |
| Change impact | Rarely changes for business reasons | Rarely changes for business reasons | May need updates when business data changes | Changing one component can trigger widespread updates |

This table reflects **design tendencies**, not absolute guarantees of performance, uniqueness, or operability. Verify against your actual DBMS, version, storage engine, and workload.

## 11. Self-Check with Practical Scenarios

**Scenario 1 — Email as Primary Key.** The `customers` table uses `email` as PK, and `orders` uses `customer_email` as FK. The company allows customers to change emails. What must be evaluated before redesigning?

**Hint:** Audit all FKs and external data using email, cascade capabilities, and multi-table update cost. Consider adding a fixed `customer_id` as PK, making email an attribute with its own rules, and migrating in phases.

**Scenario 2 — Is a Smaller Key Always Better?** A table has 5,000 records, uses UUIDs, and has no performance issues. Should it immediately switch to integers just to save 8 bytes per raw key value?

**Hint:** Insufficient justification. Weigh migration cost, integrated systems, ID generation, and real load. Do not micro-optimize size when changing keys introduces more risk than benefit.

**Scenario 3 — Drag-and-Drop Order Lines.** The key of `order_items` is `(order_id, position)`, yet users frequently reorder display positions. Where is the design flaw?

**Hint:** `position` is **mutable** display data and should not be assumed to be an immutable identity component. Use a fixed `line_no`, `order_item_id`, or another strategy; keep `display_position` separate.

**Scenario 4 — Duplicate Employee Codes.** `employees` has an auto-increment PK `employee_id`, yet two employees in the same tenant receive the same `employee_code`. Does this violate the primary key? Can it still be wrong in the business domain?

**Hint:** Does not violate the PK if `employee_id` differs, yet can violate company policy. Add `UNIQUE (tenant_id, employee_code)` if codes must be unique per tenant, plus appropriate normalization rules.

**Scenario 5 — Two Branches Issuing Overlapping Codes.** Hanoi and Ho Chi Minh City both have an order `order_id = 1001`. When importing data into a shared table, what solutions are viable?

**Hint:** Change identification scope via `(branch_id, local_order_id)`, map to global IDs, or adopt a shared ID-issuing mechanism from the start. Never merge two distinct orders merely because their IDs match.

**Scenario 6 — IDs and Authorization.** An app switches order IDs from auto-increment integers to UUID v4, then removes checks verifying whether the user is permitted to view an order. Is the design secure?

**Hint:** No. Harder-to-guess UUIDs do not replace resource-level authentication and authorization.

**Scenario 7 — Changing SKU Policy.** A company wants to overhaul all SKU assignment rules, and SKU serves as an FK in dozens of tables. What should be considered?

**Hint:** Use a stable `product_id` as PK/FK and keep SKU as a business code with appropriate constraints. Inventory all dependencies and plan backfill, query updates, backward compatibility, and then retirement of old SKU references.

**Scenario 8 — UUID v4 vs. v7.** A service generates IDs across multiple nodes, writing continuously into a table with a B-tree PK index. Can we conclude v7 is always faster than v4?

**Hint:** No. v7 tends to sort chronologically and **may** aid locality, yet you must check generation method, indexes, write contention, page splits, and the actual DBMS. Both still require uniqueness protection.

## Summary

A good key must **accurately identify the object within a defined scope**, stay stable across routine business changes, have a size suited to data volume and indexes, and allow scaling or migration as the system grows.

**Natural keys** offer readability yet can shift with business rules. **Surrogate keys** such as `BIGINT` or UUIDs decouple record identity from mutable attributes, yet do not replace uniqueness constraints on business codes. **Composite keys** suit scoped or associative identification when all components are truly stable.

When choosing keys, weigh **stability, size, ID generation capability, and change cost** together. This decision directly impacts foreign keys, normalization, SQL queries, indexes, transactions, integrations, and database operations for years to come.
