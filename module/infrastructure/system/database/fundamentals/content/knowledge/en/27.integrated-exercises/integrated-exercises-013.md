# Finalizing the Data Dictionary and Justifying Design Decisions

A development team already has business requirements and an entity–relationship diagram for an online retail system. The team needs to turn that model into documentation clear enough for developers to write SQL, testers to build test fixtures, analysts to understand field meanings, and operators to protect the data.

With only an ER diagram, many questions remain unanswered: which columns permit `NULL`, what data type represents money, are order numbers unique, which statuses are valid, does deleting a customer erase order history, which indexes serve frequent queries, and why is the shipping address stored directly on the order?

A **data dictionary** answers those questions by systematically documenting every table, column, data type, meaning, rule, relationship, and usage guideline. The design rationale section records why the team chose specific models, keys, data types, constraints, indexes, and data lifecycle policies.

This lesson belongs to the **Integrated Exercises** chapter of the **DATABASE_FUNDAMENTALS** module. The module builds foundations in database management systems, relational and non-relational models, table structures, keys, integrity constraints, normalization, SQL, transactions, concurrent access, indexing, and data warehouse operations.

After this lesson, learners will be able to:

1. Translate business requirements into an implementable data model and data dictionary.
2. Document tables, columns, types, nullability, defaults, keys, constraints, indexes, and data sensitivity completely.
3. Reconcile a data dictionary against DDL to uncover omissions or contradictions.
4. Justify decisions regarding normalization, keys, monetary types, historical snapshots, deletion policies, and indexes.
5. Articulate trade-offs and triggers for revisiting decisions when workloads or business rules evolve.

Primary SQL examples use PostgreSQL; explanations note where DBMSs may differ. The DDL is a scoped reference model rather than a complete schema for every online store.

## 1. From Business Requirements to a Data Dictionary

A data dictionary is not an automated column-name dump exported from a database. It is a specification capturing business semantics and data contracts, bridging business requirements with physical implementation.

A complete design documentation set typically has multiple layers:

| Artifact | Question Answered |
| --- | --- |
| Business glossary | What do business terms mean? For instance, how does a "paid order" differ from a "confirmed order"? |
| ER model | Which entities exist and how do they relate? |
| Logical data model | What are the attributes, keys, and relationship cardinalities? |
| Data dictionary | For each table/column, what are its meaning, type, rules, nullability, and source? |
| Physical schema/DDL | Which tables, indexes, constraints, and storage types will the DBMS create? |
| Architecture Decision Record (ADR) | Why did the team pick this design and which trade-offs were accepted? |

Artifacts must agree. For example, if the business glossary states customer email is unique, the data dictionary and DDL must express that rule via `UNIQUE` or an equivalent mechanism.

### 1.1. Distinguishing Data Dictionary from Schema

- **Schema** is the structure enforced by the DBMS: tables, columns, types, keys, constraints, views, indexes, and related objects.
- **Data dictionary** documents that structure alongside business semantics, usage rules, sensitivity, examples, and data stewardship.
- **System catalog** is DBMS-maintained metadata describing the database itself; it does not necessarily hold complete business meaning.

Schemas evolve through migrations. Data dictionaries must be updated alongside migrations so documentation never turns stale.

## 2. Case Study: Online Retail System

We use a hypothetical store to complete a data dictionary. Scope covers customers, addresses, products, inventory, orders, order items, and payment attempts.

### 2.1. Business Requirements

1. Customers can create accounts and save multiple shipping addresses.
2. Customer login email is unique after canonicalization.
3. Products have a unique SKU, name, current price, currency, and active status.
4. Each product has an inventory record tracking on-hand and reserved quantities.
5. Customers can create multiple orders.
6. An order has one or more line items; each line references a product and captures snapshots of name, SKU, quantity, and unit price at purchase time.
7. An order snapshots the shipping address so profile edits never alter history.
8. An order can have multiple payment attempts; each attempt carries a unique idempotency key.
9. Negative quantities or amounts are forbidden; reserving stock beyond on-hand stock is forbidden.
10. Historical orders and payments must be retained for reconciliation; discontinued products are marked inactive rather than arbitrarily deleted.

### 2.2. Business Rules to Align On

| Code | Rule | Planned Enforcement |
| --- | --- | --- |
| BR-01 | Customer emails do not duplicate after normalization. | Canonicalize email in app and `UNIQUE` in database. |
| BR-02 | Product SKU is unique. | `UNIQUE` constraint. |
| BR-03 | Prices, shipping fees, discounts, and quantities are non-negative. | `CHECK` constraint. |
| BR-04 | Each line item belongs to exactly one order and one product. | `NOT NULL` + `FK`. |
| BR-05 | Order keeps snapshots of shipping info and products at placement time. | Store snapshots in `orders`/`order_items`. |
| BR-06 | Reserved inventory never exceeds on-hand inventory. | `CHECK` and conditional `UPDATE` inside transaction. |
| BR-07 | A customer has at most one default address at a time. | Partial unique index. |
| BR-08 | A payment request is identified by a unique idempotency key. | `UNIQUE` constraint and retry handling in app. |
| BR-09 | Order history is never deleted when customer/product profiles are removed. | `FK RESTRICT`; deactivate instead of hard delete. |
| BR-10 | Order total equals merchandise subtotal plus shipping fee minus discount. | Generated column for total; app computes subtotal from lines inside transaction. |

Cross-row rules like ensuring `subtotal` equals the sum of line items cannot be enforced by a single-row `CHECK` constraint. Compute and validate them within the transaction, or use appropriate DBMS mechanisms if design demands it.

### 2.3. Scope and Assumptions

- Target DBMS for examples is PostgreSQL.
- Each customer may save multiple addresses, with at most one marked default.
- Each product has one inventory row in a single-warehouse scope. For multiple warehouses, the inventory model must add a warehouse/location key.
- An order has many order items; an order can have many payment attempts.
- Monetary prices use three-letter ISO 4217 currency codes; e.g., Vietnamese Dong uses `VND`.
- This sample excludes regional taxes, complex coupons, partial refunds, multiple warehouses, split shipments, and general ledgers. Whenever such requirements arise, expand both model and dictionary.

Stating assumptions explicitly helps reviewers distinguish intentional decisions from out-of-scope features.

## 3. From Requirements to Data Model

### 3.1. Identifying Entities

| Entity | Role | Identifying Key |
| --- | --- | --- |
| `Customer` | Buyer and account details. | `customer_id` |
| `CustomerAddress` | Address saved by customer for checkout selection. | `address_id` |
| `Product` | Current product catalog. | `product_id` |
| `Inventory` | Product stock counts within a single warehouse. | `product_id` |
| `Order` | Order transaction and shipping snapshot. | `order_id` |
| `OrderItem` | Single product line within an order. | `order_item_id` |
| `Payment` | Payment attempt or recorded payment. | `payment_id` |

### 3.2. Relationships and Cardinality

```mermaid
erDiagram
    CUSTOMERS ||--o{ CUSTOMER_ADDRESSES : saves
    CUSTOMERS ||--o{ ORDERS : places
    ORDERS ||--|{ ORDER_ITEMS : contains
    PRODUCTS ||--o{ ORDER_ITEMS : appears_in
    PRODUCTS ||--|| INVENTORY : has
    ORDERS ||--o{ PAYMENTS : attempts
```

Reading the diagram:

- A customer can save zero or many addresses; each address belongs to one customer.
- A customer can place many orders; each order belongs to one customer.
- An order has at least one order item per business rules; each item belongs to exactly one order.
- A product can appear in many order items.
- Each product within the case study scope has one inventory record.
- An order can have many payment attempts.

