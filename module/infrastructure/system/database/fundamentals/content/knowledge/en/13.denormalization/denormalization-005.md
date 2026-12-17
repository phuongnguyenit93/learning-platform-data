# Snapshots of Prices, Addresses, and Information at Transaction Time

A customer buys a water purifier for **3,000,000 VND** and requests delivery to **12 Hoa Mai Street, District A**. One month later, the store raises the product price to **3,500,000 VND**; the customer moves and updates their default address in their account.

If the system views the old order by always joining to the **current price and address**, the invoice might unexpectedly display **3,500,000 VND** and a different delivery location. Both pieces of information are wrong relative to the **agreement at order placement time**, even though current product and customer data remain accurate.

A common solution in relational design is storing a **business snapshot** at the exact moment the event occurs: finalized unit price, confirmed shipping address, product name on the document, and any details needed to reproduce the transaction. This is a form of **intentional denormalization**: certain values are stored redundantly—not to arbitrarily reduce `JOIN`s, but to protect **historical meaning**.

This lesson belongs to the **Denormalization** chapter of database fundamentals. The content connects relational modeling, keys and integrity constraints with SQL, transactions, choosing data capture timing, concurrency control, reporting, and operational principles.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish between **current information**, **snapshots at business event time**, and **change history over time**.
- Explain why prices, addresses, product names, or recipient details on an order should not depend entirely on mutable source records.
- Choose **attributes to capture**, **capture point in time**, and **authoritative data sources** for specific requirements.
- Design relational tables containing foreign keys to source entities **while simultaneously** storing historical values to be preserved.
- Use SQL transactions, constraints, and idempotency principles to prevent missing, wrong, or inconsistent snapshots.
- Consider trade-offs in storage, write costs, error corrections, privacy, taxes, currency, and traceability.

## 2. Intentional Denormalization Differs from Arbitrary Data Copying

### 2.1. Normalized Design Usually Stores One Value at the Authoritative Place

Suppose initially the system has:

```text
customers(customer_id, full_name, default_address_id, ...)
customer_addresses(address_id, customer_id, recipient_name, street, city, ...)
products(product_id, sku, product_name, current_price, ...)
orders(order_id, customer_id, placed_at, ...)
order_items(order_id, line_no, product_id, quantity, ...)
```

When displaying the product name on an order, the application joins `order_items.product_id` to `products.product_name`. When displaying the shipping address, the application joins to the default address in the customer's profile.

This design fits the question **"What are the current product name and default address?"** However, it does not necessarily fit **"Under what name, at what price, and to where was this product sold when this order was placed?"**

A foreign key guarantees the referenced record has a valid relationship. It **does not freeze mutable columns** in the referenced record.

### 2.2. One Piece of Information, Two Meanings Over Time

| Data | Current value | Value at the order |
|---|---|---|
| Product name | Name used in the catalog today. | Name/description the customer saw when confirming the order, if required on documents. |
| Product price | Current selling price, changeable per policy. | Unit price actually accepted by both parties in the transaction. |
| Customer address | Latest contact or default shipping address. | Specific shipping address confirmed for that order. |
| Recipient name | Default recipient info today. | Recipient name designated for that delivery. |
| Tax rate and fees | Current fee schedule and tax rules. | Tax/fees computed and recorded for the transaction under applicable regulations. |
| SKU / business code | Item code changeable per catalog management. | Item code that appeared on the order line or document, if needed for reconciliation. |

**These are not merely two identical copies.** Once an order is confirmed, `unit_price_at_order` is an attribute of the **transaction line**, whereas `current_price` is an attribute of the **product at the current time**. They have **different semantics and lifecycles**.

### 2.3. Distinguishing Copying Purposes

| Storage approach | Primary purpose | Must update when source changes? |
|---|---|---|
| **Business snapshot** | Reproduce finalized facts of a business event. | Usually **no**; corrections must follow a separate workflow. |
| **Cache** | Speed up access to frequently used data. | Usually yes; needs refresh/invalidation mechanisms. |
| **Derived aggregate column** | Fast reading of a calculation like line sums. | Yes, or must recompute per explicit rules. |
| **Read replica** | Distribute read load or provide availability. | Yes, via replication; may lag. |
| **Version history** | Query effective values across multiple points in time. | Append new versions, keep/manage old versions. |

Do not call every duplicated column a "snapshot." **A snapshot intentionally preserves information meaningful at a business milestone**, whereas adding copies purely for fast reads solves a different synchronization problem.

## 3. End-to-End Scenario: Price and Address Change After Ordering

### 3.1. Business Timeline

Suppose customer `C101` orders product `P501`:

| Date / milestone | Event | Current catalog price | Current default address |
|---|---|---:|---|
| 08/11/2026 | Customer views product, order not placed yet. | 3,000,000 VND | 12 Hoa Mai Street, District A |
| 09/11/2026 | Customer accepts price, address, and **confirms order O9001**. | 3,000,000 VND | 12 Hoa Mai Street, District A |
| 16/11/2026 | Store raises price for new orders. | 3,500,000 VND | 12 Hoa Mai Street, District A |
| 25/11/2026 | Customer edits default address in account. | 3,500,000 VND | 78 Binh An Street, District B |
| 15/12/2026 | Staff reviews order O9001. | 3,500,000 VND | 78 Binh An Street, District B |

Required result when viewing order `O9001`:

- **Finalized price:** `3,000,000 VND`, not the current price.
- **Address on the order:** `12 Hoa Mai Street, District A`, not the edited default address.
- **Current product info:** still viewable via foreign key if staff need catalog cross-referencing.
- **Actual delivery log:** may differ from placement address if the customer requested a delivery change through an authorized workflow; do not silently mutate the original snapshot.

### 3.2. Snapshots Do Not Appear Automatically via JOIN

