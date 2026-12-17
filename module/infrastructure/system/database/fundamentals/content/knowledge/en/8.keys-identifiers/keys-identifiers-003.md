# Natural Keys and Surrogate Keys: Selection Criteria

When building a sales database, a product might have an item code **SKU-101**, a customer might have an email address **an@example.test**, and an order might have a display code **DH-2026-0001**. These values can help users find the right record. Should we use them directly as the **primary key**, or should we create internal IDs such as `product_id = 501`, `customer_id = 1001`, or `order_id = 9001`?

This is a choice between two common identification approaches in the **relational model**:

- **Natural key:** one or more attributes that carry meaning in the business domain and are already used to identify objects, such as a country's ISO code, a company-managed product code, or a facility-code and location-code pair.
- **Surrogate key:** an identifying attribute created for record management that carries no direct business meaning, such as an auto-generated `BIGINT` or a UUID.

No single choice fits every table. To decide, you must examine **uniqueness, stability, scope, length, change risk, and how data is linked**. This lesson belongs to the **Keys and Identifiers** chapter of the **DATABASE_FUNDAMENTALS** course; the principles here support table design, foreign keys, integrity constraints, normalization, SQL, and data operations in relational systems or when integrating with non-relational systems.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish natural keys and surrogate keys from **superkeys**, **candidate keys**, **primary keys**, **alternate keys**, and **foreign keys**.
2. Evaluate a potential key against criteria: **uniqueness, minimality, non-NULL, stability, scope of validity, size, and lifecycle management**.
3. Explain the benefits and drawbacks of natural keys, surrogate keys, and composite keys.
4. Design a schema using a surrogate key **while simultaneously** preserving uniqueness constraints on business codes.
5. Recognize practical issues: mutable emails, per-tenant duplicate codes, code reuse, auto-increment IDs, UUIDs, importing from external systems, and keeping history.
6. Explain how key choices impact JOINs, foreign keys, indexes, migrations, and data integrity.

## 2. Review: Keys in the Relational Model

Suppose we have the schema:

~~~text
SAN_PHAM(
    ProductId,
    SKU,
    TenSanPham,
    GiaBan
)
~~~

And the data:

| ProductId | SKU | TenSanPham | GiaBan |
|---:|---|---|---:|
| 501 | KB-001 | Bàn phím cơ | 850000 |
| 502 | MS-002 | Chuột không dây | 320000 |
| 503 | HD-003 | Ổ cứng SSD | 1500000 |

Assume both `ProductId` and `SKU` are **non-NULL, unique, and enforced by constraints**.

| Term | Meaning | Illustration |
|---|---|---|
| **Superkey** | An attribute set that uniquely identifies a tuple; may contain redundant attributes. | `{ProductId, TenSanPham}` is a superkey if `ProductId` is already unique. |
| **Candidate key** | A **minimal** superkey: no attribute can be dropped while still guaranteeing uniqueness. | `{ProductId}` or `{SKU}`. |
| **Primary key** | The candidate key chosen as the main identifier of the table. | Choosing `ProductId` as the primary key. |
| **Alternate key** | A candidate key not chosen as the primary key; still requires uniqueness protection. | `SKU`, typically implemented with `UNIQUE NOT NULL`. |
| **Foreign key** | An attribute or group of attributes in a table referencing an eligible key in another table. | `CHI_TIET_DON.ProductId` references `SAN_PHAM.ProductId`. |
| **Composite key** | A key consisting of two or more attributes. | `(MaDon, SoDong)` for an order detail line. |

**Natural/surrogate** refers to the **origin and meaning of the identifier value**. **Primary/candidate/foreign** refers to **roles and constraints** in the schema. These two classifications are not mutually exclusive: a natural key can be a primary key or an alternate key; a surrogate key can be a primary key referenced by many foreign keys.

In the theoretical relational model, candidate keys must uniquely identify tuples and do not accept missing values. In SQL, simply declaring `UNIQUE` on a nullable column is **not necessarily** sufficient to represent a candidate key in the strict sense, because many DBMSs allow multiple NULLs within a UNIQUE constraint. You should declare `NOT NULL` on mandatory key attributes.

## 3. Natural Keys

### 3.1. Definition and Examples

A **natural key** consists of one or more values that already carry meaning for identifying an object in the business domain, rather than being created solely to identify a row in the database.

Some **conditional** examples:

| Entity | Natural Key Candidate | Conditions to Actually Use as a Key |
|---|---|---|
| Country in a catalog following a defined ISO standard | Two-letter country code | Code is unique within the standard version used, with a process for handling code changes. |
| Warehouse belonging to an enterprise | `warehouse_code` | Enterprise issues unique codes, does not improperly reuse them, and manages changes. |
| Product in a catalog | `sku` | SKU does not duplicate within the **catalog scope**; SKU change rules are defined. |
| Course offering in an academic term | `(term_id, course_code, section_no)` | The triple identifies exactly one class section offered in that term. |
| Employee under an internal coding scheme | `employee_code` | Code is issued under a stable policy and not reassigned to someone else. |

Do not treat **email addresses, phone numbers, full names, addresses, tax IDs, or national ID numbers** as "guaranteed right" natural keys just because they are commonly used to look people up. They can **change, be missing, be mistyped, collide within a scope, be recycled, or be subject to personal data regulations**. In particular, full names cannot distinguish individuals.

A natural key can consist of **multiple attributes**. For example, `(tenant_id, sku)` can be unique even when `sku` alone is not unique across the whole system.

### 3.2. Advantages

- **Business-readable:** business teams can cross-reference records using the exact codes they already work with.
- **Preserves inherent uniqueness rules:** a unit has only one recognized product code within a given scope.
- **Reduces reliance on technical IDs:** partners or data-entry sources already have standard codes without needing to look up internal IDs first.
- **Can simplify queries:** small lookup tables with short, stable codes can use the business code directly as the primary key.
- **Supports reconciliation and data import:** meaningful codes make it easier to detect duplicate data from external sources.

These benefits only hold when the key actually has a **clear uniqueness rule and lifecycle**.

### 3.3. Limitations

**Business keys can change.** For instance, an organization might overhaul its SKU scheme; if SKU is the primary key and detail tables store SKU as a foreign key, changing codes may require updating vast numbers of related rows or using `ON UPDATE CASCADE`. In large databases, this introduces heavy write, locking, and integration complexity.

**A key may only be unique within one context.** Code `NV001` at two branches might belong to two different employees. A single code column is insufficient as a key when scopes differ.

**Business meaning can evolve.** Legacy code formats may be retired, identifiers may be revoked or reused, or a business may merge two systems with overlapping codes.

**Some keys are long, sensitive, or hard to normalize.** Emails require case-comparison rules matching system policy; ID document numbers carry security risks and should not be exposed across many relations and APIs.

> **Note:** A natural key can be chosen as the primary key when it is stable, short, and scoped uniquely. However, **having business value** does not mean **immutable** or **reliable enough for permanent identification**.

## 4. Surrogate Keys

### 4.1. Definition and Examples

A **surrogate key** is an identifying value created and managed for the purpose of identifying a record. It does not need to express the object's name, price, email, or status.

Example:

~~~text
SAN_PHAM(
    ProductId = 501,     -- Technical ID
    SKU       = KB-001,  -- Business code
    Ten       = Bàn phím cơ
)
~~~

Here, `ProductId` is a surrogate key, while `SKU` is a natural key candidate if it satisfies uniqueness and non-NULL rules. The schema can select `ProductId` as the primary key and place `UNIQUE(SKU)` to prevent creating two products with the same SKU.

Common ways to generate surrogate keys:

| Mechanism | Illustration | Considerations |
|---|---|---|
| **Auto-generated integer** | `BIGINT GENERATED ... AS IDENTITY` (PostgreSQL), `AUTO_INCREMENT` (MySQL) | Compact and easy to index, but number generation must be managed when integrating data from multiple systems. |
| **UUID** | 128-bit identifier value | Can be generated across multiple components with very low collision probability; larger than integers and ordering properties depend on the UUID version. |
| **Structured distributed ID** | ID combining timestamp, node, and counter via a custom algorithm | Requires issuance rules, clock management, node IDs, collision prevention, and system compatibility. |
| **ID from a central ID service** | Service issuing `customer_id` | Supports coordination but adds an operational dependency; fallback behavior when unavailable must be defined. |

Generating an ID **does not by itself prove uniqueness**. Final enforcement in a relational table is typically handled by `PRIMARY KEY` or `UNIQUE`; distributed environments need mechanisms to avoid or detect collisions across sources.

### 4.2. Advantages

- **Less affected when business attributes change:** changing an email, name, SKU, or partner code does not force changes to `customer_id` or `product_id`.
- **Stable references:** child tables can use a short, uniform ID.
- **Decouples internal identity from external contracts:** a partner's code can change while the internal record keeps the same ID.
- **Convenient for merging and correcting data:** multiple business codes, legacy codes, or vendor-specific codes can be stored for the same entity.
- **Avoids propagating sensitive data into foreign keys:** personal identifiers do not need to be copied into many tables just to join data.

