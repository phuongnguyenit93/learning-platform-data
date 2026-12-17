# PRIMARY KEY and UNIQUE: Ensuring Uniqueness by Purpose

> **Chapter:** Integrity Constraints  
> **Module:** `DATABASE_FUNDAMENTALS` — fundamentals of database management systems, relational and non-relational models, keys, integrity constraints, basic SQL, transactions, concurrent access, indexing, connectivity, and data operations.  
> **Running Context:** An e-commerce system managing customers, products, orders, and payment attempts. SQL examples use **PostgreSQL**; certain details regarding `NULL`, indexing, and conflict handling vary across database management systems.

When designing a database, the question "can this value be duplicated?" requires at least two follow-up questions: **"duplicated within what scope?"** and **"duplicated according to what business meaning?"**.

Two customers can share the same name. One customer cannot have two records with the same `customer_id`. Two stores belonging to two businesses might use the same SKU code if the rule only requires SKUs to be unique *within each business*. A payment attempt retried by the system due to a network error must be recognized so it is not recorded as two separate transactions.

Two essential SQL constraints that address many of these scenarios are **`PRIMARY KEY`** and **`UNIQUE`**. Both protect uniqueness, yet they **differ in role, `NULL` handling, allowed count per table, and scope**. Choosing the right constraint begins with understanding identifiers and business rules.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain primary keys, candidate keys, alternate keys, and unique constraints in a relational table.
2. Distinguish `PRIMARY KEY` from `UNIQUE`, particularly regarding `NOT NULL` and the number of constraints per table.
3. Choose **single-column or multi-column** uniqueness scopes aligned with business rules.
4. Predict the impact of `NULL`, string comparison rules, inactive states, and historical data on uniqueness checks.
5. Write PostgreSQL examples to create tables, add primary keys, `UNIQUE`, conditional unique indexes, and handle insert conflicts.
6. Recognize the relationships among `PRIMARY KEY`, `UNIQUE`, and `FOREIGN KEY`.
7. Explain why duplicate checks in the application are insufficient under concurrent writes.
8. Inspect existing data before adding constraints and choose a safe maintenance approach.

## 2. Uniqueness Has Multiple Meanings

Suppose a system stores:

| Entity | Attribute | Can It Repeat? | Scope of Evaluation |
|---|---|---|---|
| Customer | `customer_id` | No | Entire customers table |
| Customer | `full_name` | Yes | A person's name is not a unique identifier |
| Customer | `customer_code` | No, per example rule | Entire system |
| Customer | `email` | Depends on policy; may be missing | A normalized email may be required to be unique |
| Product | `product_id` | No | Entire products table |
| Product | `sku` | May be forbidden from repeating | System-wide or **per business (tenant)** |
| Order | `order_id` | No | Entire system |
| Order line | `line_no` | Can repeat across orders | Unique within one order: `(order_id, line_no)` |
| Payment | `provider_transaction_id` | No duplicates once issued by provider, within provider scope | `(provider, provider_transaction_id)` |
| Payment | `idempotency_key` | No duplicates within defined request scope | Example: `(provider, idempotency_key)` |

**Do not assume every column used for lookups needs `UNIQUE`**. For example, many customers can live in the same city; many products can share a commercial name; many valid payments can have the same amount. Making such attributes unique would reject valid data.

Conversely, if a business code *must* be unique without a database-level constraint, two concurrent write requests can create duplicates even if the application checks beforehand.

## 3. Candidate Keys, Primary Keys, and Alternate Keys

In relational database theory:

- **Superkey:** a set of attributes sufficient to uniquely identify each row; may contain redundant attributes.
- **Candidate key:** a **minimal** superkey, meaning removing any attribute makes it no longer sufficient to uniquely identify rows.
- **Primary key:** one candidate key chosen as the official identifier of a row.
- **Alternate key:** other candidate keys not chosen as the primary key, often enforced with `UNIQUE` combined with `NOT NULL` when the domain does not allow missing values.
- **Natural key:** an identifier drawn from business semantics, such as a SKU code managed by an organization.
- **Surrogate key:** a system-generated identifier carrying no direct business meaning, such as `BIGINT IDENTITY` or `UUID`.

Suppose a customer has a system-assigned `customer_id = 1024` and a business-rule `customer_code = 'C000024'`. Both can distinguish rows if kept unique and non-empty. Choosing `customer_id` as `PRIMARY KEY` and `customer_code` as `UNIQUE` allows the application to use a stable key for table relationships while still protecting the business code.

**Uniqueness in current data does not prove a column is a good candidate key.** Simply having no two people with the same name right now does not mean `full_name` will always remain unique. Decisions must rely on **long-term business invariants**, not inferences from a small data sample.

## 4. `PRIMARY KEY`: The Mandatory Row Identifier

`PRIMARY KEY` requires that **no two rows share the same key value** and **no key component is `NULL`**.

```sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_code TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL,
    email TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Here:

- `customer_id` is the primary key. PostgreSQL automatically generates values via `IDENTITY` if none are specified.
- `customer_code` is a business code protected by `UNIQUE`.
- `full_name` has no uniqueness constraint: multiple people can share the same name.
- `email` is allowed to be `NULL` in this illustrative model; email uniqueness requirements are designed per policy in later sections.

A table can have **only one `PRIMARY KEY` constraint**, though that constraint may span multiple columns. A table can have **multiple `UNIQUE` constraints**.

### 4.1. A Primary Key Can Be Composite

Suppose order lines are numbered **within each order**: line 1 of order `O101` and line 1 of order `O102` are two distinct items. A key consisting solely of `line_no` is insufficient; the key `(order_id, line_no)` is correct.

```sql
CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    placed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL
        REFERENCES orders(order_id) ON DELETE RESTRICT,
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_vnd NUMERIC(14,0) NOT NULL
        CHECK (unit_price_vnd >= 0),
    PRIMARY KEY (order_id, line_no)
);
```

`PRIMARY KEY (order_id, line_no)` guarantees:

- An order can contain multiple lines `1`, `2`, `3` in sequence.
- Two different orders can **both** have `line_no = 1`.
- Two lines **in the same order** cannot have the same `line_no`.
- Both `order_id` and `line_no` cannot be `NULL`.

In this model, `product_id` is an illustrative text code; in real systems, a foreign key to a `products` table with a compatible type is normally declared. If business rules also require **each product to appear on at most one line per order**, add `UNIQUE (order_id, product_id)`. If the same product is allowed on multiple lines due to different configurations, promotions, or batches, **do not add** that constraint.

### 4.2. An Example of Primary Key Violation

With a standalone temporary table:

```sql
CREATE TEMP TABLE pk_example (
    id INTEGER PRIMARY KEY,
    description TEXT
);

INSERT INTO pk_example (id, description)
VALUES (1, 'First row');

-- The following statement intentionally triggers unique_violation:
INSERT INTO pk_example (id, description)
VALUES (1, 'Another row with same ID');

-- The following statement intentionally triggers not_null_violation:
INSERT INTO pk_example (id, description)
VALUES (NULL, 'Missing key');
```

PostgreSQL SQLSTATE error codes are typically **`23505`** for `unique_violation` and **`23502`** for `not_null_violation`. Statements marked "intentionally triggers" should be run separately, or with `SAVEPOINT` if practicing inside a transaction.

## 5. `UNIQUE`: Uniqueness for an Attribute or Attribute Combination

`UNIQUE` ensures rows do not have the **same combination of values valid for uniqueness comparison** according to DBMS rules.

```sql
CREATE TABLE products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE,
    product_name TEXT NOT NULL,
    current_price_vnd NUMERIC(14,0) NOT NULL
        CHECK (current_price_vnd >= 0)
);
```

The internal identifier `product_id` and business code `sku` both must not duplicate, but serve different roles:

- `product_id`: primary identifier for referencing tables, can be auto-generated.
- `sku`: a business-meaningful code; if enforcing a **system-wide** uniqueness policy, protect with `UNIQUE`.

Unlike `PRIMARY KEY`, `UNIQUE` does not require every row to have a value in the column. If `sku` is mandatory information, write `sku TEXT NOT NULL UNIQUE`, rather than just `UNIQUE(sku)`.

### 5.1. Column-Level vs. Table-Level Declaration

The following two declarations express the same single-column uniqueness:

```sql
CREATE TEMP TABLE product_codes_a (
    product_id INTEGER PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE
);

CREATE TEMP TABLE product_codes_b (
    product_id INTEGER PRIMARY KEY,
    sku TEXT NOT NULL,
    CONSTRAINT uq_product_codes_b_sku UNIQUE (sku)
);
```

Using the `CONSTRAINT <name> UNIQUE (...)` form gives the constraint a readable name in error messages and migration scripts.

For multiple columns, a table-level constraint must be used:

```sql
CREATE TEMP TABLE inventory_by_warehouse (
    warehouse_id TEXT NOT NULL,
    sku TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity >= 0),
    CONSTRAINT pk_inventory_wh_sku
        PRIMARY KEY (warehouse_id, sku)
);
```

Here, the same SKU can exist across multiple warehouses, while each **warehouse + SKU** pair has only one inventory row.

## 6. Comparison Table: `PRIMARY KEY` vs. `UNIQUE`

| Criterion | `PRIMARY KEY` | `UNIQUE` |
|---|---|---|
| Primary purpose | Canonical identifier of each row | Protect one or more non-duplication rules |
| Constraints per table | At most **1** | Can have **multiple** |
| Column count | Single column or multi-column combination | Single column or multi-column combination |
| `NULL` | **Not allowed** in any component column | Usually allows `NULL`, depending on DBMS rules |
| Relationship to `FOREIGN KEY` | Common reference target | Can be a reference target if satisfying DBMS rules |
| Automatic index in PostgreSQL | Yes; unique B-tree index | Yes; unique B-tree index for the constraint |
| Selection criteria | Stable, simple key for row identification | Email, SKU, transaction ID, scoped attribute pairs |

**Core point:** Primary key is **an identification decision**, while `UNIQUE` is **a non-duplication rule decision**. Having `UNIQUE` on a column does not automatically make it the primary key; conversely, a table with a primary key may still need several other uniqueness rules.

A `UNIQUE` constraint on a nullable attribute is not always strictly equivalent to a candidate key, because a candidate key must identify every row and not rely on missing values.

## 7. `NULL`: The Most Easily Misunderstood Difference

In PostgreSQL, standard `UNIQUE` allows **multiple `NULL`s** in the same column. SQL `NULL` represents missing or unknown data, not a real identifier value to be compared for equality like ordinary strings.

```sql
CREATE TEMP TABLE customers_optional_email (
    customer_id INTEGER PRIMARY KEY,
    email TEXT UNIQUE
);