The shipping address on `orders` is a snapshot, not an FK to `customer_addresses`. This is intentional: editing a profile address after purchase must never mutate the shipping destination of an already created order.

The cardinality stating an order must have at least one `order_item` is a business rule. The FK from `order_items` to `orders` guarantees every item has a valid order; it does not enforce the reverse direction that every order has an item. The order-creation use case must insert the header and at least one item in the same transaction, or use constraint triggers/deferred validation if DBMS-level enforcement is desired.

The `product`–`inventory` relationship also assumes one inventory record per product in the case study. An FK on `inventory` prevents orphan inventory rows, yet does not automatically ensure every product has an inventory row. Product creation flows must insert the inventory record inside the same transaction.

### 3.3. Choosing Aggregate and Transaction Boundaries

An order is a crucial business aggregate: header, items, totals, and inventory reservation must be handled consistently during order placement. In a relational schema, data spans multiple normalized tables while order creation still executes inside one database transaction.

Calling a payment gateway is an external side effect. Never hold a database transaction open waiting on HTTP calls; create a `pending` payment attempt, commit, call the provider with an idempotency key, and record the outcome in a separate transaction.

## 4. Naming Conventions and Data Types

Before drafting the dictionary, align on conventions:

| Item | Example Convention | Rationale |
| --- | --- | --- |
| Table names | `snake_case`, plural nouns or consistent rule | Readable and avoids naming drift. |
| Column names | `snake_case`, descriptive names | Avoids cryptic abbreviations. |
| Primary keys | `<entity>_id` | Clearly identifies entity. |
| Foreign keys | Match referenced PK name | Easy to trace relationships. |
| Timestamps | `created_at`, `updated_at` | Consistent across tables. |
| Money | `NUMERIC(14,2)` + currency | Avoids binary floating-point rounding errors. |
| Booleans | Affirmative names like `is_active` | Makes true/false conditions intuitive. |
| Status | `status` constrained to defined value set | Controls lifecycle. |
| External codes | Clear prefix/semantics; not default PK | Separates internal IDs from public codes. |

### 4.1. Choosing Data Types

- `BIGINT`: incrementing numeric IDs or large counters.
- `VARCHAR(n)`: strings with business length limits.
- `TEXT`: variable-length content without an arbitrary small cap.
- `NUMERIC(p,s)`: money and values requiring exact decimal precision.
- `INTEGER`: countable quantities within range; never use floats for item counts.
- `BOOLEAN`: true/false flags.
- `TIMESTAMPTZ`: absolute instants with timezone handling; store and display in UTC per application convention.
- `CHAR(3)`: three-letter currency codes.
- `UUID`: IDs or idempotency keys requiring distributed or unpredictable identifiers.

Do not pick types solely from sample data values. Evaluate domain bounds, max lengths, precision, comparison semantics, indexing, and application compatibility.

### 4.2. `NULL`, Defaults, and Unknown Values

- `NOT NULL` means the attribute must have a value.
- `NULL` means absent/not applicable/unknown per column semantics; define its exact meaning.
- `DEFAULT` applies when `INSERT` omits a value; it does not replace validation.
- Empty string `''`, `0`, and `NULL` are three distinct states.

For example, `phone` may be `NULL` if a customer has not provided one; never store `''` to indicate a missing phone number. `discount_amount` defaults to `0` because an un-discounted order still has a concrete zero discount.

## 5. Structure of a Data Dictionary Entry

A solid data dictionary requires at least:

| Documentation Attribute | Meaning |
| --- | --- |
| Table | Table name in the database. |
| Column | Exact column name in the schema. |
| Business definition | Business meaning; avoid merely repeating the column name. |
| Data type | Type and precision/length. |
| Nullable | Whether `NULL` is allowed. |
| Default | Default value or expression. |
| Key/constraint | `PK`, `FK`, `UNIQUE`, `CHECK`, generated expression, or rule. |
| Example | Illustrative value containing zero real data. |
| Sensitivity | `Public`, `Internal`, `Confidential`, or `Restricted`. |
| Owner/source | System or role responsible for the data. |

Not every organization uses the exact same template. You can add format, unit, code list, retention, lineage, quality rules, API exposure, classification, migration version, and data steward.

### 5.1. Business Owners and Sources of Truth by Table

| Table | Business Owner | Source of Truth | Default Classification |
| --- | --- | --- | --- |
| `customers` | Customer operations | Customer service | `Confidential` |
| `customer_addresses` | Customer operations | Customer service | `Confidential` |
| `products` | Catalog team | Catalog service | `Internal`/`Public` per field |
| `inventory` | Inventory operations | Inventory service | `Internal` |
| `orders` | Commerce operations | Order service | `Confidential` |
| `order_items` | Commerce operations | Order service | `Internal`/`Confidential` due to snapshots |
| `payments` | Finance/Payment operations | Payment service/provider reference | `Confidential` |

Owners are accountable for business definitions and data quality; the source of truth is the authoritative writer. Database admin privileges do not automatically make a DBA the business owner.

### 5.2. Business Glossary for the Case Study

| Term | Definition |
| --- | --- |
| Customer | Individual or organization holding a purchasing account. |
| Product | Item managed within the catalog. |
| Available quantity | Quantity free to reserve for sale, equal to `on_hand_quantity` minus `reserved_quantity`. |
| Order | Purchase commitment created at a point in time. |
| Order item | A line specifying product, quantity, and locked price in an order. |
| Payment attempt | A single request to a provider to process a payment for an order. |
| Snapshot | Copy of a value captured when a business event occurred, remaining unchanged if source data mutates. |
| Idempotency key | Key identifying a logical operation so retries never apply duplicate effects. |

### 5.3. Sensitivity Classification

| Label | Examples | Handling |
| --- | --- | --- |
| `Public` | Public product name, public SKU. | Can be displayed per product policy. |
| `Internal` | Processing status, internal stock counts. | Restricted to internal systems/authorized staff. |
| `Confidential` | Email, phone number, shipping address. | Restrict access, encrypt in transit/at rest per policy, audit access. |
| `Restricted` | Payment tokens, secrets, auth credentials. | Do not store unless required; use vault/tokenization and least privilege. |

This example never stores payment card PANs or CVVs. Applications should store tokens or provider references only; never place sensitive card data inside `payments`.

## 6. Data Dictionary: `customers` and `customer_addresses`

### 6.1. `customers` Table

| Column | Type | NULL | Default | Keys/Rules | Meaning and Example |
| --- | --- | --- | --- | --- | --- |
| `customer_id` | `BIGINT` | No | Identity | `PK` | Internal ID; e.g., `10001`. |
| `email` | `VARCHAR(320)` | No | — | `UNIQUE` | Canonical account email; `Confidential`. |
| `full_name` | `VARCHAR(150)` | No | — | `CHECK` length > 0 in app/DB | Display name; `Confidential`. |
| `phone` | `VARCHAR(32)` | Yes | `NULL` | Format validation in app | Contact number; `Confidential`. |
| `created_at` | `TIMESTAMPTZ` | No | `CURRENT_TIMESTAMP` | — | Profile creation instant. |
| `updated_at` | `TIMESTAMPTZ` | No | `CURRENT_TIMESTAMP` | Updated by app/trigger on edit | Last update instant. |
| `is_active` | `BOOLEAN` | No | `TRUE` | — | Whether the account remains permitted to operate. |

**Additional rule:** the application normalizes emails before saving—for instance, trimming whitespace and converting to canonical form per login policy. `UNIQUE` prevents duplicate canonical values. If case-insensitive semantics are needed at the DBMS level, use an appropriate type/collation or unique expression index instead of the basic constraint.