Initial model diagram:

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : "places"
    CUSTOMERS ||--o{ CUSTOMER_ADDRESSES : "manages"
    ORDERS ||--|| ORDER_SHIPPING_SNAPSHOTS : "locks address"
    ORDERS ||--|{ ORDER_ITEMS : "contains"
    PRODUCTS ||--o{ ORDER_ITEMS : "purchased in"

    CUSTOMERS {
        bigint customer_id PK
        string current_name
    }
    CUSTOMER_ADDRESSES {
        bigint address_id PK
        bigint customer_id FK
        string street_line
        string city
    }
    PRODUCTS {
        bigint product_id PK
        string current_sku
        string current_name
        decimal current_unit_price
        bigint price_version
    }
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        string customer_name_at_order
        string currency_code
        decimal shipping_fee_at_order
        decimal amount_due
        datetime placed_at
    }
    ORDER_SHIPPING_SNAPSHOTS {
        bigint order_id PK,FK
        bigint source_address_id FK
        string recipient_name
        string street_line
        string city
    }
    ORDER_ITEMS {
        bigint order_id PK,FK
        int line_no PK
        bigint product_id FK
        string sku_at_order
        string product_name_at_order
        decimal unit_price_at_order
        decimal discount_amount_at_order
        decimal tax_amount_at_order
    }
```

Relationships shown:

- `order_items.product_id` still links to the **current product** for internal operations.
- `order_items.sku_at_order`, `product_name_at_order`, and `unit_price_at_order` hold the **finalized details** of each line.
- `order_shipping_snapshots` stores the **per-order shipping address**, independent of customers editing their address book.
- `orders.customer_id` still identifies the customer long-term; `customer_name_at_order` only needs storing if the name on documents/orders must be preserved.

**ERD limitation:** the `ORDERS–ORDER_ITEMS` notation suggests an order must have at least one line, yet a child-to-parent FK does not prevent an order row existing without lines. That condition must be enforced by order creation/completion workflows or additional mechanisms.

## 4. Choosing the Capture Point: "When?" Matters More Than "Which Column?"

### 4.1. Not Every Business Process Uses the Same Moment

A typical purchase sequence has milestones:

```mermaid
flowchart LR
    A["View product"] --> B["Create cart"]
    B --> C["Receive quote"]
    C --> D["Confirm order"]
    D --> E["Payment confirmed"]
    E --> F["Warehouse pick / handover"]
    F --> G["Delivery completed"]
```

Distinguish:

| Milestone | Data usually captured | Nature |
|---|---|---|
| View product page | Reference price, reference stock. | Subject to change; usually **not yet a transaction commitment**. |
| Create cart | Product, intended quantity. | Usually allowed to update. |
| Accept quote | Proposed price/promotion policy, validity period. | May need quote ID/version. |
| **Confirm order** | Agreed unit price, quantity, discount, delivery address, recipient. | The **order snapshot freeze point** if business rules specify it. |
| Issue invoice | Buyer details, document type, tax, and invoice amounts. | May be a **separate document snapshot**, per applicable regulations. |
| Handover to carrier | Recipient and delivery location handed to carrier. | May create a **shipping snapshot** if address was adjusted post-order. |

**Capturing too early** turns cart prices into finalized prices before an agreement exists. **Capturing too late** pulls newer prices/addresses, losing what the customer previously agreed to.

Explicitly state in API and model contracts: `unit_price_at_order` is the price **when the customer confirms a valid order**, not when staff open the admin screen or upon delivery.

### 4.2. Naming Columns to Express Temporal Semantics

Column names should tell readers whether a field is current or finalized:

| Unclear name | Suggested name | Meaning |
|---|---|---|
| `price` | `current_unit_price` in Products | Current catalog price of the product. |
| `price` | `unit_price_at_order` in OrderItems | Unit price finalized on the order line. |
| `name` | `product_name_at_order` | Product name on the order as of freeze time. |
| `address` | `shipping_address_at_order` or snapshot table | Delivery address confirmed by customer at placement. |
| `tax` | `tax_amount_at_order` plus required policy data | Tax amount on the transaction per applied rules. |

A foreign key to current data remains useful, but **must not be used instead of historical values when business rules demand finalized values**.

### 4.3. "Occurrence Time" Can Involve Two Kinds of Time

In some systems, distinguish:

- **Effective business time:** when the order was confirmed, the price took effect, or delivery actually happened.
- **System recorded time:** when the event was stored in the DBMS, possibly later due to batch ingestion, network loss, or synchronization.

Example: a customer orders at 22:58, yet an offline system syncs at 23:10. Reports by **actual order time** may differ from reports by **record receipt time**.

If both timestamps matter, store `placed_at` and `recorded_at` separately per business definition. For absolute points in time, `TIMESTAMPTZ` (PostgreSQL) or consistent UTC representation is helpful; invoice display dates also depend on local time zones and legal rules.

**A business data snapshot is not the same as transaction "snapshot isolation."** One is stored finalized values; the other is a DBMS mechanism providing transactions a consistent view per isolation level.

## 5. SQL Design for Price and Address Snapshots

The following examples use **PostgreSQL** for consistent syntax. This is a learning model, not a complete accounting, tax, payment, and shipping schema. Numeric types, constraints, and lengths must be adapted to your business, currency, and DBMS version.

### 5.1. Current Data Tables

```sql
-- PostgreSQL
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    current_name VARCHAR(160) NOT NULL
);

CREATE TABLE customer_addresses (
    address_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    recipient_name VARCHAR(160) NOT NULL,
    recipient_phone VARCHAR(30),
    street_line TEXT NOT NULL,
    city VARCHAR(120) NOT NULL,
    country_code CHAR(2) NOT NULL,
    postal_code VARCHAR(20)
);

CREATE TABLE products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    current_sku VARCHAR(50) NOT NULL UNIQUE,
    current_name VARCHAR(200) NOT NULL,
    current_unit_price NUMERIC(18, 2) NOT NULL
        CHECK (current_unit_price >= 0),
    currency_code CHAR(3) NOT NULL,
    price_version BIGINT NOT NULL DEFAULT 1
        CHECK (price_version > 0),
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);
```

Notable points:

- `current_name` and `current_unit_price` describe **current values**, which can change.
- `price_version` is only useful if **every price-changing path** increments the version by the same rule. It does not auto-increment simply because the column has `DEFAULT 1`.
- `customer_addresses` is the current address book; addresses can be edited. Having the same `address_id` does not make its column contents immutable.
- `currency_code` requires a unified currency policy, typically backed by a managed catalog. `CHAR(3)` alone does not guarantee the code is real or compatible with products and orders.

### 5.2. Orders Table and Finalized Values

```sql
-- PostgreSQL
CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    request_key VARCHAR(80) NOT NULL,
    customer_name_at_order VARCHAR(160) NOT NULL,
    currency_code CHAR(3) NOT NULL,
    shipping_fee_at_order NUMERIC(18, 2) NOT NULL
        CHECK (shipping_fee_at_order >= 0),
    amount_due NUMERIC(18, 2) NOT NULL
        CHECK (amount_due >= 0),
    status VARCHAR(24) NOT NULL
        CHECK (status IN ('PENDING_PAYMENT', 'PAID', 'CANCELLED')),
    placed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (customer_id, request_key)
);