INSERT INTO customers_optional_email (customer_id, email)
VALUES
    (1, 'lan@example.test'),
    (2, NULL),
    (3, NULL);
-- Valid in PostgreSQL with standard UNIQUE.

-- The following statement is intentionally rejected:
INSERT INTO customers_optional_email (customer_id, email)
VALUES (4, 'lan@example.test');
```

Here, multiple people without emails are not treated as using **the same email**. That is usually the desired behavior.

### 7.1. `UNIQUE` Does Not Replace `NOT NULL`

If every account must have a unique email, combine them:

```sql
email TEXT NOT NULL UNIQUE
```

For optional emails, choosing `email TEXT UNIQUE` may be right, but you still need to decide whether multiple accounts **may share an email address**. Email uniqueness is a **product policy**, not a universal technical truth for all systems.

### 7.2. Composite `UNIQUE` with `NULL` Components

Suppose two columns `(country_code, external_code)` have a `UNIQUE` constraint. In PostgreSQL with default behavior, rows with the same `country_code` but `external_code IS NULL` **can still coexist**. Pairs with at least one `NULL` component are not considered duplicates under standard uniqueness checks.

```sql
CREATE TEMP TABLE external_items (
    id INTEGER PRIMARY KEY,
    country_code TEXT NOT NULL,
    external_code TEXT,
    UNIQUE (country_code, external_code)
);

INSERT INTO external_items VALUES
    (1, 'VN', NULL),
    (2, 'VN', NULL),
    (3, 'VN', 'A01');

-- The following statement is intentionally rejected:
INSERT INTO external_items VALUES
    (4, 'VN', 'A01');
```

**Do not use a composite `UNIQUE` with a nullable column and assume every pair is enforced as non-duplicate like complete values.** When designing business keys, decide how missing data must be handled.

### 7.3. `NULLS NOT DISTINCT`: Another Option in PostgreSQL

PostgreSQL **15 and later** supports treating `NULL` values as not distinct **in uniqueness checks**:

```sql
CREATE TEMP TABLE one_missing_reference (
    id INTEGER PRIMARY KEY,
    reference_code TEXT,
    CONSTRAINT uq_reference_code
        UNIQUE NULLS NOT DISTINCT (reference_code)
);

INSERT INTO one_missing_reference VALUES (1, NULL);

-- The following statement is intentionally rejected: second NULL is considered a duplicate.
INSERT INTO one_missing_reference VALUES (2, NULL);
```

This feature has **PostgreSQL-specific syntax and version requirements**; it should not be assumed as default behavior across all DBMSs.

**Many business domains do not need to forbid two rows from both missing data.** In customer management, a rule saying "only one person is allowed to have no email" is usually nonsensical. Only choose `NULLS NOT DISTINCT` when proven to be a genuine requirement.

## 8. Scoped Uniqueness: Column Combinations Form the Business Key

Suppose a platform serves multiple businesses (tenants). Each business manages its own SKUs:

| tenant_id | sku | Valid? |
|---|---|---|
| `T01` | `KEY-01` | Yes |
| `T02` | `KEY-01` | Yes — different tenant |
| `T01` | `KEY-02` | Yes |
| `T01` | `KEY-01` (added again) | No — duplicate within tenant |

For this rule, `UNIQUE(sku)` is **too strict**, because it accidentally prevents two tenants from using the same SKU. You need:

```sql
CREATE TABLE tenant_products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    sku TEXT NOT NULL,
    product_name TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_tenant_products_tenant_sku
        UNIQUE (tenant_id, sku)
);
```

Then:

```sql
INSERT INTO tenant_products(tenant_id, sku, product_name)
VALUES
    ('T01', 'KEY-01', 'Bàn phím A'),
    ('T02', 'KEY-01', 'Bàn phím B'),
    ('T01', 'KEY-02', 'Bàn phím C');