### 6.2. `customer_addresses` Table

| Column | Type | NULL | Default | Keys/Rules | Meaning and Example |
| --- | --- | --- | --- | --- | --- |
| `address_id` | `BIGINT` | No | Identity | `PK` | Address ID; `30001`. |
| `customer_id` | `BIGINT` | No | — | `FK → customers.customer_id` | Address owner. |
| `recipient_name` | `VARCHAR(150)` | No | — | — | Recipient name. |
| `recipient_phone` | `VARCHAR(32)` | No | — | Format validation | Recipient phone; `Confidential`. |
| `address_line1` | `VARCHAR(200)` | No | — | — | Primary street address. |
| `address_line2` | `VARCHAR(200)` | Yes | `NULL` | — | Apartment/floor/extra instructions. |
| `ward` | `VARCHAR(120)` | Yes | `NULL` | — | Ward/commune per address data. |
| `district` | `VARCHAR(120)` | Yes | `NULL` | — | District or equivalent division. |
| `city` | `VARCHAR(120)` | No | — | — | City/province. |
| `postal_code` | `VARCHAR(20)` | Yes | `NULL` | — | Postal code. |
| `country_code` | `CHAR(2)` | No | — | ISO 3166-1 alpha-2 country code | e.g., `VN`. |
| `is_default` | `BOOLEAN` | No | `FALSE` | At most one default address per customer | Selected default address. |
| `created_at` | `TIMESTAMPTZ` | No | `CURRENT_TIMESTAMP` | — | Timestamp when address was saved. |

Addresses are personal data. Read access should be scoped by business role; logs should avoid printing raw addresses or phone numbers unnecessarily.

## 7. Data Dictionary: `products` and `inventory`

### 7.1. `products` Table

| Column | Type | NULL | Default | Keys/Rules | Meaning and Example |
| --- | --- | --- | --- | --- | --- |
| `product_id` | `BIGINT` | No | Identity | `PK` | Internal product ID. |
| `sku` | `VARCHAR(64)` | No | — | `UNIQUE` | SKU code; `Public`/`Internal` per policy. |
| `product_name` | `VARCHAR(200)` | No | — | — | Current product name. |
| `description` | `TEXT` | Yes | `NULL` | — | Product description. |
| `unit_price` | `NUMERIC(14,2)` | No | — | `CHECK >= 0` | Current selling price in `currency`. |
| `currency` | `CHAR(3)` | No | — | ISO 4217 code | e.g., `VND`. |
| `is_active` | `BOOLEAN` | No | `TRUE` | — | Whether product is currently sellable. |
| `created_at` | `TIMESTAMPTZ` | No | `CURRENT_TIMESTAMP` | — | Product creation instant. |
| `updated_at` | `TIMESTAMPTZ` | No | `CURRENT_TIMESTAMP` | Updated by app/trigger | Last modification instant. |

`unit_price` is the current catalog price. When creating an order, the price is copied into `order_items` to preserve the agreed price. Never use current catalog prices to recalculate historical invoices.

### 7.2. `inventory` Table

| Column | Type | NULL | Default | Keys/Rules | Meaning and Example |
| --- | --- | --- | --- | --- | --- |
| `product_id` | `BIGINT` | No | — | `PK` and `FK → products.product_id` | One stock row per product in model scope. |
| `on_hand_quantity` | `BIGINT` | No | `0` | `CHECK >= 0` | Physical quantity currently in stock. |
| `reserved_quantity` | `BIGINT` | No | `0` | `CHECK 0 <= reserved <= on_hand` | Quantity held for incomplete orders. |
| `updated_at` | `TIMESTAMPTZ` | No | `CURRENT_TIMESTAMP` | Updated by app/trigger | Timestamp of last stock adjustment. |

Available quantity is a derived value:

\[
\text{available} = \text{on\_hand\_quantity} - \text{reserved\_quantity}
\]

Do not persist `available_quantity` separately when it can be computed reliably from the two columns above; storing all three creates risk of drift. If workloads require caching/denormalizing available counts, define update mechanisms and reconciliation checks.

**Scope limitation:** one `inventory` row per product suffices only for a single logical warehouse. With multiple warehouses, a `warehouses` table and composite key `(warehouse_id, product_id)` are needed; update both the data dictionary and ER model together.

## 8. Data Dictionary: `orders` and `order_items`

### 8.1. `orders` Table

| Column | Type | NULL | Default | Keys/Rules | Meaning and Example |
| --- | --- | --- | --- | --- | --- |
| `order_id` | `BIGINT` | No | Identity | `PK` | Internal ID. |
| `order_number` | `VARCHAR(32)` | No | — | `UNIQUE` | Public order number, e.g., `ORD-2026-001001`. |
| `customer_id` | `BIGINT` | No | — | `FK → customers.customer_id` | Ordering customer. |
| `status` | `VARCHAR(24)` | No | `PENDING_PAYMENT` | `CHECK` code list | Order lifecycle status. |
| `currency` | `CHAR(3)` | No | — | ISO 4217 | Currency applied to entire order. |
| `subtotal_amount` | `NUMERIC(14,2)` | No | `0` | `CHECK >= 0` | Sum of line `line_total`s; app calculates in transaction. |
| `shipping_fee` | `NUMERIC(14,2)` | No | `0` | `CHECK >= 0` | Locked shipping fee. |
| `discount_amount` | `NUMERIC(14,2)` | No | `0` | `CHECK 0 <= discount <= subtotal` | Total order discount. |
| `total_amount` | `NUMERIC(14,2)` | No | Generated | `Generated = subtotal + shipping - discount` | Order total excluding out-of-scope charges. |
| `recipient_name` | `VARCHAR(150)` | No | — | Snapshot | Recipient at order placement; `Confidential`. |
| `recipient_phone` | `VARCHAR(32)` | No | — | Snapshot | Delivery contact phone; `Confidential`. |
| `shipping_address_line1` | `VARCHAR(200)` | No | — | Snapshot | Locked primary street address. |
| `shipping_address_line2` | `VARCHAR(200)` | Yes | `NULL` | Snapshot | Secondary address line. |
| `shipping_ward` | `VARCHAR(120)` | Yes | `NULL` | Snapshot | Locked ward/commune. |
| `shipping_district` | `VARCHAR(120)` | Yes | `NULL` | Snapshot | Locked district. |
| `shipping_city` | `VARCHAR(120)` | No | — | Snapshot | Locked city/province. |
| `shipping_postal_code` | `VARCHAR(20)` | Yes | `NULL` | Snapshot | Postal code at placement time. |
| `shipping_country_code` | `CHAR(2)` | No | — | ISO 3166-1 alpha-2 | Shipping country. |
| `created_at` | `TIMESTAMPTZ` | No | `CURRENT_TIMESTAMP` | — | Order creation instant. |
| `updated_at` | `TIMESTAMPTZ` | No | `CURRENT_TIMESTAMP` | Updated by app/trigger | Last modification instant. |

Example status codes:

| Code | Meaning |
| --- | --- |
| `PENDING_PAYMENT` | Order created, awaiting payment. |
| `PAID` | Payment confirmed. |
| `PROCESSING` | Preparing shipment. |
| `SHIPPED` | Handed over to carrier. |
| `COMPLETED` | Workflow completed. |
| `CANCELLED` | Cancelled. |
| `REFUNDED` | Fully refunded within the simplified case study scope. |