CREATE TABLE order_shipping_snapshots (
    order_id BIGINT PRIMARY KEY REFERENCES orders(order_id),
    source_address_id BIGINT NULL
        REFERENCES customer_addresses(address_id) ON DELETE SET NULL,
    recipient_name VARCHAR(160) NOT NULL,
    recipient_phone VARCHAR(30),
    street_line TEXT NOT NULL,
    city VARCHAR(120) NOT NULL,
    country_code CHAR(2) NOT NULL,
    postal_code VARCHAR(20)
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id BIGINT NOT NULL REFERENCES products(product_id),
    sku_at_order VARCHAR(50) NOT NULL,
    product_name_at_order VARCHAR(200) NOT NULL,
    price_version_at_order BIGINT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_at_order NUMERIC(18, 2) NOT NULL
        CHECK (unit_price_at_order >= 0),
    discount_amount_at_order NUMERIC(18, 2) NOT NULL
        CHECK (discount_amount_at_order >= 0),
    tax_amount_at_order NUMERIC(18, 2) NOT NULL
        CHECK (tax_amount_at_order >= 0),
    PRIMARY KEY (order_id, line_no),
    CHECK (
        discount_amount_at_order <= quantity * unit_price_at_order
    )
);
```

**Explanation of key and value responsibilities:**

| Field or relationship | Purpose |
|---|---|
| `orders.customer_id` | Points to current customer; serves accounts, support, and authorization. |
| `orders.customer_name_at_order` | Preserves name used on order/document if required by business rules. |
| `order_shipping_snapshots.order_id` | Ensures at most one shipping address snapshot per order in this model. |
| `order_shipping_snapshots.source_address_id` | Optional reference to source address for investigation; **do not use as the historical display address**. |
| `order_items.product_id` | Identifies canonical product via stable key. |
| `sku_at_order`, `product_name_at_order` | Preserves attributes shown when transaction was finalized. |
| `price_version_at_order` | Traces confirmed price version, if product workflows enforce versioning properly. |
| `unit_price_at_order` | Accepted unit price; not today's `products.current_unit_price`. |
| `discount_amount_at_order`, `tax_amount_at_order` | Preserves line adjustments computed at the defined milestone. |
| `amount_due`, `shipping_fee_at_order` | Final order amount/fee; must be determined and reconciled with line items. |

The model chooses **one shipping address snapshot per order**. If multi-package shipments to multiple addresses are allowed, model separate **shipments/deliveries**; do not assume one order always has one delivery address across all businesses.

**DDL limitation:** foreign key `source_address_id` verifies the source address exists, **not that it belongs to `orders.customer_id`**. The application must verify source ownership on confirmation, or design a composite foreign key/relation protecting customer scope. Likewise, FKs do not automatically guarantee at least one `order_items` row or exactly one shipping snapshot for every confirmed order.

### 5.3. Sample Order Data

Suppose at confirmation time:

| Attribute | Finalized value |
|---|---|
| `orders.order_id` | 9001 |
| `orders.customer_id` | 101 |
| `orders.customer_name_at_order` | Nguyễn Minh An |
| `orders.currency_code` | VND |
| `orders.shipping_fee_at_order` | 30,000 |
| `order_items.quantity` | 1 |
| `order_items.unit_price_at_order` | 3,000,000 |
| `order_items.discount_amount_at_order` | 100,000 |
| `order_items.tax_amount_at_order` | 0 |
| `orders.amount_due` | 2,930,000 |
| `order_shipping_snapshots.street_line` | 12 Hoa Mai Street |
| `order_shipping_snapshots.city` | District A |

Calculation in the example:

\[
\text{Amount due}
= 1 \times 3{,}000{,}000 - 100{,}000 + 0 + 30{,}000
= 2{,}930{,}000\ \text{VND}
\]

This example **assumes a pricing policy**, not a universal tax rule. In real systems, taxes, promotions, shipping fees, and rounding units must be determined by item type, region, and effective time.

After raising the product price to 3,500,000, **only `products.current_unit_price` needs to change**. Order 9001's `order_items.unit_price_at_order` and `orders.amount_due` must not be silently recomputed.

## 6. Which Transaction Should Save the Snapshot for Consistency?

### 6.1. Principle: Validate Data, Capture Snapshot, and Create Order Within a Controlled Write Scope

Logical flow when a customer clicks **Place Order**:

```mermaid
flowchart TD
    A["Receive checkout request with request key"] --> B["Verify customer, address, product, and permissions"]
    B --> C["Verify quote/price version and effective policy"]
    C --> D{"Data accepted?"}
    D -->|"No"| E["Return re-confirmation request or validation error"]
    D -->|"Yes"| F["Open transaction, lock/verify related rows"]
    F --> G["Write orders and shipping snapshot"]
    G --> H["Write all order_items and finalized amounts"]
    H --> I{"Check completeness and reconcile totals"}
    I -->|"Invalid"| J["ROLLBACK everything"]
    I -->|"Valid"| K["COMMIT"]
    K --> L["Report success only after confirmed commit"]