### 4.3. Limitations

**No business meaning.** When users see `product_id = 501`, they do not immediately know what product it is; looking it up by SKU or customer code requires storing and indexing those values too.

**Does not prevent duplicate business records.** With only a `customer_id` primary key, two rows containing the same `customer_code` can still exist. Appropriate `UNIQUE` constraints or duplicate-detection rules must be added.

**An ID only has its designed uniqueness scope.** Two separate databases can both issue `customer_id = 101`. When importing or merging data, IDs must be distinguished by source and mapped to target IDs.

**Key generation time, storage size, and distribution can affect performance.** Random UUIDs have different distribution characteristics than sequential IDs; evaluate according to the DBMS, index type, write load, and access patterns. Avoid concluding that one type is always faster in every scenario.

> **Key takeaway:** A surrogate key provides **stable technical identification**, but it **does not replace** uniqueness, validity, and integrity rules for business codes.

## 5. Comparison Table and Selection Criteria

| Criterion | Natural Key | Surrogate Key |
|---|---|---|
| **Origin** | Already meaningful in the business domain. | Created solely to identify records. |
| **Uniqueness** | Depends on business rules, scope, and source quality. | Depends on the generation mechanism and system constraints. |
| **Stability** | Can change when business policies or attributes change. | Can remain constant across business changes if managed properly. |
| **Length** | Can be short or long, single-column or multi-column. | Usually fixed-size, such as `BIGINT` or `UUID`. |
| **Value to users** | Easy to recognize or reconcile. | Usually requires an extra lookup to understand meaning. |
| **As a foreign key** | May require reference updates when codes change. | References remain stable even if business codes change. |
| **External integration** | Convenient when systems share the same codes and contracts. | Requires mapping internal ID ↔ external source code. |
| **Business duplicate prevention** | More natural if it is truly a candidate key and protected. | Must add `UNIQUE` or business deduplication rules. |

### 5.1. Questions to Ask Before Choosing

**1. Is the value truly unique?** Check across the entire **scope** requiring identification: whole system, one tenant, one organization, one time period, or one data source.

**2. Does the value always exist?** If a customer might not yet have an email or ID document, that attribute is unsuitable as a mandatory primary key for every customer.

**3. Is the value stable across its lifecycle?** Can the code be renamed, reissued, reused, or corrected when data-entry mistakes are found?

**4. Is the key compact and easy to reference?** Long or multi-column keys force many child tables to duplicate them, creating larger indexes and more complex JOIN conditions.

**5. Are there security or privacy risks?** Avoid using emails, national IDs, or phone numbers as primary keys across many tables when better options exist.

**6. Are there multiple sources and migration needs?** Internal IDs from different sources can collide; business keys can also be missing, duplicated, or normalized differently.

**7. Is there a need to track an object's history across multiple codes?** If a product changes its SKU while remaining the same product, keeping a stable `product_id` and storing SKU history can be advantageous.

**8. What are the performance and operational requirements?** Evaluate index size, foreign key count, write load, ID generation, contention, and JOIN needs on actual data.

### 5.2. Practical Selection Flowchart

~~~mermaid
flowchart TD
    A["Need to identify an entity"] --> B{"Is there a business code<br/>truly unique and non-NULL?"}
    B -->|No| S["Prefer a surrogate key<br/>and design deduplication rules"]
    B -->|Yes| C{"Stable over lifecycle,<br/>clear scope, low sensitivity?"}
    C -->|No| S
    C -->|Yes| D{"Compact, few columns,<br/>suitable for referencing?"}
    D -->|Yes| N["Can use natural key<br/>as PRIMARY KEY"]
    D -->|No| S
    N --> U["Check constraints and<br/>code-change scenarios"]
    S --> V["Still enforce UNIQUE<br/>on business codes"]
~~~

The diagram above is a **decision guide**, not a mandatory algorithm. Many tables choose a **surrogate key as PRIMARY KEY** and **business keys as UNIQUE**. For small lookup tables or junction tables with stable composite keys, natural/composite keys are also reasonable choices.

## 6. Example 1: Using a Natural Key for a Lookup Table with Stable Codes

A warehouse system stipulates that each warehouse has a short code unique across the entire company, such as `HCM-01` or `HN-02`. If this code is strictly governed and rarely changes, it can be used as the primary key:

~~~sql
CREATE TABLE warehouses (
    warehouse_code VARCHAR(12) PRIMARY KEY,
    warehouse_name TEXT NOT NULL,
    CONSTRAINT warehouse_code_not_blank
        CHECK (BTRIM(warehouse_code) <> '')
);

INSERT INTO warehouses (warehouse_code, warehouse_name)
VALUES ('HCM-01', 'Kho TP.HCM'),
       ('HN-02', 'Kho Hà Nội');
~~~

**Advantages:** warehouse codes are readable and used directly in queries. `PRIMARY KEY` guarantees non-NULL and uniqueness; `CHECK` blocks empty or whitespace-only strings under standard rules.

**Risks:** if `HCM-01` is renamed to `HCM-MAIN`, all referencing tables must handle compatibility. If records are imported from multiple companies, you must ensure the systems share a code-issuing scope; `HCM-01` in two different companies does not necessarily refer to the same warehouse.

For international standard code catalogs, clearly define the **standard version, scope, and code-change policy**. Even codes that appear standardized can change or be deprecated over time.

## 7. Example 2: Using a Surrogate Key While Protecting the Business Key

SKUs are commonly used to look up products, but an enterprise may change its SKU scheme when reorganizing its catalog. In that case, using `product_id` as the primary key and keeping `sku` unique can be more suitable.

### 7.1. Table Definitions

The SQL examples in this lesson use **PostgreSQL**. `IDENTITY` types, ID generation, `ON UPDATE`, and check syntax may differ in other DBMSs.

~~~sql
CREATE TABLE products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku        VARCHAR(40) NOT NULL UNIQUE,
    name       TEXT NOT NULL,
    price      NUMERIC(14, 2) NOT NULL CHECK (price >= 0),
    CONSTRAINT sku_not_blank CHECK (BTRIM(sku) <> '')
);

CREATE TABLE stock_levels (
    warehouse_code VARCHAR(12) NOT NULL
        REFERENCES warehouses(warehouse_code) ON UPDATE CASCADE,
    product_id BIGINT NOT NULL REFERENCES products(product_id),
    quantity   INTEGER NOT NULL CHECK (quantity >= 0),
    PRIMARY KEY (warehouse_code, product_id)
);
~~~

In this design:

- `products.product_id` is a **surrogate key** and the `PRIMARY KEY`.
- `products.sku` is a **business key constrained by UNIQUE and NOT NULL**; under the stated rules, it can act as an alternate key.
- `stock_levels.product_id` is a **foreign key** referencing the product's stable ID.
- `stock_levels(warehouse_code, product_id)` is a **composite key**: a product has only one stock row per warehouse.
- `warehouse_code` in the child table references the warehouse table's natural key. `ON UPDATE CASCADE` lets the DBMS update referencing values if a warehouse code changes; weigh its write cost and integration effects carefully.

Relationship diagram:

~~~mermaid
erDiagram
    WAREHOUSES ||--o{ STOCK_LEVELS : "manages stock"
    PRODUCTS ||--o{ STOCK_LEVELS : "stocked at"
    WAREHOUSES {
        varchar warehouse_code PK
        text warehouse_name
    }
    PRODUCTS {
        bigint product_id PK
        varchar sku UK
        text name
        numeric price
    }
    STOCK_LEVELS {
        varchar warehouse_code PK, FK
        bigint product_id PK, FK
        integer quantity
    }
~~~

The `UK` notation in the diagram indicates an attribute with a **UNIQUE** constraint. It does not mean `sku` is the primary key.

### 7.2. Inserting and Querying

Assuming the `warehouses` table already has `HCM-01` from section 6:

~~~sql
INSERT INTO products (sku, name, price)
VALUES ('KB-001', 'Bàn phím cơ', 850000.00)
RETURNING product_id, sku;

-- Add stock by SKU, but store the FK using product_id.
INSERT INTO stock_levels (warehouse_code, product_id, quantity)
SELECT 'HCM-01', product_id, 10
FROM products
WHERE sku = 'KB-001';

SELECT w.warehouse_name, p.sku, p.name, s.quantity
FROM stock_levels AS s
JOIN warehouses AS w
    ON w.warehouse_code = s.warehouse_code
JOIN products AS p
    ON p.product_id = s.product_id
WHERE p.sku = 'KB-001';
~~~

The application still looks up products by the SKU users are familiar with; child tables store the ID to keep links stable.

### 7.3. Changing the SKU Without Changing the ID or Links

~~~sql
UPDATE products
SET sku = 'KEYBOARD-001'
WHERE sku = 'KB-001'
RETURNING product_id, sku;

SELECT p.product_id, p.sku, s.quantity
FROM products AS p
JOIN stock_levels AS s ON s.product_id = p.product_id
WHERE p.sku = 'KEYBOARD-001';
~~~

Because the product's `product_id` does not change, `stock_levels` rows remain linked to the right record. In a real system, SKU changes still need to be synchronized to reports, caches, search indexes, documents, and partners if they use SKUs.

### 7.4. A Surrogate Key Does Not Replace a Uniqueness Constraint

If `UNIQUE(sku)` is removed from `products`, the DBMS can accept two rows with the same `sku = 'KB-001'` under two different `product_id` values. The table then has **technically valid primary keys** yet contains duplicate business records.

That is why a common pattern is:

~~~text
PRIMARY KEY (technical_id)
UNIQUE (business_code)
FOREIGN KEY (technical_id) REFERENCES ...
~~~

Uniqueness rules must match the **actual scope**. For example, if the same SKU is used by two independent stores, a system-wide `UNIQUE(sku)` may be too strict; `UNIQUE(store_id, sku)` is needed instead.

## 8. Uniqueness Scope and Composite Keys in Multi-Tenant Systems

In a **multi-tenant** system serving multiple businesses, two customers may share the same internal code `CUS-001` while belonging to different tenants. The `customer_code` key is not globally unique; the actual business key may be the pair `(tenant_id, customer_code)`.

PostgreSQL example:

~~~sql
CREATE TABLE tenants (
    tenant_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_code TEXT NOT NULL UNIQUE
);

CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL REFERENCES tenants(tenant_id),
    customer_code TEXT NOT NULL,
    full_name TEXT NOT NULL,
    CONSTRAINT uq_customer_code_in_tenant
        UNIQUE (tenant_id, customer_code),
    CONSTRAINT uq_customer_id_in_tenant
        UNIQUE (tenant_id, customer_id)
);

CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL REFERENCES tenants(tenant_id),
    customer_id BIGINT NOT NULL,
    external_order_code TEXT NOT NULL,
    CONSTRAINT uq_order_code_in_tenant
        UNIQUE (tenant_id, external_order_code),
    CONSTRAINT fk_order_customer_in_tenant
        FOREIGN KEY (tenant_id, customer_id)
        REFERENCES customers(tenant_id, customer_id)
);
~~~

The constraints perform two separate jobs:

1. **`UNIQUE(tenant_id, customer_code)`** prevents two customers from sharing a code **within the same tenant**, while allowing two tenants to both use `CUS-001`.
2. **The composite foreign key `(tenant_id, customer_id)`** forces orders to reference a customer belonging to the **same tenant**, rather than merely checking that `customer_id` exists in some arbitrary tenant.

`UNIQUE(tenant_id, customer_id)` is redundant with respect to uniqueness since `customer_id` is already the primary key, but in PostgreSQL it provides a multi-column key target that can be referenced as a pair. Including this constraint should be weighed against tenant-modeling needs and index overhead.

> **Lesson:** Simply saying "customer code is unique" is not enough; you must state **within what scope it is unique**. Even a globally unique surrogate ID does not automatically guarantee that linked rows belong to the same tenant unless the foreign key expresses that rule.

## 9. Ways to Generate Surrogate Keys and Their Technical Consequences

### 9.1. IDENTITY / Sequence Integers

In PostgreSQL, one way to generate IDs is:

~~~sql
CREATE TABLE payments (
    payment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    external_payment_ref TEXT UNIQUE,
    amount NUMERIC(14, 2) NOT NULL CHECK (amount >= 0)
);

INSERT INTO payments (external_payment_ref, amount)
VALUES ('PSP-0001', 100000.00)
RETURNING payment_id;
~~~

**Characteristics:** Integer IDs are easy to store, compare, and reference. However, number generators do not necessarily produce contiguous sequences across surviving rows: failed operations, rollbacks, deleted rows, or pre-allocated numbers can leave **gaps**.

Therefore:

- **Do not use primary key sequence numbers as mandatory gapless document numbers** if legal/business rules forbid gaps.
- **Do not infer order counts or totals from ID differences.** Use `COUNT(*)` and appropriate business data.
- **Do not assume increasing IDs strictly reflect business event time** under multiple transactions and concurrent operations.
- **Do not treat hard-to-guess IDs as an authorization mechanism:** every access must still verify permissions on the object.

### 9.2. UUIDs and Distributed IDs

UUIDs can be generated without a single database integer counter. PostgreSQL example in an environment supporting `gen_random_uuid()`:

~~~sql
CREATE TABLE documents (
    document_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    document_name TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO documents (document_name)
VALUES ('Biên bản giao nhận')
RETURNING document_id;
~~~

UUIDs reduce coordination needs when multiple systems issue IDs concurrently, though they **do not provide an absolute guarantee against collisions**; the primary key constraint must still verify uniqueness. Random UUIDs can create different index write patterns than sequential IDs. Time-ordered UUID variants (such as UUIDv7) have different sorting properties than UUIDv4, though you must check the specific DBMS version and generator.

When choosing, compare **key size, index characteristics, write load, distributed generation capability, log readability, synchronization needs, and the cost of changing keys later**. Do not expose UUIDs in APIs assuming they replace authentication or authorization checks.

### 9.3. Global Identifiers Differ from Global Business Codes

A provider's `payment_id`, `external_payment_ref`, and `transaction_id` can carry different meanings:

- An internal ID identifies **a payment row inside our system**.
- An external reference identifies the transaction under **the provider's contract and scope**.
- One business transaction may spawn **multiple payment attempts**, refunds, or reconciliation transactions.

Do not pick an arbitrary code as the primary key before clarifying **what business unit a row in the table represents**.

## 10. Importing, Merging, and Retaining Identifier History

### 10.1. When One Object Has Multiple Codes Across Sources

A customer may have an ID in a legacy CRM, an ID in a payment system, and a new platform ID. Using a source ID directly as the primary key of a central table easily leads to numbering collisions or rule conflicts.

One modeling approach is storing an **internal ID** plus a mapping table:

~~~sql
CREATE TABLE customer_external_ids (
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    source_system TEXT NOT NULL,
    external_id TEXT NOT NULL,
    PRIMARY KEY (source_system, external_id)
);
~~~

Conceptual example: each `(source_system, external_id)` pair maps to exactly one `customer_id`. If `customers` is scoped by tenant as in section 8, you must add a tenant column or compatible constraint so records are not attached to the wrong tenant; the snippet above only illustrates **the source-mapping principle**.

When importing data, standardize source names, code formats, conflict checks, and deduplication workflows. **A surrogate key by itself cannot detect that two records from two sources are actually the same customer**; that is an *entity resolution* problem requiring business rules.

### 10.2. When Business Keys Change Over Time

If SKUs or customer codes can change, a system must answer: **"Is today's record the same object as last year's?"** With an immutable surrogate ID, you can keep code history:

~~~text
PRODUCTS
    product_id = 501
    current_sku = KEYBOARD-001

PRODUCT_SKU_HISTORY
    product_id = 501
    sku = KB-001
    valid_from = 2024-01-01
    valid_to = 2026-11-30

PRODUCT_SKU_HISTORY
    product_id = 501
    sku = KEYBOARD-001
    valid_from = 2026-12-01
    valid_to = NULL
~~~

This is only a data illustration; real implementations must specify whether start/end boundaries are **inclusive or exclusive**, ensure validity intervals do not improperly overlap, define whether an SKU can be reused for another object, and specify how historical data is interpreted.

An older order line may still need to store the **code/name/unit price at the time of sale** as documentary data even though the referenced `product_id` remains the same. A stable key protects the link; **it does not automatically replace business history**.

### 10.3. Keys in Data Warehouses

In a data warehouse, dimension tables often use a surrogate key for each **dimension row version**. For example, in Slowly Changing Dimension Type 2, the same business customer can have multiple dimension row versions with distinct `customer_sk` values while keeping a shared `customer_business_id`.

| customer_sk | customer_business_id | tier | valid_from | valid_to |
|---:|---|---|---|---|
| 7001 | CUS-101 | SILVER | 2025-01-01 | 2026-06-30 |
| 7128 | CUS-101 | GOLD | 2026-07-01 | NULL |

In this example, `customer_sk` identifies the **dimension row version**, whereas `customer_business_id` identifies the **business customer**. Do not mechanically apply OLTP's "one customer, one surrogate key" pattern to every historical table.

## 11. Typical Selection Scenarios

| Scenario | Potentially Suitable Choice | Reason |
|---|---|---|
| Country code catalog under a chosen standard, short, clear scope | Country code as natural key | Easy to understand, compact, with code governance; still must handle standard updates. |
| Products with mutable SKUs | Surrogate `product_id` as PK, scoped `UNIQUE(sku)` | Keeps links stable and prevents duplicate active codes. |
| Customers logging in with email | Surrogate `customer_id`; separate UNIQUE rule on email if appropriate | Emails can change, be missing, or require normalization and verification. |
| Order detail lines with line numbers per order | PK `(order_id, line_no)` or dedicated ID plus UNIQUE on the pair | Pair makes sense when line numbers are stable; dedicated ID helps when lines have independent lifecycles. |
| Junction table `student_courses` between two entities | PK `(student_id, course_id)` if only one enrollment per pair | Prevents the same relationship from appearing twice; add timestamp/term if multiple enrollments are allowed. |
| Multi-tenant system with overlapping customer codes across tenants | Surrogate PK plus `UNIQUE(tenant_id, customer_code)` | Protects true uniqueness scope and tenant linkage. |
| Data imported from multiple partners | Internal ID and mapping table `(source, external_id)` | Avoids identifier collisions and supports source reconciliation. |
| Data warehouse storing multiple customer versions | Dedicated surrogate key per dimension row plus shared business code | Distinguishes historical versions from the business entity. |

A **composite key** is not an "inferior" alternative to a surrogate key. If a table inherently represents an associative relationship between two entities and each pair can appear only once, a composite key can express that rule naturally and clearly. However, if a relationship row has its own lifecycle, is frequently referenced, or can exist multiple times for the same pair, adding a surrogate ID with an appropriate `UNIQUE` tuple can be helpful.

## 12. Common Design Mistakes

### 12.1. Defining Only an ID and Forgetting UNIQUE on Business Data

~~~sql
-- Has a technical PK, yet fails to block two identical SKUs:
CREATE TABLE products_bad (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku TEXT NOT NULL
);
~~~

The system can end up with two rows having the same `sku`. If each SKU belongs to only one product, add `UNIQUE(sku)` or `UNIQUE(catalog_id, sku)` matching the true scope.

### 12.2. Choosing Email as PK Because It Looks Unique

Emails can change, remain unverified, be shared in certain workflows, or involve complex normalization rules. Putting email into foreign keys turns an email change into an identity change. It is usually better to keep a stable `customer_id` and manage emails with separate constraints matching login rules.

### 12.3. Using a Natural Key Without Defining Scope

For example, system-wide `UNIQUE(sku)` when SKU is actually unique only **within each company**. This constraint is too strict and will reject valid data. Conversely, omitting scope from a key will wrongly merge distinct entities.

### 12.4. Using a Reusable Business Code Without History

An employee code might be reassigned to a new hire if HR policy allows it. If that code is a primary key referenced in old records, reuse will corrupt historical reconciliation. Either establish a **no-reuse policy** or use an immutable identifier alongside time-bounded validity metadata.

### 12.5. Mistaking Auto-Increment IDs for Business Order

Two concurrent transactions can receive IDs in a different order than their commit order; skipped IDs do not mean lost data. For chronological analysis, use semantically accurate timestamp fields and explicit sorting rules. For document numbers with special requirements, build a dedicated business numbering workflow.

### 12.6. Treating UUIDs as Default Security

UUIDs may be harder to guess than sequential numbers in some cases, but they **do not replace authentication and authorization**. Anyone holding a document's UUID must still pass permission checks before reading, editing, or deleting the document.

### 12.7. Assuming a Surrogate Primary Key Automatically Optimizes Every JOIN

Performance depends on data type size, indexes, value distribution, table volume, filters, and execution plans. Using a short ID can narrow foreign keys, but if queries always filter by business code, you still need an appropriate index on that code.

### 12.8. Changing Keys in a Live System Without Checking References

When migrating from a natural key to a surrogate key, you must **fully map** parent records, populate IDs, create new foreign keys, check for orphaned data, and update application access paths before retiring the old reference column. This is a schema and data change that can impact multiple services, not just adding a column.

## 13. Key Selection Process for a New Table

You can use these steps in a design session:

1. **Identify the entity:** what does one row represent? A customer, a customer version, a payment, or a payment attempt?
2. **List potential business keys:** customer code, SKU, partner code, tenant/code pair, etc.
3. **Verify data and contracts:** in what scope is it unique, can it be NULL, can it change or be reused, and who issues it?
4. **Choose the primary key:** consider a natural key if appropriate; choose a surrogate ID when immutable identification and stable links are needed.
5. **Protect business keys:** add `NOT NULL`, `UNIQUE`, `CHECK`, or composite constraints as needed; do not omit them just because an ID exists.
6. **Design foreign keys:** ensure references point to the right entity **and tenant/source scope**; decide update and delete policies.
7. **Test lifecycle scenarios:** email change, SKU change, duplicate imports, company mergers, deletion/re-creation, tenant transfer, code history, and partner sync.
8. **Evaluate implementation:** `BIGINT` vs. UUID, ID generation, indexes, migration capability, APIs, auditing, and actual query costs.

If you cannot answer the questions in step 3 with certainty, **do not turn an unverified uniqueness assumption into a permanent primary key**. You can use a surrogate key to keep links stable while finalizing business identification contracts, without neglecting duplicate data detection.

## 14. Self-Check

### Question 1. Natural Key or Surrogate Key?

An application allows users to change their email multiple times. Two tables `customers` and `orders` need stable links. Should email or `customer_id` be the primary key of `customers`? What should be done with email?

**Suggested answer:** A surrogate `customer_id` is usually more suitable as the primary key; email is stored separately with uniqueness/verification constraints matching login rules. Changing an email does not alter the foreign keys on orders.

### Question 2. Is Having an ID Enough?

The table `products(product_id PRIMARY KEY, sku TEXT NOT NULL, name)` currently has two rows with `sku = 'A-10'`. Does the schema violate the primary key constraint? If the business requires each SKU to be unique within a catalog, what must be fixed?

**Answer:** It does not necessarily violate the primary key if each `product_id` differs. You must define the catalog scope and add `UNIQUE(catalog_id, sku)` (or `UNIQUE(sku)` if table-wide), after cleaning up duplicate data.

### Question 3. Choosing a Composite Key

A class enrollment table has `student_id`, `course_id`, `semester_id`. Each student can have only one enrollment row for the same course **in a single semester**, but may retake it in a later semester. Which attribute set is suitable as the business key?

**Answer:** `(student_id, course_id, semester_id)`. `(student_id, course_id)` is too restrictive because it prevents retaking the course in another semester.

### Question 4. Identification Across Multiple Tenants

Two tenants both have a customer with code `C001`. Why is `UNIQUE(customer_code)` wrong if each tenant is allowed to assign its own codes? What constraint is appropriate?

**Answer:** The same code can be valid in two tenants. Use `UNIQUE(tenant_id, customer_code)` and ensure foreign keys cannot reference across the wrong tenant.

### Question 5. Auto-Increment IDs and Continuity

A transaction was assigned ID 105 and rolled back. Afterward, the system created a record with ID 106. Does the missing ID 105 mean data was lost?

**Answer:** No. ID generators can leave gaps after rollbacks or failed operations. A technical ID is not a counter of committed records or a gapless document number.

### Question 6. Changing Product Codes

If `SKU` is the primary key and is referenced by many tables, what can changing an SKU affect? How does a surrogate `product_id` help?

**Suggested answer:** Changing a primary key may require updating foreign keys and external systems; cascading updates if configured. Keeping `product_id` stable allows changing the SKU while preserving internal references.

### Question 7. Importing Data from Two Systems

Two CRM systems both have `customer_id = 100`, yet they are two different people. Why can't they be merged directly on this number? Propose an identification approach.

**Answer:** The IDs are scoped to each system and are not unique when combined. Store `(source_system, source_customer_id)` and map to a target ID; apply entity-resolution/reconciliation rules to detect true duplicate customers across sources.

### Question 8. Customer History in a Data Warehouse

Customer `CUS-101` moves from SILVER to GOLD; the data warehouse keeps two dimension row versions. Should one `customer_sk` or two distinct values be used?

**Answer:** If the dimension model uses SCD Type 2, each dimension row version needs **its own surrogate key**; the shared business customer code `CUS-101` links the versions together.

## 15. Takeaways

1. **Natural keys** carry business meaning; **surrogate keys** are technical IDs. Either can be a primary key if it satisfies the appropriate constraints.
2. **PRIMARY KEY** uniquely identifies a row; **UNIQUE** enforces other uniqueness rules; **FOREIGN KEY** protects links between tables. Choosing a surrogate ID **does not exempt** you from validating business codes.
3. To choose a key, clarify **uniqueness, stability, nullability, scope, reusability, and sensitivity**.
4. **Composite keys** are very useful when uniqueness depends on multiple attributes; in multi-tenant systems, keys or referential constraints must accurately reflect tenant scope.
5. **BIGINT/IDENTITY, UUID, and distributed codes** are ID-generation mechanisms, each with trade-offs in allocation, size, and indexing; do not use IDs in place of authorization checks or reconciliation rules.
6. When data changes or sources merge, protect **stable identifiers and code history**, and clarify whether each row represents an **entity**, an **event**, or a **historical version**.