Statuses are not arbitrary strings. Applications must enforce valid transitions—for example, never reverting a `CANCELLED` order back to `SHIPPED` without an explicit business workflow. `CHECK` constrains the allowed value set, not all transition edges.

### 8.2. `order_items` Table

| Column | Type | NULL | Default | Keys/Rules | Meaning and Example |
| --- | --- | --- | --- | --- | --- |
| `order_item_id` | `BIGINT` | No | Identity | `PK` | Order line ID. |
| `order_id` | `BIGINT` | No | — | `FK → orders.order_id` | Parent order. |
| `line_no` | `SMALLINT` | No | — | `UNIQUE` with `order_id`; `CHECK > 0` | Line sequence number within order. |
| `product_id` | `BIGINT` | No | — | `FK → products.product_id` | Source product. |
| `sku_snapshot` | `VARCHAR(64)` | No | — | Snapshot | SKU at purchase time. |
| `product_name_snapshot` | `VARCHAR(200)` | No | — | Snapshot | Product name at purchase time. |
| `quantity` | `INTEGER` | No | — | `CHECK > 0` | Purchased quantity. |
| `unit_price` | `NUMERIC(14,2)` | No | — | `CHECK >= 0` | Locked unit price on the order. |
| `line_total` | `NUMERIC(14,2)` | No | Generated | `quantity × unit_price` | Line amount, computed automatically. |

`product_id` retains the link to the catalog for source lookup; `sku_snapshot`, `product_name_snapshot`, and `unit_price` retain historical values. If the product changes name or price later, old invoices remain intact.

`line_total` is generated from `quantity` and `unit_price` so the application never risks writing a conflicting value. `subtotal_amount` on `orders` sums `line_total` across lines; because that aggregates multiple rows, the application must compute and verify it inside the transaction.

## 9. Data Dictionary: `payments`

### 9.1. `payments` Table

| Column | Type | NULL | Default | Keys/Rules | Meaning and Example |
| --- | --- | --- | --- | --- | --- |
| `payment_id` | `BIGINT` | No | Identity | `PK` | Payment attempt ID. |
| `order_id` | `BIGINT` | No | — | `FK → orders.order_id` | Target order. |
| `provider` | `VARCHAR(40)` | No | — | System-managed code list | Payment provider. |
| `provider_reference` | `VARCHAR(120)` | Yes | `NULL` | `UNIQUE` with `provider` when non-null | Provider-issued transaction reference. |
| `idempotency_key` | `UUID` | No | — | `UNIQUE` | Key identifying one logical request. |
| `amount` | `NUMERIC(14,2)` | No | — | `CHECK > 0` | Requested payment amount. |
| `currency` | `CHAR(3)` | No | — | ISO 4217 | Payment currency. |
| `status` | `VARCHAR(20)` | No | `PENDING` | `CHECK` code list | Attempt status. |
| `created_at` | `TIMESTAMPTZ` | No | `CURRENT_TIMESTAMP` | — | Payment attempt creation instant. |
| `updated_at` | `TIMESTAMPTZ` | No | `CURRENT_TIMESTAMP` | Updated by app/trigger | Last modification instant. |

Example payment statuses: `PENDING`, `AUTHORIZED`, `CAPTURED`, `FAILED`, `CANCELLED`, `REFUNDED`. An order may have multiple attempts; never place `UNIQUE` on `order_id`.

`provider_reference` can be `NULL` until the provider returns a reference. In PostgreSQL, default `UNIQUE` constraints permit multiple `NULL`s; other DBMSs treat `NULL`s in unique indexes differently, so verify semantics when porting.

Never store full card numbers, CVVs, or provider secrets in this table. Use secure tokens/references and manage secrets outside the database per policy.

## 10. PostgreSQL DDL for the Described Model

DDL is the executable contract. Every `PK`, `FK`, `CHECK`, `UNIQUE`, generated column, and index must align with the data dictionary.

### 10.1. Creating Customers and Addresses Tables

```sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email VARCHAR(320) NOT NULL,
    full_name VARCHAR(150) NOT NULL,
    phone VARCHAR(32),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    CONSTRAINT uq_customers_email UNIQUE (email),
    CONSTRAINT chk_customers_name
        CHECK (length(trim(full_name)) > 0)
);

CREATE TABLE customer_addresses (
    address_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES customers(customer_id) ON DELETE RESTRICT,
    recipient_name VARCHAR(150) NOT NULL,
    recipient_phone VARCHAR(32) NOT NULL,
    address_line1 VARCHAR(200) NOT NULL,
    address_line2 VARCHAR(200),
    ward VARCHAR(120),
    district VARCHAR(120),
    city VARCHAR(120) NOT NULL,
    postal_code VARCHAR(20),
    country_code CHAR(2) NOT NULL,
    is_default BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_customer_addresses_customer
ON customer_addresses (customer_id);

CREATE UNIQUE INDEX uq_customer_default_address
ON customer_addresses (customer_id)
WHERE is_default = TRUE;
```

The unique partial index ensures each customer has at most one default address among existing rows. To switch default addresses, the application must clear the old flag and set the new flag inside a transaction, handling concurrent conflicts on unique violations.

### 10.2. Creating Products and Inventory Tables