```

Note two things:

1. **Keep source data consistent at freeze time**, avoiding taking a product name from one version and a price from another in an uncontrolled operation.
2. **Write snapshots atomically with the order**, avoiding creating an order successfully yet missing its address or line items.

Avoid calling external payment services inside a DBMS transaction holding locks for a long duration if an alternative design is possible. Local transactions protect rows in the same DBMS; payment, shipping, or external services need dedicated orchestration, events, and retry mechanisms.

### 6.2. PostgreSQL Operation Sequence Example

Suppose the business rule is **price is locked according to a valid quote**. The application stores a quote identifier or version and re-verifies it when the customer confirms.

An operation sequence can be:

```sql
-- PostgreSQL: illustrative pattern, not a standalone runnable script.
BEGIN;

-- Verify source address belongs to the customer and read the version to capture.
SELECT address_id, recipient_name, recipient_phone,
       street_line, city, country_code, postal_code
FROM customer_addresses
WHERE address_id = :address_id
  AND customer_id = :customer_id
FOR SHARE;

-- Read product and price version to compare against accepted quote.
SELECT product_id, current_sku, current_name,
       current_unit_price, currency_code, price_version
FROM products
WHERE product_id = :product_id
  AND is_active = TRUE
FOR SHARE;

-- Application verifies the exact record was found,
-- and price version and currency match the quote.
-- If not -> ROLLBACK, ask customer to re-confirm.

-- After validating source data and computing amounts:
INSERT INTO orders (
    customer_id, request_key, customer_name_at_order,
    currency_code, shipping_fee_at_order, amount_due,
    status
) VALUES (
    :customer_id, :request_key, :confirmed_customer_name,
    :currency_code, :shipping_fee, :confirmed_amount_due,
    'PENDING_PAYMENT'
)
RETURNING order_id;

-- Application gets :new_order_id from RETURNING.
-- Insert order_shipping_snapshots from verified address data.
-- Insert each order_item from finalized price/code/name,
-- including verified discounts, taxes, and quantities.
-- Verify line count and totals before committing.

COMMIT;
```

This is an **orchestration pattern**: the two inserts for snapshots and line items are described in comments because line count varies with the cart and requires `order_id` returned from the previous statement. For multi-line products, the application must verify and lock/sync sources for **all** involved products; consistency is not guaranteed by two illustrative `SELECT`s alone.

In PostgreSQL, `FOR SHARE` on product/address rows can shield those rows from certain concurrent updates during the transaction; however, **not every pricing change mutates that exact row**, such as promotion rules in another table or an external quoting service. In such cases, control **every source participating in pricing**, or use a **versioned, time-bounded accepted quote**.

### 6.3. Displayed Price and Finalized Price Must Have a Clear Contract

A common bug:

```text
12:00  Customer views product: 3,000,000
12:03  Sales team changes price: 3,500,000
12:05  Customer clicks Place Order: client still shows 3,000,000
12:05  Server silently grabs 3,500,000 and creates order
```

The system needs a confirmed rule:

- **Price at confirmation:** server checks price version; if changed, prompt customer to re-confirm the new price.
- **Time-bounded quoted price lock:** system issues a reliably signed/identified quote with clear validity and scope, locking that exact quoted price if still valid.
- **Contract-dependent pricing:** cross-check contracts, customer segments, promotions, taxes, and effective time.

The snapshot stores the **price accepted under policy**, not blindly whatever price the client submitted. Clients can send stale or tampered data; the server must validate sources and compute under authoritative rules.

### 6.4. Preventing Duplicate Snapshots on Retries

`UNIQUE (customer_id, request_key)` in `orders` blocks two rows with the same request key for one customer. Yet the system must properly handle:

- **First `COMMIT` succeeded, response lost:** retry must retrieve the saved order and snapshot; do not create a new order.
- **First attempt failed and rolled back:** retry may proceed per policy after checking whether the quote is still valid.
- **Two concurrent requests with the same request key:** the unique constraint ensures only one order writes under that key; the app must catch and handle contention errors without double-charging fees or inventory.
- **Old request key reused for a different cart:** store or compare a business payload fingerprint to reject improper reuse.

**Idempotency** and **snapshots** reinforce each other: one business confirmation must correspond to **one consistent set of historical values**, even if the same request is retried multiple times.

### 6.5. Which SQL Constraints Protect What, and What Do They Miss?

| Rule | Available mechanism | Limitation |
|---|---|---|
| Orders and lines have valid keys | PK/FK | Does not verify price semantics accepted by the customer. |
| Positive quantity, non-negative price | `CHECK`, `NOT NULL` | Does not know whether discount/tax policy was applied accurately. |
| Same customer cannot create two orders with same request key | `UNIQUE (customer_id, request_key)` | Does not ensure retries return identical payloads or prevent external side effects. |
| Order has shipping snapshot and at least one line | Same-transaction write workflow, status confirmation step, or advanced mechanisms | Child-to-parent FK does not require every parent to have children. |
| Order total matches lines | Same-transaction computation/checks, derived rules, and reconciliation | Regular `CHECK` cannot compare sums across rows in another table. |
| Snapshot is accurate as of freeze milestone | Quote versioning, source validation, transactions, and audit | DDL alone does not know which business milestone both parties agreed upon. |

## 7. Price Snapshots: Do Not Forget Currency, Discounts, Taxes, and Rounding

### 7.1. Unit Price Is Not Always the Whole Transaction Value

An order line can involve:

- **Quantity** `quantity`.
- **Pre-tax or tax-inclusive unit price**, depending on contract conventions.
- **Line-level discounts**, order-level promotions, or voucher codes.
- **Tax rate, tax code, and tax amount** applied at transaction time.
- **Shipping fees, insurance, surcharges** at order or shipment level.
- **Currency, exchange rate, and rounding rules** if conversions apply.

Capturing only `unit_price_at_order` is very likely insufficient to explain why an order owes a specific amount. Yet **do not copy entire pricing-policy tables** into every order needlessly: identify which elements are required to reproduce billing, documents, and reconciliation.

### 7.2. Use Exact Numbers, Not Floating-Point Numbers, for Money

Example:

```sql
-- PostgreSQL: monetary amounts stored as exact decimal numbers.
unit_price_at_order NUMERIC(18, 2) NOT NULL
```

`NUMERIC/DECIMAL` is generally preferable over `FLOAT/DOUBLE PRECISION` for accounting amounts because it avoids binary representation inaccuracies and lets you control decimal places.

However, not all currencies, financial instruments, or exchange-rate calculations use **2 decimal places**. Rounding units and storage precision must follow domain requirements; for instance, some widely used currencies conventionally have no fractional units in everyday transactions. **Declaring `NUMERIC(18,2)` in the example does not mean every currency system must use the same scale.**

### 7.3. Order Totals Must Be Computed from the Exact Finalized Values

With the design in Section 5, line totals can be computed as:

```sql
-- Line totals from finalized price, discount, and tax.
SELECT oi.order_id,
       SUM(
           oi.quantity * oi.unit_price_at_order
           - oi.discount_amount_at_order
           + oi.tax_amount_at_order
       ) AS lines_total