-- The following statement is intentionally rejected due to duplicate (tenant_id, sku):
INSERT INTO tenant_products(tenant_id, sku, product_name)
VALUES ('T01', 'KEY-01', 'Một bản ghi thứ hai');
```

**Uniqueness must be stated together with its scope.** "SKU is unique" is not precise enough; "SKU is unique within each tenant" translates directly into `UNIQUE (tenant_id, sku)`.

### 8.1. Other Scopes: Sublists, Time Periods, and External Sources

Similar examples:

- `UNIQUE(order_id, line_no)`: line number unique **within an order**.
- `UNIQUE(warehouse_id, sku)`: SKU unique **within a warehouse**.
- `UNIQUE(provider, provider_transaction_id)`: transaction ID unique **within each payment gateway**, if the provider only guarantees uniqueness within its own scope.
- `UNIQUE(tenant_id, external_customer_code)`: customer code issued by the business, unique **within the tenant**.

For time-based data, a rule like "each code is unique within a year" can use `UNIQUE(tenant_id, fiscal_year, code)` if that matches the business definition. If the rule is **validity intervals must not overlap**, regular `UNIQUE` is **not enough**; an appropriate model and exclusion mechanism for time-range conflicts are needed.

### 8.2. Preventing Cross-Tenant Link Errors

The unique pair `(tenant_id, sku)` supports tenant-scoped lookups, but does not automatically ensure every related table checks the same tenant. In multi-tenant systems, appropriate **foreign keys and queries** must be designed; a globally unique `product_id` alone does not replace tenant authorization checks.

One option is maintaining an additional `UNIQUE(tenant_id, product_id)` constraint on the products table so child tables can define a composite foreign key containing `tenant_id`, if that serves cross-tenant reference prevention. The choice must stay consistent with the foreign key diagram and access policies.

## 9. Conditional Uniqueness: Active Records and Soft Delete

Some rules apply only to a **subset** of records. For instance, archived products may retain historical SKUs, while the store only requires **no duplicate SKUs among active products**.

Using `UNIQUE (tenant_id, sku)` across all history would forbid recreating a product with the same SKU after archiving the old record. In PostgreSQL, a **unique partial index** can be used.

Another table example, independent of `tenant_products` in section 8:

```sql
CREATE TABLE tenant_products_history (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    sku TEXT NOT NULL,
    product_name TEXT NOT NULL,
    archived_at TIMESTAMPTZ
);

CREATE UNIQUE INDEX uq_active_tenant_sku
ON tenant_products_history (tenant_id, sku)
WHERE archived_at IS NULL;
```

Meaning:

- Two **unarchived** products within the same tenant cannot share the same SKU.
- Records with `archived_at IS NOT NULL` do not participate in this partial index, so historical data can contain duplicate codes.
- To "reactivate" a record, you must check whether an active product already uses that code. Setting `archived_at` back to `NULL` can also trigger a uniqueness error.

```sql
INSERT INTO tenant_products_history
    (tenant_id, sku, product_name, archived_at)
VALUES
    ('T01', 'MOU-01', 'Chuột đời cũ', '2026-12-01 00:00:00+07'),
    ('T01', 'MOU-01', 'Chuột đời mới', NULL);

-- The following statement is intentionally rejected because an active record exists:
INSERT INTO tenant_products_history
    (tenant_id, sku, product_name, archived_at)
VALUES ('T01', 'MOU-01', 'Chuột trùng active', NULL);
```

**Distinction:** `UNIQUE` declared inside a table is a **constraint**; `CREATE UNIQUE INDEX ... WHERE ...` is a **conditional unique index** in PostgreSQL, not a table-level `UNIQUE` constraint in DDL syntax. A partial index cannot arbitrarily serve as a foreign key target; a foreign key needs a target meeting DBMS uniqueness requirements.

Soft delete does not eliminate retention and historical consistency obligations. If a code has ever been recorded on an order, reference it via the **immutable product ID**, not solely by an SKU that might be reused.

## 10. Text Uniqueness: Case, Whitespace, and Normalization

The system receives two emails:

- `Lan@Example.test`
- `lan@example.test`

If application policy treats them as the same address for uniqueness checks, a plain `UNIQUE(email)` on `TEXT` may **fail to express the requirement**. PostgreSQL by default typically treats strings differing in letter case as distinct values in many configurations.

A design aligned with **the matching rule chosen by the application**:

```sql
CREATE TABLE customer_contacts (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email TEXT,
    CHECK (
        email IS NULL
        OR (
            char_length(btrim(email)) > 0
            AND email = btrim(email)
        )
    )
);

CREATE UNIQUE INDEX uq_customer_contacts_email_ci
ON customer_contacts (lower(email))
WHERE email IS NOT NULL;
```

Under this rule, if `Lan@Example.test` already exists, `lan@example.test` cannot be added to another row because `lower(email)` collides. The `CHECK` prevents whitespace-only emails and forbids leading/trailing spaces per the illustrative policy.

**This is a simplified policy, not a complete email validator.** The domain part of an email is case-insensitive per DNS standards, whereas the local-part has specific technical rules; in practice many applications choose case-insensitive matching for user experience. Policies regarding Unicode, accents, normalization, and email provider rules must be agreed upon before applying to real data.

### 10.1. Do Not Force All Text into One Form

- SKU codes might distinguish `ab-01` and `AB-01` if the business unit defines them as different.
- Emails may apply their own matching policy.
- Phone numbers need canonical international formatting via an appropriate library if used as a key, though one phone number can be shared by multiple people.
- Customer names **should not be unique**; many real people share the same full name.

An expression index like `lower(email)` can protect a non-duplication rule without storing a separate column. However, for multi-DBMS systems or complex matching rules, consider maintaining a **canonical value** field consistently across the application and database.

### 10.2. Does Collation Affect Uniqueness?

Yes. String comparison mechanisms and collations can alter the criteria for when two strings are considered equivalent in certain index/constraint types. Do not assume identical DDL yields identical results across databases, versions, or collation configurations. When upgrading/updating collations, re-test comparison outcomes and reindex as needed.

## 11. How Do Primary Keys, Unique Constraints, and Foreign Keys Work Together?

`PRIMARY KEY` and `UNIQUE` protect records **in the target table**; `FOREIGN KEY` protects **references from other tables to target records**.

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : "places"
    ORDERS ||--|{ ORDER_ITEMS : "contains"
    PRODUCTS ||--o{ ORDER_ITEMS : "appears_in"
    ORDERS ||--o{ PAYMENTS : "has_attempts"

    CUSTOMERS {
      bigint customer_id PK
      text customer_code UK
      text full_name
    }
    ORDERS {
      bigint order_id PK
      bigint customer_id FK
    }
    PRODUCTS {
      bigint product_id PK
      text sku UK
    }
    ORDER_ITEMS {
      bigint order_id PK,FK
      int line_no PK
      bigint product_id FK
    }
    PAYMENTS {
      bigint payment_id PK
      bigint order_id FK
      text request_key UK
    }
```