```sql
CREATE TABLE products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku VARCHAR(64) NOT NULL UNIQUE,
    product_name VARCHAR(200) NOT NULL,
    description TEXT,
    unit_price NUMERIC(14, 2) NOT NULL
        CHECK (unit_price >= 0),
    currency CHAR(3) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY
        REFERENCES products(product_id) ON DELETE RESTRICT,
    on_hand_quantity BIGINT NOT NULL DEFAULT 0
        CHECK (on_hand_quantity >= 0),
    reserved_quantity BIGINT NOT NULL DEFAULT 0
        CHECK (
            reserved_quantity >= 0
            AND reserved_quantity <= on_hand_quantity
        ),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

`inventory`'s PK doubles as an FK to `products`, representing the one-to-one relationship within the case study scope. For multiple warehouses, replace this PK with a composite key or `inventory_id` paired with `UNIQUE(warehouse_id, product_id)`.

### 10.3. Creating Orders and Order Items Tables

```sql
CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_number VARCHAR(32) NOT NULL UNIQUE,
    customer_id BIGINT NOT NULL
        REFERENCES customers(customer_id) ON DELETE RESTRICT,
    status VARCHAR(24) NOT NULL DEFAULT 'PENDING_PAYMENT'
        CHECK (status IN (
            'PENDING_PAYMENT', 'PAID', 'PROCESSING',
            'SHIPPED', 'COMPLETED', 'CANCELLED', 'REFUNDED'
        )),
    currency CHAR(3) NOT NULL,
    subtotal_amount NUMERIC(14, 2) NOT NULL DEFAULT 0
        CHECK (subtotal_amount >= 0),
    shipping_fee NUMERIC(14, 2) NOT NULL DEFAULT 0
        CHECK (shipping_fee >= 0),
    discount_amount NUMERIC(14, 2) NOT NULL DEFAULT 0
        CHECK (
            discount_amount >= 0
            AND discount_amount <= subtotal_amount
        ),
    total_amount NUMERIC(14, 2) GENERATED ALWAYS AS (
        subtotal_amount + shipping_fee - discount_amount
    ) STORED NOT NULL,
    recipient_name VARCHAR(150) NOT NULL,
    recipient_phone VARCHAR(32) NOT NULL,
    shipping_address_line1 VARCHAR(200) NOT NULL,
    shipping_address_line2 VARCHAR(200),
    shipping_ward VARCHAR(120),
    shipping_district VARCHAR(120),
    shipping_city VARCHAR(120) NOT NULL,
    shipping_postal_code VARCHAR(20),
    shipping_country_code CHAR(2) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE order_items (
    order_item_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL
        REFERENCES orders(order_id) ON DELETE RESTRICT,
    line_no SMALLINT NOT NULL CHECK (line_no > 0),
    product_id BIGINT NOT NULL
        REFERENCES products(product_id) ON DELETE RESTRICT,
    sku_snapshot VARCHAR(64) NOT NULL,
    product_name_snapshot VARCHAR(200) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(14, 2) NOT NULL CHECK (unit_price >= 0),
    line_total NUMERIC(14, 2) GENERATED ALWAYS AS (
        quantity * unit_price
    ) STORED NOT NULL,
    CONSTRAINT uq_order_item_line UNIQUE (order_id, line_no)
);
```

The DDL alone does not enforce that `subtotal_amount` equals `SUM(line_total)` across lines. The order-creation use case must write line items and totals inside the same transaction, computing `subtotal` from locked values and verifying line counts/prices. Triggers or alternative patterns can be used if DBMS-maintained totals are desired, weighing complexity against transparency.

### 10.4. Creating the Payments Table

```sql
CREATE TABLE payments (
    payment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL
        REFERENCES orders(order_id) ON DELETE RESTRICT,
    provider VARCHAR(40) NOT NULL,
    provider_reference VARCHAR(120),
    idempotency_key UUID NOT NULL UNIQUE,
    amount NUMERIC(14, 2) NOT NULL CHECK (amount > 0),
    currency CHAR(3) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'PENDING'
        CHECK (status IN (
            'PENDING', 'AUTHORIZED', 'CAPTURED',
            'FAILED', 'CANCELLED', 'REFUNDED'
        )),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_payment_provider_reference
        UNIQUE (provider, provider_reference)
);
```

`UNIQUE(provider, provider_reference)` allows multiple `NULL`s by default in PostgreSQL; once `provider_reference` is populated, it cannot duplicate within the same provider. Check semantics carefully if porting to another DBMS.

`updated_at` columns with `DEFAULT` auto-populate only when `INSERT` omits a value. PostgreSQL does not automatically refresh them on `UPDATE` in this DDL; applications must set `updated_at = CURRENT_TIMESTAMP` or the team must add a documented trigger.

## 11. Indexes and Supported Queries

Indexes must not be added simply because a column exists. They must map to concrete queries.

### 11.1. Assumed Query Workload

| Code | Business Query | Relative Frequency | Supporting Index |
| --- | --- | --- | --- |
| Q1 | Look up customer by email at login. | High | `UNIQUE customers(email)`. |
| Q2 | List latest orders for a customer. | High | `orders(customer_id, created_at DESC)`. |
| Q3 | Staff inspect open pending orders. | High | Partial index on `created_at` for open statuses. |
| Q4 | Open line item details of an order. | High | `UNIQUE(order_id, line_no)` leading with `order_id`. |
| Q5 | Find orders containing a product. | Medium | `order_items(product_id)`. |
| Q6 | View payment attempt history for an order. | Medium | `payments(order_id, created_at DESC)`. |
| Q7 | Look up customer's saved addresses. | Medium | `customer_addresses(customer_id)`. |

### 11.2. Creating Workload-Based Indexes

```sql
CREATE INDEX idx_orders_customer_created
ON orders (customer_id, created_at DESC);

CREATE INDEX idx_orders_open_created
ON orders (created_at)
WHERE status IN ('PENDING_PAYMENT', 'PROCESSING');

CREATE INDEX idx_order_items_product
ON order_items (product_id);