FROM order_items AS oi
WHERE oi.order_id = :order_id
GROUP BY oi.order_id;
```

Here, `discount_amount_at_order` is the **total discount for the entire line**, not per-unit discount; `tax_amount_at_order` is also the **tax amount for the entire line** under the finalized calculation policy. If those fields mean something else, the formula must change.

Final order amount due in the illustrative model:

\[
\text{amount\_due} =
\sum_{\text{lines}}
\left(
\text{quantity}\times\text{unit\_price}
-\text{discount\_amount}
+\text{tax\_amount}
\right)
+\text{shipping\_fee}
\]

Storing both `amount_due` and its constituent parts is **intentional redundancy**. It carries responsibility: every pre-finalization create/edit path must update consistently; post-finalization requires amendment rules or adjustment documents rather than arbitrarily changing original figures.

### 7.4. Exchange Rates Are Also Time-Sensitive

If an order displays in USD yet collects payment in VND, you may need to capture the **applied exchange rate, currency pair, rate source, and effective timestamp**. Today's exchange rate cannot replace the rate used to compute what was paid.

For example, storing only `amount = 100` without `currency_code` creates ambiguous data: `100 VND` and `100 USD` differ vastly. For multi-currency orders, clearly define **original currency, settlement currency, and reporting currency**, plus conversion metadata needed for reproduction.

Not every business needs exchange rates; if all operations use VND with no conversion, adding empty exchange-rate columns adds no value.

## 8. Address Snapshots: Confirmed Delivery Address Differs from Default Address

### 8.1. Do Not Copy Just a Foreign Key

A weak storage pattern:

```text
orders(order_id, customer_id, delivery_address_id)
customer_addresses(address_id, street_line, city, ...)
```

This records **which address record the customer picked**, but if the user edits that record, historical displays change with it.

Snapshot design:

```text
orders(order_id, customer_id, ...)
order_shipping_snapshots(
    order_id,
    source_address_id,
    recipient_name,
    recipient_phone,
    street_line,
    city,
    country_code,
    postal_code
)
```

`source_address_id` (if kept) traces back to the source; address fields in the snapshot are used to **print labels and view history**. **Do not JOIN the address book and overwrite snapshot values on document screens.**

### 8.2. Which Address Fields Should Be Captured?

A shipping address may include:

| Group | Example info | Why evaluate |
|---|---|---|
| Recipient | Name, phone number provided for delivery. | May differ from account holder's name. |
| Location | Street number, street, ward/commune, city/province, country, postal code. | Needed to reproduce confirmed destination even if default address changes. |
| Instructions | Building, floor, gate code, driver notes. | May be needed for shipping but carries sensitive data risks. |
| Shipping zone | Pricing zone, carrier service code, delivery method. | Fee rules on the order date may change. |
| Documents | Billing name/address or legal entity name. | May differ from delivery address and have a different freeze point. |

**Shipping address does not equal billing address.** If tax documents or corporate buyers are involved, legal entity name, tax ID, and billing address may belong in a separate document snapshot. Do not populate invoices from shipping addresses merely because the two sometimes match.

International addresses also vary structurally; do not assume every country follows the same "house number – ward – district – city" model. If exact label printing is needed, you can store both **normalized components** and the **accepted formatted string**, while clearly defining which is authoritative.

### 8.3. What If the Customer Changes the Address Before Delivery?

There are two separate actions:

1. **Editing the default address in profile:** changes only the choice for future orders, **never mutating finalized order snapshots**.
2. **Requesting a delivery address change for a specific order:** a **new business action** requiring verification of whether the order still permits edits, recalculating fees if needed, and recording who changed it, when, and from where to where.

An extended model might have:

```text
order_shipping_snapshots(order_id, ...address_at_order...)
shipments(shipment_id, order_id, carrier, status, ...)
shipment_address_versions(
    shipment_id,
    version_no,
    recipient_name,
    street_line,
    city,
    effective_at,
    changed_reason,
    ...
)
```

This pattern distinguishes the **order address at placement** from the **actual address designated for the latest delivery attempt**. A valid adjustment does not necessarily require erasing the original address history.

## 9. Keep Links to Source Entities Without Relying on Current Data to Explain the Past

### 9.1. Two Types of Questions Need Two Query Patterns

**Asking "What did the order buy and at what price?"**

```sql
SELECT o.order_id,
       oi.line_no,
       oi.sku_at_order,
       oi.product_name_at_order,
       oi.quantity,
       oi.unit_price_at_order,
       oi.discount_amount_at_order,
       oi.tax_amount_at_order
FROM orders AS o
JOIN order_items AS oi
    ON oi.order_id = o.order_id