The diagram shows an illustrative structure. The rule "an order has at least one order line" is a **business rule** requiring additional controls; `FOREIGN KEY` and `PRIMARY KEY` individually do not force every order to have at least one line.

### 11.1. Foreign Keys Do Not Automatically Make Child Columns Unique

```sql
CREATE TABLE order_notes (
    note_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    note_text TEXT NOT NULL
);
```

One order can have **multiple** `order_notes` because `order_id` in the child table **does not have `UNIQUE`**. `FOREIGN KEY` only checks that each `order_id` points to an existing order.

If you want each order to have **at most one** supplementary info record:

```sql
CREATE TABLE order_receipt_details (
    order_id BIGINT PRIMARY KEY REFERENCES orders(order_id),
    recipient_name TEXT NOT NULL,
    recipient_address TEXT NOT NULL
);
```

`order_id` is both the foreign key and the primary key of the child table, giving a **0 or 1 child record per order** relationship. To force every order to have a child record, add the corresponding workflow and enforcement mechanisms; a one-way constraint on the child table alone cannot achieve that.

### 11.2. Can a Foreign Key Reference a `UNIQUE` Constraint?

Yes, if the target column set is protected under conditions allowed by the DBMS. In PostgreSQL, an FK target must be a primary key, a **non-deferrable** unique constraint, or the columns of a **non-partial** unique index meeting requirements.

For example, if `products.sku TEXT NOT NULL UNIQUE` is a stable code, a child table could reference `products(sku)`. However, referencing by `product_id` is generally more durable when SKUs are allowed to change or be reused.

**Foreign keys and uniqueness do not replace each other:** to block duplicate IDs, use PK/UNIQUE on the owning table; to block references to nonexistent data, use FK on the child table.

## 12. Concurrent Writes: Pre-Checks in the Application Can Still Duplicate

Suppose two requests to register the same customer code `C009` arrive nearly simultaneously.

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as Database

    A->>DB: SELECT does customer_code C009 exist?
    DB-->>A: Not yet
    B->>DB: SELECT does customer_code C009 exist?
    DB-->>B: Not yet
    A->>DB: INSERT C009
    DB-->>A: Success
    B->>DB: INSERT C009
    DB-->>B: unique_violation 23505
```

If the database **lacks** `UNIQUE(customer_code)`, both `INSERT` calls can succeed and create duplicates. With `UNIQUE`, the DBMS resolves the conflict at write time; one request succeeds, and the other must handle the error or upsert flow per design.

The pattern "`SELECT` first, then `INSERT` if absent" **can still be helpful for early user feedback**, but **is not the final, sole line of defense**. A pre-check cannot guarantee no other transaction inserts data between the two steps.

### 12.1. The Application Needs Error Classification

For example, when registering a customer code:

1. Validate format and value domain before sending to the DB.
2. Send a parameterized `INSERT` statement.
3. If successful, use the identifier returned by the DB.
4. If the DB returns `23505`, identify **which constraint** was violated to give an appropriate message ("customer code already exists" or "email already in use").
5. Avoid infinite automatic retries on an insert that clearly violates a constraint; only retry when business logic or transient errors permit.

Distinguish genuine duplicate-data errors from network errors where the client **does not know whether the previous attempt succeeded**. For operations requiring resubmission protection, use an **idempotency key** with a clear scope and lifetime.

### 12.2. `ON CONFLICT` for Idempotent Writes

PostgreSQL supports `INSERT ... ON CONFLICT`. Example of a request creating a customer with code `C009`:

```sql
INSERT INTO customers (customer_code, full_name, email)
VALUES ('C009', 'Nguyễn Lan', 'lan9@example.test')
ON CONFLICT (customer_code) DO NOTHING
RETURNING customer_id;
```

If `customer_code` does not yet exist, the statement returns the new row's ID. If the code already exists, `DO NOTHING` creates no record and **`RETURNING` returns no rows**. The application must distinguish the two outcomes.

**Do not assume "key conflict means semantically identical success":** if the older command recorded customer A and the new command tries to record customer B with the same code, ignoring the conflict hides a data error. For payment idempotency keys, verify the original request payload and the retried request share the same intent before returning the prior result.

### 12.3. Upserts Must Preserve Business Rules

`DO UPDATE` can be used when you want to update an existing record:

```sql
INSERT INTO products (sku, product_name, current_price_vnd)
VALUES ('MOU-01', 'Chuột không dây', 250000)
ON CONFLICT (sku) DO UPDATE
SET product_name = EXCLUDED.product_name,
    current_price_vnd = EXCLUDED.current_price_vnd