CREATE INDEX idx_payments_order_created
ON payments (order_id, created_at DESC);
```

Do not add a separate index on `order_items.order_id` because `UNIQUE(order_id, line_no)` already creates an index leading with `order_id` in PostgreSQL. Avoid adding a standalone index on `orders.customer_id` if the composite index above already satisfies customer lookups.

### 11.3. Verification

After loading representative data, run `EXPLAIN (ANALYZE, BUFFERS)` in PostgreSQL to verify:

- Does the query use the expected index?
- Are estimated rows close to actual rows?
- Are there large sorts or scans?
- Do index lookups trigger excessive heap fetches?
- Did `SELECT` speed up without degrading `INSERT`/`UPDATE` unacceptably?

## 12. Justifying Design Decisions

A complete data dictionary explains not just "what columns were created," but also "why these choices were made." The table below illustrates rationale for the case study.

| Decision | Rationale | Trade-Offs / Limits | When to Revisit? |
| --- | --- | --- | --- |
| Use a relational database for orders and payments | Rich relationships, foreign keys, constraints, and coordinated transactions. | Joins and migrations need governance; distributed scaling adds complexity. | When workload/scale or access patterns shift dramatically. |
| Use surrogate `BIGINT` identity as internal PK | Compact, stable key decoupled from mutable business codes. | Carries no business meaning; sequential IDs are guessable if exposed externally. | When distributed/multi-region or non-sequential ID generation is required. |
| Keep `UNIQUE` on email and SKU | Enforces business uniqueness in the database layer. | Unique indexes consume storage and write overhead; emails need canonicalization. | When uniqueness scopes change by tenant or region. |
| Use `NUMERIC` for money | Avoids binary floating-point error from `FLOAT`/`DOUBLE`. | Storage/compute overhead; precision/scale must be chosen carefully. | When supporting currencies with different decimal places or complex tax math. |
| Use `TIMESTAMPTZ` for instants | Stores points in time with clear timezone semantics. | Application must format in user timezones. | When storing calendar dates rather than instants, e.g., birthdates or effective dates. |
| Separate `order_items` from `orders` | Multiple lines per order; avoids header duplication and enables per-line queries. | Requires joins and transactions during order creation. | When whole-aggregate reads dominate and caching/read models fit better. |
| Snapshot name/SKU/price in `order_items` | Preserves purchase-time truth. | Duplicates catalog attributes; must separate snapshots from live master data. | When legal/business rules demand full catalog/tax/promo version tracking. |
| Snapshot shipping address in `orders` | Profile addresses can change after purchase. | Duplicates personal data and increases security/retention scope. | When full address history or split-shipment models are required. |
| Generated `line_total` and `total_amount` | Prevents writing computed figures that drift from inputs. | Does not replace cross-row sum checks; syntax is DBMS-dependent. | When pricing formulas change or multi-tax/fee structures arise. |
| `inventory` keeps `on_hand` and `reserved` | Derives `available` without redundant column storage. | Needs transactions and atomic updates; single-warehouse model. | When multi-warehouse, lot, serial, or timed reservations are added. |
| FKs use `ON DELETE RESTRICT` | Protects order and payment history from cascading wipes. | Requires soft-deactivation/hiding workflows instead of hard deletes. | When legal deletion/anonymization policies exist and dependencies are handled. |
| Multiple `payment` attempts per order | Retries/failures never overwrite earlier attempt history. | Needs idempotency and rules to pick successful payments. | When partial captures, split payments, or multi-refunds are needed. |
| Partial index for open orders | Serves operational queues targeting a small status subset. | Rows enter/leave index on status updates; queries must match predicate. | When status distributions or operational queries shift. |

### 12.1. Surrogate Keys vs. Natural Keys

A natural key carries business meaning—such as email, SKU, or order number. A surrogate key is a technical identifier without business meaning, such as `customer_id`.

Designs frequently use both:

- Surrogate key as internal PK and FK.
- Natural key with a `UNIQUE` constraint enforcing business rules.

Emails can change, SKUs can be restructured under catalog policies, and order numbers can change formats. Using them as PKs causes business renames to cascade across every FK.

### 12.2. Why Use `NUMERIC` for Money?

`FLOAT`/`DOUBLE` represent real numbers in binary floating point, which cannot exactly represent decimal fractions like `0.1`. For money, accumulated drift breaks reconciliation.

`NUMERIC(14,2)` provides 12 integer digits and 2 fractional digits. That fits a specific example domain; systems must pick precision/scale based on maximum amounts, currency minor units, and rounding rules. Never assume every currency uses two decimal places.

### 12.3. Why Not Store `available_quantity`?

Persisting `on_hand_quantity`, `reserved_quantity`, and `available_quantity` creates risk that an update modifies one column and forgets another, yielding contradictory data. Storing the two base counts and computing their difference avoids drift.

If read optimization demands caching or a materialized column, document which columns are authoritative, update mechanisms, checks, and rebuild procedures for drift.

### 12.4. Why Use Historical Snapshots?

Catalogs represent current truth, whereas orders are evidence of past transactions. Storing only `product_id` and reading current name/price on display causes historical invoices to mutate whenever the catalog updates.

Snapshots fit finalized prices, SKUs, product names, and shipping addresses. Never snapshot every attribute mechanically; retain only what is required to reconstruct transactions, reconcile finances, or satisfy compliance.

## 13. Referential Integrity and Deletion Policies

Foreign keys ensure child rows reference valid parent rows. Parent deletion/update behavior must align with business lifecycles.

| Behavior | Meaning | Typical Use Cases |
| --- | --- | --- |
| `RESTRICT`/`NO ACTION` | Blocks deleting parent row while child rows reference it. | Orders, payments, historical data that must be kept. |
| `CASCADE` | Deletes child rows when parent row is deleted. | Purely dependent data with no standalone lifecycle. |
| `SET NULL` | Sets child FK to `NULL` when parent row is deleted. | Optional references where history stays even after unlinking. |
| `SET DEFAULT` | Resets FK to default value if valid. | Rare; requires a valid fallback target row. |

In the case study:

- Never delete customers with existing orders; deactivate accounts with `is_active`.
- Never delete products referenced by orders; set `is_active = false`.
- Never delete orders with `order_items` or `payments`.
- Addresses in `customer_addresses` can be hidden/retired; snapshots inside `orders` stay protected per retention.

### 13.1. Soft Delete Is Not a Universal Cure

Soft delete uses columns like `deleted_at` or `is_active` to mark records inactive. It preserves history and allows undoing mistakes, yet introduces trade-offs:

- Queries must filter active records properly.
- `UNIQUE` constraints may need partial unique indexes if retired values can be reused.
- Personal data may still require hard erasure or anonymization under privacy rules.
- Large tables accumulating inactive rows may need archiving, partitioning, or retention sweeps.

Distinguish discontinuing a product, suspending an account, fulfilling data-subject deletion requests, and purging expired records under retention policies—they are distinct operations.

### 13.2. Database Constraints vs. Application Validation

Enforce core data integrity inside the database whenever possible:

- `NOT NULL` for mandatory fields.
- `CHECK` for simple value domains.
- `UNIQUE` for non-duplicate identifiers.
- `FK` for referential integrity.
- Generated columns for intra-row formulas.

Applications still handle user-friendly error messages, status transitions, cross-table rules, authorization, and external side effects. Application validation alone cannot replace DB constraints because multiple clients or batch jobs can write concurrently.

For instance, the DB can ensure `payment.amount > 0` and `order_id` exists, while the rule that `payment.currency` matches `orders.currency` and `payment.amount` matches the requested charge must be validated in the transaction/use case. Likewise, `product.currency` must match the order's currency before locking prices.

## 14. Sample Queries to Validate the Model

The queries below verify whether the data dictionary supports the stated access patterns.

### 14.1. Finding a Customer by Email

```sql
SELECT customer_id, full_name, is_active
FROM customers
WHERE email = 'buyer@example.test';
```

Email is `Confidential`. Avoid logging real customer emails in query logs or public documentation unnecessarily.

### 14.2. Listing Latest Orders for a Customer

```sql
SELECT
    order_number,
    status,
    total_amount,
    currency,
    created_at
FROM orders
WHERE customer_id = 10001
ORDER BY created_at DESC
LIMIT 20;
```

The composite index on `(customer_id, created_at)` supports filtering by customer and returning newest orders first. Verify via execution plans over representative data.

### 14.3. Viewing Order Line Details

```sql
SELECT
    line_no,
    sku_snapshot,
    product_name_snapshot,
    quantity,
    unit_price,
    line_total
FROM order_items
WHERE order_id = 50001
ORDER BY line_no;
```

`UNIQUE(order_id, line_no)` supplies an index leading with `order_id`, fitting lookups of an order's lines sorted by `line_no`.

### 14.4. Computing Sellable Quantity

```sql
SELECT
    product_id,
    on_hand_quantity - reserved_quantity AS available_quantity
FROM inventory
WHERE product_id = 9001;
```

Display counts can be cached if slight staleness is acceptable, yet stock reservation decisions must rely on atomic updates against the authoritative source.

## 15. Sample Transaction: Creating an Order and Reserving Stock

An order creation flow typically includes:

1. Validating customer, products, prices, and currency.
2. Creating the order header with address snapshots.
3. Reserving stock for each product.
4. Creating `order_items` with SKU/name/price snapshots.
5. Computing subtotal from `line_total` and updating the order.
6. Committing if all steps succeed; rolling back if any mandatory step fails.

### 15.1. Conditional Inventory Reservation

Single-product update example in PostgreSQL:

```sql
UPDATE inventory
SET reserved_quantity = reserved_quantity + $1,
    updated_at = CURRENT_TIMESTAMP
WHERE product_id = $2
  AND on_hand_quantity - reserved_quantity >= $1;
```

The application must verify affected row count equals 1. If it is 0, the product does not exist or lacks sufficient available stock; the transaction must roll back. Never read available stock first and then run an unconditional update, as concurrent requests can modify stock in between.

Reservation lifecycle must be documented alongside the dictionary and use cases:

- On reservation: increment `reserved_quantity` if sufficient available stock exists.
- On pre-shipment cancellation: decrement `reserved_quantity`.
- On shipment dispatch: decrement both `on_hand_quantity` and `reserved_quantity` in the same transaction.
- Every operation must verify updated row counts and ensure `reserved_quantity` remains non-negative and never exceeds `on_hand_quantity`.

The current model stores only aggregate quantities. If auditing individual receipts, dispatches, and adjustments is required, add an `inventory_movements` table with `movement_id`, `product_id`, `quantity_delta`, `movement_type`, `reference_id`, `created_at`, and `actor`; never rely on `updated_at` as a substitute for movement history.

### 15.2. Transaction Pseudocode

```text
BEGIN;

INSERT INTO orders (...)
VALUES (...)
RETURNING order_id;

-- For each product, ordered by ascending product_id:
UPDATE inventory
SET reserved_quantity = reserved_quantity + quantity
WHERE product_id = product_id_input
  AND on_hand_quantity - reserved_quantity >= quantity;
-- If UPDATE does not affect exactly 1 row: ROLLBACK.

INSERT INTO order_items (...);
-- Repeat for remaining lines.

UPDATE orders
SET subtotal_amount = sum_of_line_totals,
    shipping_fee = agreed_shipping_fee,
    discount_amount = agreed_discount
WHERE order_id = created_order_id;