WHERE o.order_id = :order_id
ORDER BY oi.line_no;
```

This retrieves **values at placement time**; it does not need to JOIN `products` to look up old names or prices.

**Asking "Which product in today's catalog does this order correspond to?"**

```sql
SELECT oi.order_id,
       oi.line_no,
       oi.sku_at_order,
       oi.product_name_at_order,
       p.current_sku,
       p.current_name,
       oi.unit_price_at_order,
       p.current_unit_price
FROM order_items AS oi
JOIN products AS p
    ON p.product_id = oi.product_id
WHERE oi.order_id = :order_id
ORDER BY oi.line_no;
```

The second query intentionally compares **past and present**. Never pull `p.current_unit_price` as the old order amount if the goal is reproducing the transaction.

### 9.2. Renaming, Changing SKUs, or Discontinuing Products

If a product changes its name or SKU, the stable `product_id` preserves the connection. `sku_at_order` and `product_name_at_order` preserve the details as of freeze time.

If a product is discontinued, setting `is_active = FALSE` in `products` usually preserves history more cleanly than physically deleting records and breaking relationships. Deleting source rows must consider FKs, record retention mandates, and applicable data policies.

### 9.3. Snapshots Do Not Eliminate the Need for Normalized Source Data

Snapshots in `order_items` **do not replace** `products`; they answer a different question. Copying full descriptions, images, cost prices, stock levels, brands, categories, and shipping settings into every order line increases storage and exposure risks without necessarily serving any historical need.

Choose the **minimum fields genuinely needed to reproduce, explain, or reconcile the business event**.

## 10. How Do Snapshots, Version History, and Event Sourcing Differ?

### 10.1. Event-Time Snapshot

`order_items.unit_price_at_order` is written when the order is finalized. It answers **"what price did this order lock in?"** without reconstructing the entire product change history.

Advantages: direct historical queries, low coupling to current pricing systems. Trade-offs: extra storage and responsibility to validate/lock prices at the right time.

### 10.2. Time-Bounded Version Table

If you must answer **"what was product P501's list price on 10/11/2026?"** for *any point in time*, you may need a table:

```text
product_price_history(
    product_id,
    price_version,
    valid_from,
    valid_to,
    amount,
    currency_code,
    ...
)
```

This is **state history**. You must define validity intervals, overlap prevention, time zones, data entry error corrections, and distinguish effective time from DBMS recorded time. If both time axes are required, the model can evolve toward **bitemporal**.

Historical price tables alone still may not reproduce **exact agreed prices on an order**, as customers might receive custom pricing, promotions, contracts, or prior quotes. Thus, per-order-line price snapshots still hold independent meaning.

### 10.3. Event Sourcing and Change Logs

**Event sourcing** stores a sequence of events such as `PriceChanged`, `OrderPlaced`, and `AddressCorrectionRequested` to reconstruct state over time. It differs from simply storing a snapshot on an order line.

An **audit log** records who changed what and when for traceability, yet is not always the authoritative source for billing or rebuilding data. If only an audit log exists while event capture can miss changes or run outside transactions, reconstructing snapshots can produce errors.

A system may combine **transactional snapshots, version history, and auditing** since they answer different questions. Do not assume every small application needs all three techniques.

## 11. Handling Corrections, Cancellations, and Refunds Without Rewriting the Past

### 11.1. "Immutable" Is a Business Principle, Not "Never Touch a Byte"

Once an order is finalized, changing `unit_price_at_order` because the current price changed is usually **invalid**. However, there are cases of initial entry mistakes or required adjustment documents.

In those cases, distinguish:

- **Fixing technical mistakes before order confirmation:** can update within the order creation transaction if business rules allow.
- **Amending information after the order takes effect:** must store reason, actor, timestamp, and before/after values; consider creating an adjustment record instead of overwriting the original.
- **Refunds / returns:** a new business transaction, not reversing original line prices as if the initial transaction never occurred.

For example, if an order collected 2,930,000 VND and refunded 500,000 VND, reports may need:

```text
Initial order value:         2,930,000 VND
Total valid refunds:           500,000 VND
Remaining value post-refund: 2,430,000 VND
```

There is no need to overwrite `orders.amount_due` from 2,930,000 down to 2,430,000 to represent a refund. Proper storage usually uses a **separate refund/adjustment record**, linked to the order, with status and timestamp.

### 11.2. Data Corrections Must Preserve Evidence

If a snapshot field must be adjusted:

1. Verify the requester and edit permissions.
2. Record original value, new value, reason, and effective timestamp.
3. Check whether external documents/workflows already depend on the old value.
4. Record the change with audit logging, or append a **version / adjustment document** per workflow.
5. Re-reconcile related orders, payments, shipments, and reports.

**Avoid triggers banning every `UPDATE` on snapshot tables without a correction policy.** Absolute bans protect against accidental writes yet make legitimate amendments difficult. Use status-based authorization, versioning, and controlled amendment workflows.

## 12. Privacy and Storage Costs of Snapshots

Address and recipient snapshots can contain **personal data**: full name, phone number, home address, delivery instructions. Therefore, denormalization is not purely a performance topic.

### 12.1. Minimize What Is Copied

Ask:

- Is it truly necessary to keep the **recipient phone number** after delivery completes?
- Should gate/apartment access notes be copied into historical orders?
- Is the data used for documents, warranties, support, or dispute resolution?
- Can an internal reference ID or masked values be stored instead of all sensitive fields?

Keeping data longer or multiplying copies expands the access surface and protection duties. Choose according to purpose, retention policies, and applicable laws; no single fixed duration fits every country and document type.

### 12.2. Protecting Both Snapshots and Sources

Measures commonly worth considering:

- Role-based access control; customer support might need only partial address or phone numbers.
- Encryption in transit and at rest per your chosen security architecture.
- Avoiding logging full addresses, phone numbers, and snapshot payloads into query logs or broadly distributed events.
- Data masking policies in test environments and report exports.
- Workflows to handle personal data correction/deletion requests, including cases constrained by document retention obligations.
- Auditing how many copies reside in backups, data warehouses, and integrated systems.

**Do not equate "must preserve accurate business history" with "must keep all personal data indefinitely."** You may need to retain amounts, document IDs, and transaction timestamps while restricting or anonymizing data without valid ongoing retention purpose.

## 13. Performance and Operational Trade-Offs

### 13.1. Read Benefits Can Come with Write Costs

An `order_items` row storing `sku_at_order` and `product_name_at_order` usually:

- Lets old order screens display **accurate historical info** without reading product name history.
- Reads faster in some cases by avoiding JOINs just to retrieve finalized names.
- Increases row size, table storage, backups, logs, and replication traffic.
- Requires the application to fetch accurate names/prices and write all fields at freeze time.

**Do not conclude denormalization is always faster.** If queries filter primarily by current product ID, adding name snapshots may yield no meaningful speed boost. The primary driver in this lesson is **accuracy of historical data**.

### 13.2. Indexes Must Be Based on Real Queries

An application may need:

```sql
-- PostgreSQL: example index for viewing a customer's recent orders.
CREATE INDEX idx_orders_customer_placed
ON orders (customer_id, placed_at DESC, order_id DESC);
```

This index serves filtering by customer and sorting by placement time, **not because the table has snapshots**. Do not index every `*_at_order` column simply because it was added. Every index adds write, backup, and replication overhead.

If reports filter by SKU at transaction time, an index on `order_items.sku_at_order` can be evaluated; however, that is a different need from searching by `order_items.product_id`. Measure `EXPLAIN`, query frequency, and data size before deciding.

### 13.3. Purpose-Built Snapshot Reconciliation Queries

A useful question is **"how many orders have finalized prices differing from current prices?"**:

```sql
SELECT oi.order_id, oi.line_no,
       oi.unit_price_at_order,
       p.current_unit_price