RETURNING product_id, sku, current_price_vnd;
```

This option is appropriate **only if** the business defines "receiving the same SKU updates that product". It is not suitable for arbitrarily altering locked-in prices on purchased orders or overwriting another tenant's data. `ON CONFLICT` relies on a matching index/constraint; deferrable `UNIQUE` constraints or partial indexes have specific rules and limitations to check in the DBMS documentation.

## 13. Payments: Protecting Two Different Kinds of Uniqueness

Payment systems typically need to distinguish:

- **System-generated request key** to prevent duplicate processing on client retries.
- **Provider-issued transaction ID** for callback reconciliation, which might not yet exist while the request is `pending`.

A minimal schema:

```sql
CREATE TABLE payments (
    payment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    provider TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    provider_transaction_id TEXT,
    amount_vnd NUMERIC(14,0) NOT NULL CHECK (amount_vnd > 0),
    status TEXT NOT NULL
        CHECK (status IN ('pending', 'succeeded', 'failed')),
    CONSTRAINT uq_payments_provider_request
        UNIQUE (provider, idempotency_key),
    CONSTRAINT uq_payments_provider_tx
        UNIQUE (provider, provider_transaction_id)
);
```

Explanation:

- `payment_id`: PK for the payment attempt record.
- `(provider, idempotency_key)`: business key preventing **two attempts** from the same request within the example's provider scope.
- `(provider, provider_transaction_id)`: prevents reusing one provider transaction ID across two records, **when the ID has a value**.
- `provider_transaction_id` can be `NULL` while pending; with standard `UNIQUE`, PostgreSQL allows multiple pending records without a provider ID yet.

**This does not mean** declaring two `UNIQUE` constraints alone suffices to prevent double charging. The system still needs callback signature verification, transaction state checks, amount validation, order ID verification, atomic updates, preventing two successful payments, and provider reconciliation. `UNIQUE` is an identity protection layer, not a replacement for the payment workflow.

### 13.1. Can the Same Transaction ID Repeat Across Two Gateways?

If two gateways `GW_A` and `GW_B` can independently issue the same code string `TX001`, the pair `(provider, provider_transaction_id)` is the right scope.

If a provider **guarantees globally unique transaction IDs** and business rules follow that exact commitment, `UNIQUE(provider_transaction_id)` may be a stronger rule. Always use the **data source's contract** as the standard, rather than guessing a scope at random.

## 14. Unique Constraints and Indexes: Related but Different Goals

In PostgreSQL, declaring `PRIMARY KEY` or `UNIQUE` automatically causes the DBMS to create a **unique B-tree index** to enforce the constraint.

```sql
CREATE TABLE simple_devices (
    device_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    serial_number TEXT NOT NULL UNIQUE,
    model TEXT NOT NULL
);
```

This table already has indexes backing the PK and `UNIQUE(serial_number)`, so there is no need to add an identical `CREATE INDEX ON simple_devices(serial_number)` just for `=` lookups. Redundant indexes consume storage and increase write overhead.

### 14.1. Regular `CREATE INDEX` Does Not Prevent Duplicates

```sql
CREATE INDEX idx_simple_devices_model
ON simple_devices (model);
```

A regular index can make queries by `model` faster, but **allows multiple rows with the same model**. To forbid duplicates, an appropriate **unique constraint / unique index** is required.

Similarly:

```sql
SELECT DISTINCT model FROM simple_devices;
```

`DISTINCT` only eliminates duplicates **in the query output**; it does not alter stored data and does not prevent future duplicate inserts. This is the difference between **querying distinct results** and **enforcing a uniqueness data invariant**.

### 14.2. Primary Key Does Not Mean "First Column Needing an Index"

Choose `PRIMARY KEY` based on **stable row identification**, not solely because the column frequently appears in `WHERE`. Lookup indexes can be added separately for many other filters.

With a composite key `(order_id, line_no)`, column order affects how the DBMS can use the index for queries; `(order_id, line_no)` fits when lines are commonly read per order. However, **uniqueness correctness** of the two-column set does not depend on declaration order: both orders block duplicate combinations, while query optimization capabilities may differ.

## 15. Adding `UNIQUE` to a Table with Existing Data

Data from an earlier phase may already contain duplicates because the system lacked constraints or old applications allowed bad writes. Before adding it, you must **inspect and define remediation rules**, not delete data arbitrarily.

### 15.1. Finding Existing Duplicate Values

Suppose `legacy_products` already exists and has `sku`:

```sql
SELECT sku, COUNT(*) AS occurrences
FROM legacy_products
WHERE sku IS NOT NULL
GROUP BY sku
HAVING COUNT(*) > 1
ORDER BY occurrences DESC, sku;
```

This query finds duplicate codes using the database's exact grouping semantics. If the business rule is **case-insensitive**, check using the same normalized expression the future constraint will use:

```sql
SELECT lower(btrim(sku)) AS normalized_sku,
       COUNT(*) AS occurrences