COMMIT;
```

This pseudocode illustrates the sequence; placeholders and input variables must use prepared statements in application code. All database steps share one transaction. For multi-product orders, process products in consistent `product_id` order to reduce deadlock risk, while still implementing deadlock/retry handling.

### 15.3. Calling the Payment Gateway Outside the Transaction

Never hold a transaction open waiting for a provider's HTTP response. Instead:

1. Create a `PENDING` payment attempt and commit.
2. Call the provider using a stable idempotency key.
3. Receive the response or handle ambiguous timeouts.
4. Update payment status and order status in a short transaction.
5. On retries, reuse the same idempotency key for the same logical action and reconcile when outcomes are unclear.

In production systems, an outbox/event worker ensures payment initiation requests are never lost between database commit and message dispatch. If adding an outbox, document that table in both the ER model and data dictionary rather than leaving undocumented components.

## 16. Data Quality Checks and Documentation Consistency

The data dictionary should map directly to verifiable quality rules.

### 16.1. Data Quality Matrix

| Rule | Where Checked? | Example |
| --- | --- | --- |
| Non-duplicate email | `UNIQUE` + app normalization | No two customers share a canonical email. |
| Non-duplicate SKU | `UNIQUE` | Each SKU belongs to one product. |
| Non-negative price | `CHECK` | `unit_price >= 0`. |
| Positive purchase quantity | `CHECK` | `quantity > 0`. |
| Valid inventory bounds | `CHECK` + conditional `UPDATE` | `reserved <= on_hand`. |
| Order line has order and product | `FK` + `NOT NULL` | Zero orphan `order_item` rows. |
| No duplicate payment attempts on retry | `UNIQUE idempotency_key` | Same request key never creates two logical attempts. |
| Order subtotal matches lines | Transaction/use-case reconciliation | `subtotal = SUM(line_total)`. |
| Consistent currency | Business validation in transaction | Payment currency matches order currency per rules. |
| Valid status transitions | State machine / service rule | Never jump from `CANCELLED` to `SHIPPED` outside policy. |

### 16.2. Reconciling the Dictionary Against DDL

Before handoff, check both directions:

- Every column in DDL has a dictionary entry.
- Every entry in the dictionary exists in DDL or is explicitly marked derived/business-only.
- Data types, precision, lengths, and nullability match.
- Defaults in documentation match DDL defaults.
- `PK`, `FK`, `UNIQUE`, `CHECK`, and generated expressions are fully described.
- Indexes record names, columns, order, and predicates.
- Sample values do not violate constraints.
- Dictionary defines every status/code list.
- Snapshots and live master data are clearly distinguished.

### 16.3. Reconciling the ER Model Against Foreign Keys

For every relationship line on the ER diagram, verify:

1. A corresponding `FK` exists, or it is documented as a logical cross-service link.
2. Cardinality and optionality are explicit.
3. `ON DELETE`/`ON UPDATE` policies are specified.
4. Child-side indexes exist where workload demands.
5. Rationale exists if physical FKs are omitted (e.g., cross-service boundaries).

Never draw a relationship on an ER diagram and silently omit its FK in DDL without explanation.

## 17. Security, Access Control, and Retention

Data dictionaries help surface sensitive fields so access controls and lifecycles can be designed appropriately.

### 17.1. Role-Based Access

| Role | Typical Privileges | Restrictions |
| --- | --- | --- |
| Customer API | Read own customer profile/orders; submit purchase requests. | Cannot read other customers' data or directly mark payments paid. |
| Order service | Create/update `orders` and `order_items` per business logic. | Permitted status transitions only. |
| Payment worker | Create/read payment attempts and record provider outcomes. | Cannot read/write unrelated profile fields. |
| Catalog manager | Manage `products` and current catalog prices. | Cannot edit locked price snapshots in historical orders. |
| Analyst | Read aggregated or masked datasets. | No default access to raw emails or addresses. |
| DBA/operator | Manage schemas, backups, restores, and operations. | Audited access to sensitive data per policy. |

### 17.2. Logs and Sensitive Data

- Never log passwords, payment tokens, secrets, or CVVs.
- Mask emails, phone numbers, and addresses in logs unless full values are strictly needed.
- Restrict read privileges on `customer_addresses` and order shipping snapshots.
- Encrypt data in transit and at rest per policy.
- Use synthetic or masked data in test environments.

### 17.3. Retention and Deletion / Anonymization

Retention must be defined per data category, purpose, legal mandate, and reconciliation need. Never apply one blanket retention window to all tables.

For instance, payment and order records may require multi-year accounting retention, whereas customer profiles may require deactivation or anonymization once no longer needed. When anonymizing a customer, assess whether name/address/phone snapshots inside historical orders still constitute personal data.

Data dictionaries should note retention classes or link to data governance policies, owners, and deletion workflows. Never purge records solely based on an `is_active` flag.

## 18. Design Decision Record (ADR) Template

Every significant decision deserves a concise record so reviewers grasp context and trade-offs.

```markdown
# ADR-004: Storing Product and Address Snapshots on Orders

## Status
Accepted

## Context
Product names, SKUs, prices, and customer addresses can change after an order is placed.
Orders must accurately reproduce the exact terms confirmed at purchase time.

## Decision
Keep product_id for catalog references while storing sku_snapshot,
product_name_snapshot, and unit_price in order_items.
Store recipient and shipping address snapshots directly on orders.

## Alternatives Considered
- Store only IDs and read current data from catalog/customer profiles.
- Create separate immutable version tables for products and addresses.

## Consequences
Increases storage footprint and duplicates values, yet preserves transaction history.
Snapshots must be protected and governed under appropriate retention rules.