FROM order_items AS oi
JOIN products AS p ON p.product_id = oi.product_id
WHERE oi.unit_price_at_order <> p.current_unit_price;
```

**Differing results are not a bug.** This can be completely valid due to price changes or promotions. Never run an update syncing `unit_price_at_order = current_unit_price` to "fix drift."

Conversely, a reconciliation query comparing **order totals against finalized data** can uncover real bugs:

```sql
-- PostgreSQL: this lesson's model with monetary snapshots in the tables.
SELECT o.order_id,
       o.amount_due,
       COALESCE(
           SUM(
               oi.quantity * oi.unit_price_at_order
               - oi.discount_amount_at_order
               + oi.tax_amount_at_order
           ),
           0
       ) + o.shipping_fee_at_order AS recomputed_amount
FROM orders AS o
LEFT JOIN order_items AS oi
    ON oi.order_id = o.order_id
GROUP BY o.order_id, o.amount_due, o.shipping_fee_at_order
HAVING o.amount_due <>
       COALESCE(
           SUM(
               oi.quantity * oi.unit_price_at_order
               - oi.discount_amount_at_order
               + oi.tax_amount_at_order
           ),
           0
       ) + o.shipping_fee_at_order;
```

In the example model, this query surfaces orders whose `amount_due` differs from the agreed formula **without using current catalog prices**. In real systems, the formula may need fees, order-level discounts, rounding, separate tax lines, and adjustments; update the query to match the **business contract**, not merely column names.

## 14. Common Mistakes

| Mistake | Consequence | Proper approach |
|---|---|---|
| Storing only `product_id` and computing old orders from `current_price`. | Historical prices change with catalog updates. | Store `unit_price_at_order`, necessary adjustments, and freeze point. |
| Storing only `address_id`; editing source address alters old orders. | Can no longer reproduce confirmed shipping address. | Store address snapshot at appropriate order/shipment level. |
| Copying client-submitted prices without verification. | Risks locking wrong, expired, or tampered prices. | Server validates quote, expiry, version, currency, and permissions. |
| Creating the order first, writing snapshots later in a separate transaction. | Orders can exist missing prices or addresses. | Write in the same transaction or use controlled states for multi-step flows. |
| Keeping all current data inside every snapshot. | Storage, privacy risks, and operational costs rise. | Retain only attributes with a clear historical purpose. |
| Updating old snapshots whenever the catalog is edited. | Erases historical truth. | Separate current source from transaction snapshots. |
| Treating every snapshot-vs-current price gap as a data error. | Risks corrupting valid historical orders in bulk. | Reconcile using finalized prices and policies, not today's prices. |
| Storing `FLOAT` for money and relying on a constantly changing exchange rate. | Rounding drift; inability to reproduce charged amounts. | Use exact monetary types; snapshot exchange rates/components as needed. |
| Overwriting original data when refunds happen. | Loss of reconciliation for the initial transaction. | Store separate refund/adjustment records and proper audit logs. |
| Calling snapshots a complete product history. | Cannot query prices at arbitrary dates without orders. | Add a version history table if business needs require it. |
| Using `ON UPDATE CASCADE` thinking addresses/names will be captured. | Applies only to FK key updates, not preserving other column values. | Snapshots must be written explicitly at defined business milestones. |
| Assuming snapshots automatically resolve all concurrency races. | Captures price and address from mismatched versions. | Use transactions, version checks, and authoritative data sources. |

## 15. Process for Designing a Business Snapshot

When identifying a need to store historical values, follow these steps:

1. **Choose the milestone event:** order placement success, invoice issuance, shipment, contract signing, or payment confirmation?
2. **Write the questions to answer later:** "What price did the customer agree to?", "Which address was it shipped to?", "What was the total on the original document?"
3. **List fields to preserve:** pick the minimum data sufficient to reproduce the event; consider currency, codes, names, taxes, discounts, and addresses.
4. **Specify authoritative sources:** catalog tables, customer profile, accepted quote, or pricing service? Which versions must be checked?
5. **Define write boundaries:** which tables must succeed together, and how are rollbacks and retries handled?
6. **Define immutability and corrections:** when are edits banned; when are audited amendments allowed; how are original documents retained?
7. **Protect data:** permissions, retention limits, sensitive info, and what flows into logs/warehouses.
8. **Build tests and reconciliations:** source price/address changes, mid-transaction failures, duplicate requests, refunds, and policy changes.

### Sample Decision Matrix

| Attribute | Changes at source? | Need historical reproduction? | Recommended storage location |
|---|---|---|---|
| Product name used on invoice | Yes | Yes | `order_items.product_name_at_order` or document snapshot. |
| Current selling price of product | Yes | No for "price right now" questions | `products.current_unit_price`. |
| Unit price accepted by customer | Yes | Yes | `order_items.unit_price_at_order`. |
| Current inventory | Continuously | Not a historical unit-price component | `inventory` or appropriate stock model. |
| Customer's default address | Yes | No for new placements | `customer_addresses`. |
| Specific shipping address of order | May vary per order | Yes | `order_shipping_snapshots` or shipment snapshot. |
| Exchange rate used for conversion | Yes | Yes if business converts currencies | Per-transaction exchange rate and converted amount snapshot. |
| Any phone number in customer profile | Yes | Only with valid historical purpose | Do not copy by default unless needed. |
| Contract code/version at transaction time | May change per cycle | Yes if tied to finalized terms | Stable contract version reference and/or needed term snapshots. |

## 16. Case Exercises

**Case 1 — Price change after ordering.** A customer buys 2 items at 150,000 VND each; later the current price rises to 170,000 VND. Where should the old order screen pull the price from?

**Hint:** from `order_items.unit_price_at_order` and finalized price components, never pulling `products.current_unit_price` again. Catalog prices are only for displaying/comparing current info.

**Case 2 — Editing default address.** A customer ordered delivery to address A, then changed their default address to B. Can the old order's address be automatically updated to B?

**Hint:** no. Those are two distinct actions. If the delivery destination for a specific order must change, go through the order/shipment address-change workflow, preserving timestamp evidence and fee adjustments if any.

**Case 3 — Price changes during checkout.** A customer sees 3,000,000 VND, but before clicking confirm, an admin raises it to 3,500,000 VND. Which price should the server capture?

**Hint:** depends on the **price-locking policy**. If priced at confirmation, notify the customer of the change and request consent. If a valid quote exists, verify eligibility for the old price. Neither blindly trust client prices nor silently alter the amount the customer approved.

**Case 4 — Storing only an address key.** `orders` has `delivery_address_id` referencing the address book with no snapshot fields. After the user edits that address, delivery history displays incorrectly. Where should the model be fixed?

**Hint:** add a meaningful address snapshot at order or shipment level; `delivery_address_id` is only a source link. Select historical fields and capture timing carefully.

**Case 5 — Double-clicking Place Order.** Two requests arrive with the same `request_key` and customer. If both capture prices and deduct inventory, is the system safe?

**Hint:** not yet. Idempotency, `UNIQUE(customer_id, request_key)`, and transaction boundaries are needed so only one order-creation operation runs, avoiding double stock deductions and handling timeout retries.

**Case 6 — Refunds.** An original order had value 2,930,000 VND, then 500,000 VND was refunded. Should `orders.amount_due` be edited to 2,430,000 to "equal the remaining amount"?

**Hint:** not by default. Preserve the original transaction amount and record a separate refund/adjustment business event; reports can calculate net value per defined rules.

**Case 7 — Same SKU, renamed product.** A product keeps `product_id` while changing `current_name`. The customer reopens an order placed before the rename. Which name should display?

**Hint:** if viewing the placement document, show `product_name_at_order`. When looking up the product in today's catalog, `current_name` can be shown as a separate, clearly labeled field.

**Case 8 — Taxes and currency.** An order has `unit_price_at_order` without storing currency, promotions, taxes, or fees. Is there enough information to reproduce the collected amount?

**Hint:** not necessarily. Define the billing formula and store the exact applied components or effective version/documents; never use today's tax rates or exchange rates to recompute old transactions.

**Case 9 — Wanting to see all price changes.** Management wants to know product P501's price on every day of the year, including days with no orders. Is storing snapshots in `order_items` sufficient?

**Hint:** no. Order snapshots answer what prices were finalized in orders. A price history table or appropriate version/event mechanism is needed to query effective prices at arbitrary times.

**Case 10 — Order created missing address.** Inserting `orders` committed, then a statement in another transaction inserting `order_shipping_snapshots` failed. Can we conclude the order was validly finalized?

**Hint:** not under a model requiring delivery orders to have complete addresses. Write the order, shipping snapshot, and line items in one transaction, or use an incomplete status prohibiting confirmation while data is missing.

**Case 11 — Request to erase old addresses.** A customer requests deleting shipping address info on orders from years ago. Can you answer "snapshots must be immutable so we never delete"?

**Hint:** no. Evaluate retention purposes, document obligations, and applicable data-protection laws; access restrictions, deletion, or anonymization under valid policies may be required while preserving mandatory transaction details.

**Case 12 — Using JOIN to fix discrepancies.** A report finds 20,000 rows where `order_items.unit_price_at_order <> products.current_unit_price`. Staff propose running `UPDATE` so prices match. Is that reasonable?

**Hint:** no. Those differences may be **evidence that snapshots are working properly**. Reconcile against quotes/prices at freeze time, original documents, and business rules before concluding there is an error.

## Summary

**Snapshots of prices, addresses, and information at transaction time** are an **intentional denormalization** choice to preserve historical truth amidst valid changes to current data. Foreign keys continue linking products or customers to orders; `*_at_order` fields answer what both parties finalized in a specific transaction.

A trustworthy snapshot requires an **explicit capture point**, **verified data sources**, **consistent write transactions**, **correction policies**, **meaningful currency/tax/address rules**, and **privacy controls**. Snapshots do not replace full version history, do not automatically solve concurrency conflicts, and are not an excuse to copy all current data.

When designing, always separate two questions: **"What is the current value of the entity?"** and **"Which value took effect, was accepted, or was used in this business event?"** When the answers differ, your storage design must be capable of representing them distinctly.