FROM legacy_products
WHERE sku IS NOT NULL
GROUP BY lower(btrim(sku))
HAVING COUNT(*) > 1
ORDER BY occurrences DESC;
```

**Do not automatically decide which row to delete** merely because they share a code. One row might hold historical orders, one might be an inactive record, or the uniqueness scope might need to be per-tenant. Determine the canonical identifier, foreign key relationships, and merge rules before making changes.

### 15.2. High-Level Rollout Process

1. **Define the invariant:** which columns, which scope, whether `NULL` is allowed, case sensitivity, and whether it applies to active records or all history.
2. **Audit current data:** detect duplicates, blanks, normalization variants, and child-table dependencies.
3. **Plan remediation:** fix the duplicate-producing source, resolve duplicate records with business owners, and keep logs and necessary mappings.
4. **Deploy constraint/index:** choose an index creation strategy and acceptable disruption level based on table size, operational privileges, and DB version.
5. **Assess impact:** the application must handle `23505`, and deployment teams must verify queries, concurrent writes, and post-change monitoring.

Example DDL on a **cleaned table**:

```sql
ALTER TABLE legacy_products
ADD CONSTRAINT uq_legacy_products_sku UNIQUE (sku);
```

**Adding a constraint can fail if duplicates remain or if resource locks are blocked.** On large PostgreSQL tables, you may need to create a unique index `CONCURRENTLY` and then attach the constraint using an appropriate strategy, though this approach has limitations (e.g., `CREATE INDEX CONCURRENTLY` cannot run inside a transaction block) and requires handling failed index builds. This is planned migration work, not a command to run casually on production.

## 16. Can `UNIQUE` Express Every "No Duplicates" Rule?

No. The following cases require different models or additional mechanisms:

| Rule | Why Standard `UNIQUE` Is Not Enough | Design Approach |
|---|---|---|
| No two orders can share `order_id` | Sufficient with `PRIMARY KEY` | Unique, non-`NULL` identifier |
| A SKU cannot duplicate **within a tenant** | `UNIQUE(sku)` has the wrong scope | `UNIQUE(tenant_id, sku)` |
| Only **active** records must not duplicate | Table-wide `UNIQUE` is too strict | Unique partial index (if supported by DBMS) |
| Emails compared case-insensitively | `UNIQUE(email)` may use wrong comparison | Expression/normalized index |
| Room booking intervals must not overlap | Two distinct intervals can still intersect | Exclusion constraint for intervals or appropriate transactional logic |
| An order must have at least one line item | Unrelated to uniqueness of a value | Transaction, workflow, or advanced constraints |
| Total successful payments do not exceed order total | Involves multiple records and aggregation | Transaction, locking/business reconciliation |
| Retrying callback does not update balance twice | A single unique key does not protect the full transition | Idempotency + callback verification + atomic update |

**Lesson:** `UNIQUE` is powerful when the rule is **two rows cannot share the same value/tuple within a defined scope**. It cannot replace all cross-table constraints, aggregate constraints, and temporal rules.

## 17. What About Non-Relational Databases?

The `DATABASE_FUNDAMENTALS` module also examines non-relational models. "No duplicates" is still needed, but **constraint capabilities and enforcement scope** vary across systems:

- Document databases may have a unique `_id` and unique indexes on document fields, but rules for missing data, nested fields, and sharding require consulting the specific engine's documentation.
- Key-value stores may use a unique key as the record identifier, without necessarily supporting `UNIQUE` constraints across other attributes.
- Caches or search indexes may use document IDs to overwrite/deduplicate in certain operations, but do not inherently guarantee transactional business rules of the system of record.
- If data is replicated or partitioned, you must know **the point of uniqueness enforcement and transaction scope** for each system; a mere "read to check if it exists" does not prevent concurrent duplicate writes.

DBMS selection must consider **query language, data model, consistency level, constraints, indexing, and operational mechanisms**. Never assume `UNIQUE` behaves identically across products simply because the feature name looks similar.

## 18. Self-Study Exercises with Answers

### Exercise 1 — Should Customer Name Be `UNIQUE`?

Two customers are both named "Nguyễn Văn An". Should we write `full_name TEXT UNIQUE` to "keep data clean"?

**Answer:** No. Names are not unique identifiers in business domains. Use `customer_id` as the PK; names can repeat and change.

### Exercise 2 — Primary Key and Business Code

A `products` table has a system-generated `product_id BIGINT` and a `sku TEXT` that must be unique across the whole store. Choose the constraints.

**Answer:**

```sql
product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
sku TEXT NOT NULL UNIQUE
```

`product_id` is the primary identifier; `sku` is an independent non-duplication rule.

### Exercise 3 — Order Line Composite Key

There are two orders `101` and `102`, each with line `1`. You need to prevent two lines with the same number in one order while still allowing both orders to have line 1. Which key do you use?

**Answer:** `PRIMARY KEY (order_id, line_no)` or a surrogate key plus `UNIQUE (order_id, line_no)` if the design has a specific reason.

### Exercise 4 — `UNIQUE` and `NULL`

With `email TEXT UNIQUE` in PostgreSQL (default configuration), are two different rows with `email = NULL` valid?

**Answer:** Yes. Standard `UNIQUE` allows multiple `NULL`s. If every row must have an email, add `NOT NULL`; if a different `NULL` policy is needed, design explicitly.

### Exercise 5 — Per-Tenant Uniqueness

Tenant A and Tenant B both have SKU `PEN-01`. Which constraint allows both while forbidding duplicates within each tenant?

**Answer:** `UNIQUE (tenant_id, sku)` with participating columns set to `NOT NULL` per corresponding rules.

### Exercise 6 — Does a Foreign Key Force Only One Child Record?

The `order_notes` table has `order_id REFERENCES orders(order_id)`. Can one order have three notes?

**Answer:** Yes, unless there is a unique constraint on `order_notes.order_id`. The FK only guarantees each note references an existing order.

### Exercise 7 — Soft Delete

An archived product and an active product share the same SKU within the same tenant. If the rule only forbids duplicates **among active products**, is `UNIQUE(tenant_id, sku)` suitable?

**Answer:** Too strict. In PostgreSQL, a unique partial index on `archived_at IS NULL` can be used; simultaneously reference history by stable ID.

### Exercise 8 — Concurrent Writes

Two requests both check that code `C009` does not yet exist, then both run `INSERT`. Why is the pre-check `SELECT` insufficient?

**Answer:** Because of a race condition: both can read the same state before either writes. A database-level `UNIQUE(customer_code)` constraint protects the write outcome; one request will receive an error/conflict handling.

### Exercise 9 — Email and Letter Case

The application treats `Lan@Example.test` and `lan@example.test` as equivalent. Is `UNIQUE(email)` on default `TEXT` guaranteed to satisfy this?

**Answer:** No. A comparison policy and an expression index or normalized value are required, such as `CREATE UNIQUE INDEX ... ON ... (lower(email))` with appropriate conditions.

### Exercise 10 — Does `DISTINCT` Fix Duplicate Data?

The query `SELECT DISTINCT sku FROM products` returns no duplicate SKUs. Does that prove the table has no two rows with the same SKU?

**Answer:** No. `DISTINCT` only deduplicates query output; the table can still contain multiple rows with the same SKU. `UNIQUE`/unique index with the right scope is needed to protect the data.

### Exercise 11 — Payment Transaction IDs

Gateway A and Gateway B both have transaction ID `TX-001`, but each gateway guarantees unique IDs within its own scope. How should this be constrained?

**Answer:** `UNIQUE(provider, provider_transaction_id)`, while also considering allowing `NULL` before the provider issues an ID and separate idempotency rules.

### Exercise 12 — Auditing Legacy Data

Before adding `UNIQUE(sku)` to a historical table, what should you do?

**Answer:** Confirm the exact scope and historical rules, run a `GROUP BY sku HAVING COUNT(*) > 1` query (or corresponding normalized form), check FK relationships, resolve duplicates per business decisions, and plan the migration.

## 19. Decision Checklist for Keys and Unique Constraints

Before creating `PRIMARY KEY` or `UNIQUE`, answer:

1. **What entity needs identification?** Will this ID remain stable across changes to name, email, SKU, or status?
2. **What are the candidate keys?** Which columns/combinations are truly unique under long-term rules, not just sample data?
3. **Is the primary key mandatory and non-`NULL`?** Does each table have exactly one primary key choice?
4. **What is the scope of the uniqueness rule?** Entire table, tenant, warehouse, order, provider, or time period?
5. **Which combination identifies a row?** For example, `(order_id, line_no)` or `(tenant_id, sku)`.
6. **Is `NULL` allowed?** If allowed, how should rows with missing values be treated?
7. **What are the text comparison rules?** How are case sensitivity, whitespace, accents, and Unicode normalization handled?
8. **Does it apply to all records or only active ones?** Are there soft deletes or reusable historical codes?
9. **Which tables will reference the key?** Have appropriate PK/FK/unique targets been chosen to preserve referential integrity?
10. **How does the system handle concurrent writes?** Does it rely on database constraints, classify `23505`, and handle idempotency?
11. **Does legacy data have duplicates?** Has profiling, normalization planning, relationship handling, and migration been prepared?
12. **Are additional indexes needed?** Which indexes did the constraints already create, and what are the actual query and write costs?

## 20. Core Takeaways

**`PRIMARY KEY`** selects the canonical identifier of a row: unique, non-`NULL`, one constraint per table, and optionally composite. **`UNIQUE`** enforces other uniqueness rules across **one column or a combination of columns**, with multiple constraints allowed per table; `NULL` handling must be determined by the specific DBMS and requirements.

These two tools only produce correct results when the uniqueness scope is stated clearly: `customer_id` unique table-wide, `(order_id, line_no)` unique per order, `(tenant_id, sku)` unique per business, `(provider, transaction_id)` unique per payment gateway. For archived records, normalized strings, or more complex rules, **conditional unique indexes, expression indexes, and additional business logic** may be required.

In **DATABASE_FUNDAMENTALS**, understanding `PRIMARY KEY` and `UNIQUE` is the foundational step for designing **foreign keys, data normalization, SQL queries, duplicate-safe transactions, indexes, and reliable integration flows**. Proper constraints act as a contract enforced by the database across every valid write path, allowing other components to rely on consistent data.