## Re-Evaluation Triggers
When multi-tax breakdowns, split shipments, or full version auditing are required.
```

ADRs do not replace data dictionaries. ADRs explain rationale and consequences; dictionaries specify concrete structures, meanings, and rules.

## 19. Workflow for Completing the Exercise

A team can finalize a data dictionary in sequence:

1. Read requirements and highlight business nouns as candidate entities.
2. Document verbs/relationships and cardinalities.
3. Identify business keys, surrogate keys, and uniqueness rules.
4. Choose attributes, data types, precision/length, and nullability.
5. Specify `PK`, `FK`, `UNIQUE`, `CHECK`, defaults, and generated fields.
6. Separate live master data from historical snapshots.
7. Identify access patterns and propose indexes.
8. Write DDL targeting a specific DBMS.
9. Reconcile every field between the dictionary and DDL.
10. Write ADRs for decisions carrying notable trade-offs.
11. Validate transactions, concurrency, and cross-table rules.
12. Review security, retention, backups, and ownership.
13. Have business reviewers validate terminology and technical reviewers validate implementation.
14. Version-control the dictionary alongside schema migrations.

### 19.1. Compact Table Template for New Tables

| Table | Column | Business meaning | Type | Nullable | Default | PK/FK/Unique/Check | Example | Sensitivity | Owner |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| | | | | | | | | | |

### 19.2. Decision Rationale Template

| Field | Content to Record |
| --- | --- |
| ID & Title | ADR code and decision title. |
| Status | `Proposed`, `Accepted`, `Deprecated`, or `Superseded`. |
| Context | Problem, requirements, and assumptions. |
| Decision | Selected design, concrete enough to implement. |
| Alternatives | Options considered. |
| Rationale | Supporting criteria and evidence. |
| Consequences | Benefits, costs, risks, and limits. |
| Re-evaluation triggers | Workload or requirement shifts prompting review. |

### 19.3. Submission Evaluation Rubric

| Criterion | Suggested Weight | Passing Indicators |
| --- | ---: | --- |
| Business alignment | 20% | Entities, relationships, statuses, and snapshots reflect requirements. |
| Data dictionary completeness | 25% | Includes types, nullability, defaults, keys, constraints, meanings, and sensitivity. |
| ER/DDL consistency | 20% | FKs, cardinalities, types, and constraints match documentation. |
| Design rationale | 20% | States reasons, alternatives, trade-offs, and review triggers. |
| Operations & quality | 15% | Includes workload indexes, security, retention, and quality checks. |

Weights are guidelines for instructors. Solutions may diverge from the case study model if choices are substantiated and meet business requirements.

## 20. Common Mistakes When Building a Data Dictionary

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Listing only column names and types | Readers miss semantics and business rules. | Add business definitions, examples, owners, and sensitivity. |
| Omitting `NULL`/defaults | Developers and testers interpret missing values differently. | Explicitly specify nullability, defaults, and `NULL` meaning. |
| Using `FLOAT` for money | Introduces decimal rounding errors. | Use `NUMERIC`/`DECIMAL` with suitable precision. |
| Using timestamps without timezone clarity | Reports and chronological sorting break. | Separate `DATE` from `TIMESTAMPTZ`; define timezone conventions. |
| Failing to separate internal IDs and business codes | Keys mutate with business policy changes. | Use surrogate PKs with unique constraints on natural keys. |
| Storing only `product_id` on order lines | Historical prices/names drift with catalog edits. | Snapshot fields needed to reproduce transactions. |
| Storing redundant computed columns without canonical source | Totals drift out of sync. | Use generated columns or governed transactional updates/reconciliation. |
| Omitting code lists/status transitions | Services invent divergent status values. | Document glossary, `CHECK`, and transition rules. |
| Drawing FKs on ER yet omitting them in DDL | Database fails to enforce documented relationships. | Reconcile ER, dictionary, and DDL. |
| Indexing every column | Increases write overhead, storage, and maintenance. | Tie indexes to query workloads and verify plans. |
| Omitting `ON DELETE` rules | Unintended cascading wipes or unexpected blocks. | Explicitly justify `RESTRICT`/`CASCADE`/`SET NULL`. |
| Omitting sensitivity labels | Sensitive fields leak via permissions, logs, or backups. | Classify sensitivity and retention. |
| Not updating dictionary after migrations | Documentation diverges from production schema. | Update dictionary within the same change review. |

## 21. Applied Exercises with Solutions

### Exercise 1 — Choosing a Primary Key

A customer has an email address that can change. Should email serve as the PK of `customers`?

**Answer:** Usually no. Use `customer_id` as a stable surrogate PK and apply `UNIQUE` to canonical email to enforce uniqueness.

### Exercise 2 — Monetary Data Types

Product prices must be exact down to the smallest currency unit. Should you use `FLOAT` or `NUMERIC`?

**Answer:** `NUMERIC`/`DECIMAL` with precision and scale matched to the value domain. `FLOAT` uses binary representation and is unsuitable by default for amounts needing exact decimal math.

### Exercise 3 — `NULL` and Defaults

A customer has not supplied a phone number. Should you store `0`, empty string `''`, or `NULL`?

**Answer:** `NULL`, if convention defines it as absent phone number. `0` and empty strings do not accurately represent missing data.

### Exercise 4 — Price Snapshots

Catalog prices change after a customer places an order. Why does `order_items` still need `unit_price`?

**Answer:** `unit_price` captures the price locked at purchase time; current prices in `products` can fluctuate. Snapshots preserve history and enable reconciliation.

### Exercise 5 — Address Relationships

A customer updates their default address after placing an order. Should `orders` reference only `address_id`?

**Answer:** Not if purchase-time delivery destinations must be preserved. Store address snapshots directly on `orders`; `address_id` can optionally remain for source tracing, never as a substitute for snapshots.

### Exercise 6 — Inventory Contention

One request reads `available = 2`, another reads `2`, and both attempt to sell `2`. How do you prevent overselling?

**Answer:** Use a conditional `UPDATE` inside a transaction that increments `reserved` only when `on_hand - reserved >= quantity`, checking affected row counts rather than relying on prior reads.

### Exercise 7 — Unique Default Address

Each customer may have at most one default address. Can `UNIQUE(customer_id, is_default)` enforce this?

**Answer:** No—it breaks when a customer holds multiple addresses with `is_default = false`, since uniqueness would allow only one `false` row. A partial unique index on `customer_id` where `is_default = true` works better in PostgreSQL.

### Exercise 8 — Payment Attempts

An order's payment fails and is retried. Should you overwrite the existing payment row back to `PENDING`?

**Answer:** No, if reconciliation history is required. Insert a new payment attempt with its own `payment_id` and `idempotency_key`, keeping the prior attempt as `FAILED`.

### Exercise 9 — Idempotency

A client times out after sending a payment request. Why is an idempotency key needed?

**Answer:** The client does not know whether the provider processed the request. Retrying with the same key lets the provider recognize the same logical operation and avoid double-charging per supported semantics.

### Exercise 10 — Generated Columns

`line_total` always equals `quantity` multiplied by `unit_price`. Why might a generated column fit here?

**Answer:** The value derives strictly from columns on the same row, preventing bugs where an app updates `quantity`/`unit_price` and forgets to update `line_total`. Verify DBMS support for generated columns.

### Exercise 11 — Order Totals

Why can't `CHECK (total_amount = SUM(order_items.line_total))` be placed directly on an `orders` row in standard SQL?

**Answer:** Standard `CHECK` constraints evaluate expressions on the current row only, not aggregations across multiple rows or other tables. Compute inside transactions, triggers, or equivalent mechanisms.

### Exercise 12 — `ON DELETE`

Should `ON DELETE CASCADE` link `customers` down to `orders`?

**Answer:** Not when order history and financial reconciliation must be retained. `RESTRICT` combined with account deactivation/anonymization policies prevents cascading wipes of transaction history.

### Exercise 13 — Indexes

Querying newest orders by `customer_id` runs frequently. Which index is worth testing?

**Answer:** A composite B-tree on `(customer_id, created_at DESC)`. Always verify with execution plans and measure write/storage overhead before keeping it.

### Exercise 14 — Dictionary and DDL Divergence

The data dictionary marks `phone` `NOT NULL`, while DDL permits `NULL`. What kind of defect is this?

**Answer:** Documentation-schema inconsistency. Confirm the true business rule and update either the dictionary or DDL via a reviewed migration.

### Exercise 15 — Design Rationale

The team chose to store snapshots of product name, price, and shipping address on orders. Name two benefits and two trade-offs.

**Suggested answer:** Benefits: reproduces purchase-time transaction details accurately; unaffected by catalog/profile changes. Trade-offs: duplicates data and consumes storage; snapshots may contain personal data requiring protection and retention rules. Document authoritative sources and lifecycle policies.

## Key Takeaways

**A data dictionary is the contract binding business requirements, logical design, and physical schema.** Every entry should explain what a table/column means, its data type, whether `NULL` is allowed, its default, protecting keys/constraints, valid examples, and sensitivity level.

To complete the documentation, start from requirements and access patterns; identify entities, relationships, keys, and rules; build the dictionary, write DDL, and reconcile bidirectionally. Every major decision should state rationale, alternatives, trade-offs, and triggers for re-evaluation.

In the case study, the relational model protects relationships and transactions; snapshots preserve order history; `NUMERIC` stores money accurately; `CHECK`/`UNIQUE`/`FK` enforce invariants; and indexes follow actual query workloads. **A strong design does more than run today—it explains its data, protects its rules, and remains operable, testable, and maintainable throughout the system's lifecycle.**
