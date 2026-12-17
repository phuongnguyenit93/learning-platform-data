# Identifying Entities, Attributes, and Identifiers

Suppose a bookstore needs to store customers, books for sale, and purchase orders. When a customer changes their email, past orders must still belong to **that same customer**. When the store updates the list price of a book, already confirmed orders must not automatically change their agreed amount. When two orders buy the same book, the system must know they reference **the same product**, yet belong to **two different transactions**.

To design data correctly, we must distinguish three concepts:

- **Entity:** an object or event that the system needs to identify and manage.
- **Attribute:** information describing an entity or a relationship.
- **Identifier:** a value or combination of values that distinguishes a specific entity from other entities within a defined scope.

This lesson belongs to the **Entity Modeling** chapter of the **DATABASE_FUNDAMENTALS** module. It bridges business requirements to the relational model, table design, primary keys, foreign keys, integrity constraints, normalization, and SQL; it also lays the groundwork for choosing, connecting, operating, and querying data later on.

## 1. Start from the Business Narrative, Not a Column List

Consider the following statements:

1. The store has **customers**. Each customer has a name and a contact email.
2. The store sells **products**. Each product has a SKU code, a name, and a current list price.
3. An **order** is placed by one customer at a point in time and has a processing status.
4. Each order has **order lines**; a line specifies the product, quantity, and selling price at the time of ordering.
5. A customer can place many orders; a product can appear in many different orders.

From this we draft:

| Business Concept | Modeling Candidate | Rationale |
| --- | --- | --- |
| Customer | `Customer` entity | Has details, a lifecycle, and multiple orders referencing it. |
| Product | `Product` entity | Managed independently and referenced by many orders. |
| Order | `Order` entity | Has transaction identity, timestamp, status, and line items. |
| Order line | Dependent/associative entity `OrderItem` | Ties a specific product to a specific order and holds `quantity`, `unit_price`. |
| Customer name | `full_name` attribute of `Customer` | Describes the customer; does not need a separate lifecycle here. |
| Purchase quantity | `quantity` attribute of `OrderItem` | Quantity makes sense **within an order line**, not as a fixed attribute of the product. |
| Line selling price | `unit_price` attribute of `OrderItem` | Must reflect the price recorded for the transaction, which may differ from the current list price. |

**Not every noun becomes an entity.** "Color" may simply be an attribute of a product; however, if the store manages a color palette, usage rights, swatches, and application rules as distinct objects, color may warrant its own entity or catalog. The decision depends on **what the business needs to do with that concept**.

## 2. Recognizing Entities: What Must Exist and Be Referenced?

An **entity** is a distinguishable object in the business domain, such as a user, a product, a contract, a payment, or a delivery event.

Ask five questions:

1. **Do individual instances need to be distinguished?** Two people both named "Lan" must still be two separate customers.
2. **Do we need to store multiple pieces of information about it?** For example, a product has code, name, price, status.
3. **Does it have its own lifecycle?** An order is created, confirmed, cancelled; its status can change.
4. **Does anything else reference it?** An order line needs to point to the exact product.
5. **Does the object remain meaningful when a descriptive detail changes?** A customer is still the same person when changing email.

These are **guiding questions**, not a strict algorithm: an event with only a few attributes can still be an entity if each occurrence needs to be identified.

### 2.1. Entity, Entity Instance, and Entity Type

Distinguish:

- **Entity type:** `Customer`, describing the shared characteristics of customers.
- **Entity instance:** the customer with `customer_id = 42`, named "Lan".
- **Entity set:** the customers currently managed within the system's scope.

When translating to relational design, an entity type is **usually** represented by a table, and an instance is **usually** a row. But this is not a mandatory one-to-one mapping: a single entity may be split across multiple tables for security, history, normalization, or performance; conversely, a table may represent an association or event rather than simply "a physical thing."

### 2.2. Independent and Dependent Entities

`Customer` and `Product` can be identified independently of orders. An `OrderItem` line only makes sense **within a specific order**. You must decide the line's identity as either:

- The pair `(order_id, line_no)`, where `line_no` is unique only **within a single order**; or
- A table-wide unique `order_item_id`, while still referencing `order_id`.

Both are acceptable designs depending on whether lines are referenced individually, reordered, split/merged, or synced with other systems. **If `line_no` is part of the key, it must be managed as a stable identifier**, not merely a UI row number recalculated on screen.

### 2.3. Events Can Also Be Entities

"Payment" does not have to be an `is_paid` attribute on `Order`. If an order can be paid multiple times, partially paid, refunded, or receive notifications from a payment provider, consider a `Payment` entity with its own transaction ID, amount, status, and timestamp.

A Boolean flag can reflect an **aggregate state**, but it cannot replace the history of multiple payment events when the business needs reconciliation.

## 3. Identifying Attributes: What Do They Describe and Who Owns Them?

**Attributes** describe an entity or a relationship. When choosing attributes, define their name, meaning, value domain, optionality/missing-data handling, effective timing, and validation rules.

For example:

| Entity | Attribute | Meaning and Preliminary Rules |
| --- | --- | --- |
| `Customer` | `customer_id` | Internal identifier that does not change with name/email. |
| `Customer` | `full_name` | Display name; not unique. |
| `Customer` | `email` | Contact email; mutable, duplicate/missing rules must be specified. |
| `Product` | `product_id` | Product identifier. |
| `Product` | `sku` | Inventory or sales SKU code; may have its own uniqueness rule. |
| `Product` | `current_price` | Current list price, not the price of past orders. |
| `Order` | `order_id` | Transaction identifier. |
| `Order` | `customer_id` | References the customer who placed the order. |
| `Order` | `ordered_at` | Order timestamp per data contract. |
| `Order` | `status` | Status from an allowed set of codes. |
| `OrderItem` | `quantity` | Product quantity on the line, must be positive. |
| `OrderItem` | `unit_price` | Unit price locked/recorded on the line for the transaction. |

### 3.1. Simple vs. Composite Attributes

For example, a shipping address can be viewed as a group of fields: `street`, `ward`, `city`, `country_code`. In table design, you can store separate fields for easier validation and search, or store a suitable structure depending on requirements.

Do not automatically create an `Address` entity just because an address has multiple parts. Ask whether an address has **an independent identity and lifecycle**, whether it is shared across multiple objects, or whether it is simply a **shipping address snapshot on an order**. In retail, storing the delivery address at order time as a snapshot can be critical: a customer updating their default address must not alter the address used to deliver a past order.

### 3.2. Multivalued Attributes and Repeating Groups

If a customer has multiple phone numbers, cramming `phone_1`, `phone_2`, `phone_3` into the customer table imposes a hard limit and produces many empty values. In the relational model, consider a dependent entity `CustomerPhone`:

```text
Customer(customer_id, full_name, ...)
CustomerPhone(customer_id, phone_no, phone_type, ...)
```

If each number has its own attributes like type, verification status, or active period, separating it makes even more sense. However, if the requirement is only to store **one contact phone number**, the design can be much simpler. Do not over-expand the model when no requirement calls for it.

### 3.3. Derived vs. Stored Attributes

`order_total` can be computed from order lines:

```text
order_total = Σ (quantity × unit_price)
```

This is a **derived attribute** if not stored separately. If you store the total to optimize queries or preserve an accounting document, there must be rules keeping it consistent with the lines and with taxes/discounts/shipping fees. Never assume "total" is an independent base attribute without knowing its formula.

Similarly, `age` changes daily; if date of birth is already stored and only current age is needed, age should usually be computed rather than stored as a number that quickly goes stale. Exceptions depend on the problem.

### 3.4. Value Domains, NULL, and Optionality

An attribute needs clear rules:

- `quantity`: positive integer.
- `unit_price`: non-negative decimal in the specified currency unit.
- `status`: one of `draft`, `confirmed`, `cancelled` in the example.
- `email`: is it required; can it change; can two customers share the same email?

`NULL` represents the absence of a known value in SQL, not automatically zero or an empty string. A `NOT NULL` constraint requires a value to be present, while `CHECK` validates allowed domains. Choosing the right constraints reduces inconsistent data directly inside the DBMS.

## 4. Identifiers: How Do We Know "This Is Still the Same Entity"?

Two customers named "Lan" can be two different people. One person can change their phone number, email, or address. Therefore, **names and contact details are not necessarily durable identifiers**.

Distinguish:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Business identifier** | Code with meaning in the business process. | Invoice number `INV-2026-0042`, SKU if rules are sufficiently stable. |
| **Surrogate identifier** | Generated code for identification, decoupled from business content. | `customer_id = 42`, order UUID. |
| **Candidate key** | Minimal set of attributes capable of distinguishing each row under defined rules. | Customer code guaranteed to be unique. |
| **Primary key** | Candidate key chosen to officially identify rows in a relational table. | `PRIMARY KEY(customer_id)`. |
| **Alternate / unique key** | Another identifier whose uniqueness must be enforced besides the primary key. | `UNIQUE(sku)` when SKUs must be unique. |
| **Composite key** | Identification using multiple attributes. | `(order_id, line_no)`. |
| **Foreign key** | Column or group of columns referencing a valid key of another table. | `orders.customer_id → customers.customer_id`. |

**A code does not automatically become an identifier just because its name ends in `_id`.** You must verify its uniqueness scope, lifecycle, and issuance policy.

### 4.1. Why Email Usually Should Not Be a Customer's Primary Key

Emails can change, be written with differing letter cases, be shared in certain business situations, or be reclaimed and reassigned. Display names are even less likely to be unique.

A common solution is:

- Use an internal, unique, and stable `customer_id` as the primary key.
- Store `email` as a contact attribute, with normalization, verification, and uniqueness rules **if required by the business**.
- When a customer changes their email, update the attribute while keeping `customer_id` unchanged so past orders continue referencing accurately.

Note: `UNIQUE(email)` by itself does not answer **whether matching is case-sensitive**, **whether `NULL` is allowed**, or **whether sharing an email is permitted**. Those rules depend on the business and the DBMS.

### 4.2. Natural Keys vs. Surrogate Keys: No One-Size-Fits-All Answer

Natural keys are advantageous when their uniqueness semantics are stable, such as a well-governed standard code. Surrogate keys are often easier to keep stable when business attributes change. However, a surrogate key **does not replace business uniqueness constraints**.

For example, having `product_id` as primary key does not mean the application should be allowed to create two products with the same `sku` if the business requires unique SKUs. In that case, add a `UNIQUE(sku)` constraint or an equivalent mechanism.

### 4.3. Identifier Scope: Unique Where?

`order_id = 1001` might be system-wide unique, but some POS systems issue order numbers per store. If two stores both have order number 1001, a valid identifier may require:

```text
(store_id, local_order_no)
```

or a separate global `order_id`. When integrating data from multiple sources, you sometimes must add `source_system` to the synchronization key. **You cannot merge two records into one entity just because they share a local identifier.**

### 4.4. Identity and Display Order Are Two Different Things

Auto-incremented IDs such as `1001, 1002, 1003` can have gaps due to failed transactions, rollbacks, deletions, or sequence allocation mechanisms. They do not guarantee that a higher ID was committed later or that a `SELECT` without `ORDER BY` returns rows in ascending ID order.

**Row numbers 1, 2, 3 on the UI** produced by filtering and sorting are not a primary key. Never use row position to update, delete, or link data; always use **real identifiers**.

## 5. Defining Relationships and Cardinalities Before Creating Tables

Entity modeling is not merely a list of boxes. You must describe **which entity relates to which entity, in what role, and how many related instances one entity can have**.

In the bookstore example:

| Relationship | Reading | Cardinality from Source Side |
| --- | --- | --- |
| `Customer — Order` | A customer places orders. | A customer can have **0..n** orders; each order belongs to exactly **1** customer. |
| `Order — OrderItem` | An order consists of order lines. | An order can have **0..n** lines at the minimal data level; each line belongs to exactly **1** order. |
| `Product — OrderItem` | An order line selects a product. | A product can appear in **0..n** lines; each line selects exactly **1** product. |

In business terms, a **confirmed** order may be required to contain **at least one** line. However, an `orders` table referenced by a foreign key from `order_items` **does not automatically enforce** "every order has at least one line"; this requires transaction/confirmation-flow rules or additional checks.

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : places
    ORDERS ||--o{ ORDER_ITEMS : contains
    PRODUCTS ||--o{ ORDER_ITEMS : referenced_by
    CUSTOMERS {
        bigint customer_id PK
        string email UK
        string full_name
    }
    PRODUCTS {
        bigint product_id PK
        string sku UK
        string product_name
        decimal current_price
    }
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        datetime ordered_at
        string status
    }
    ORDER_ITEMS {
        bigint order_id PK, FK
        int line_no PK
        bigint product_id FK
        int quantity
        decimal unit_price
    }
```

The diagram depicts the **intended logical model** and does not replace the full SQL schema and business rules. In particular, `UK` illustrates the need for a unique code; how casing or `NULL` values are handled must be defined during implementation.

### 5.1. Many-to-Many Relationships Often Require an Associative Entity

An `Order` can contain many `Product`s, and a `Product` can appear in many `Order`s. This is a **many-to-many** relationship when looking only at the two endpoint entities.

Inside this relationship sit `quantity` and `unit_price`. Neither belongs solely to `Order` (since an order has multiple products) nor solely to `Product` (since each sale can have a different quantity or price). They belong to **the occurrence of a product on a specific line of an order** — namely the associative entity `OrderItem`.

**Common mistake:** placing `quantity` in the `products` table and updating it every time someone orders. That causes order A's purchase quantity to overwrite order B's, because an order line's `quantity` is **not** inventory stock or a fixed product attribute.

### 5.2. Separating Relationships from Attributes Describing the Relationship

`orders.customer_id` in a SQL table is a **foreign key implementing the relationship** "order belongs to customer"; it does not mean a customer is merely an integer. The customer record has its own identity and attributes.

For relationships with multiple roles or history, a separate entity may be required. For instance, an employee **assigned** to multiple tickets across phases may need `Assignment(ticket_id, employee_id, assigned_at, released_at)` rather than keeping just a current `employee_id` if history is needed.

## 6. From Entity Model to Relational Schema in SQL

An illustrative implementation on a relational DBMS supporting `PRIMARY KEY`, `FOREIGN KEY`, `UNIQUE`, and `CHECK`:

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(254) NOT NULL UNIQUE
);

CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    sku VARCHAR(40) NOT NULL UNIQUE,
    product_name VARCHAR(120) NOT NULL,
    current_price DECIMAL(12, 2) NOT NULL
        CHECK (current_price >= 0)
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    ordered_at TIMESTAMP NOT NULL,
    status VARCHAR(20) NOT NULL
        CHECK (status IN ('draft', 'confirmed', 'cancelled')),
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL,
    line_no INT NOT NULL CHECK (line_no > 0),
    product_id BIGINT NOT NULL,
    quantity INT NOT NULL CHECK (quantity > 0),
    unit_price DECIMAL(12, 2) NOT NULL
        CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, line_no),
    FOREIGN KEY (order_id) REFERENCES orders(order_id),
    FOREIGN KEY (product_id) REFERENCES products(product_id)
);
```

Explanation of key decisions:

1. `customers.customer_id` identifies each customer independently of email.
2. `products.product_id` identifies the product; `sku` is constrained unique under the assumption **one SKU maps to one product**.
3. `orders.order_id` identifies the transaction; `orders.customer_id` must point to an existing customer.
4. `order_items` uses composite primary key `(order_id, line_no)`: an order can have multiple lines, but line numbers cannot repeat **within the same order**.
5. `order_items.product_id` links to the product; `quantity` and `unit_price` belong to each line, not solely to the product.
6. `NOT NULL` and `CHECK` express part of the value domain; rules like "a confirmed order must have lines" require additional handling.

Syntax and type names may need adjustment per DBMS. These examples **do not yet** include ID auto-generation, email normalization, taxes, currencies, payments, inventory control, or deletion policies; those must be designed based on actual business requirements.

### 6.1. Inserting Data in Referential Order

```sql
INSERT INTO customers (customer_id, full_name, email)
VALUES
    (42, 'Lan', 'lan@example.test'),
    (77, 'Minh', 'minh@example.test');

INSERT INTO products (product_id, sku, product_name, current_price)
VALUES
    (7, 'BOOK-DB01', 'Database Fundamentals', 120000.00),
    (8, 'BOOK-SQL02', 'SQL Exercises', 80000.00);

INSERT INTO orders (order_id, customer_id, ordered_at, status)
VALUES
    (1001, 42, '2026-12-10 09:00:00', 'confirmed');

INSERT INTO order_items
    (order_id, line_no, product_id, quantity, unit_price)
VALUES
    (1001, 1, 7, 2, 120000.00),
    (1001, 2, 8, 1, 80000.00);
```

Each line of order 1001 has a **distinct composite identifier**:

| order_id | line_no | product_id | quantity | unit_price (VND) |
| ---: | ---: | ---: | ---: | ---: |
| 1001 | 1 | 7 | 2 | 120.000 |
| 1001 | 2 | 8 | 1 | 80.000 |

The example assumes all amounts are in VND, without taxes, shipping fees, or discounts. `current_price` may change later; `unit_price` on the order line keeps the price used when the order was placed per transaction-history rules.

### 6.2. Using Keys to Query the Right Entities and Links

```sql
SELECT
    o.order_id,
    c.full_name,
    SUM(oi.quantity * oi.unit_price) AS item_total
FROM orders AS o
JOIN customers AS c
    ON c.customer_id = o.customer_id
JOIN order_items AS oi
    ON oi.order_id = o.order_id
WHERE o.order_id = 1001
GROUP BY o.order_id, c.full_name
ORDER BY o.order_id;
```

With the sample data, the result is:

| order_id | full_name | item_total (VND) |
| ---: | --- | ---: |
| 1001 | Lan | 320.000 |

**Why must we `JOIN` on keys?** Because the name "Lan" is not unique, and a product can appear across multiple orders. Keys provide exact links between **entity instances**, rather than matching by display names or row order.

### 6.3. Which Constraints Does the Database Enforce?

| Constraint | Example | What Is Protected | What Is Not Automatically Protected |
| --- | --- | --- | --- |
| `PRIMARY KEY` | `customers.customer_id` | No two rows share an ID, and ID is not `NULL`. | User authorization to access the customer. |
| `UNIQUE` | `products.sku` | No duplicate SKUs per DBMS comparison rules. | Whether the SKU is genuinely durable in business terms. |
| `FOREIGN KEY` | `orders.customer_id` | Order references an existing customer via referential integrity. | Whether the customer is allowed to place an order in their current account state. |
| `NOT NULL` | `orders.ordered_at` | A value must be present in the column. | Whether the timestamp is valid for time zone and workflow rules. |
| `CHECK` | `quantity > 0` | Quantity is non-negative and non-zero when non-`NULL` (with `NOT NULL` also present here). | Whether sufficient stock exists in the warehouse to ship. |

When performing multiple related operations (such as creating an order, adding lines, and deducting inventory), transactions or appropriate coordination mechanisms are needed to avoid partial states. **Having the right keys does not mean every concurrent update is automatically safe.**

## 7. Key Design Crossroads

### 7.1. Same Name, Email, or Phone Does Not Guarantee Same Person

When importing data from a CRM and a sales system, two records may share an email. They might be duplicates of the same person, or two people sharing an inbox in a business scenario. You should not auto-merge identities solely because an attribute "looks identical."

A clear **matching/identity resolution** policy is needed: source code, verification evidence, confidence level, merge/split history, and a way to undo mistaken merges.

### 7.2. One Product with Multiple Editions or Variants

If a book has multiple cover formats or editions, clarify:

- Is `Product` the overarching work, an edition, or each sellable SKU?
- At what level is `sku` unique?
- Are price and stock managed at the product or variant level?

The single-table `Product` model in the example assumes **each SKU is a sellable product**. When requirements evolve, separate `Product` and `ProductVariant` entities may be needed. Naming accurately from the start prevents reusing the same ID for fundamentally different objects.

### 7.3. Can Identifiers Change?

Identifiers should ideally be immutable, yet in practice systems occasionally merge accounts, split entities, or migrate to new platforms. When that happens, plan to **retain old keys, create mappings, or migrate references in a controlled way**, rather than bulk-editing by row numbers or names.

If business codes are exposed in URLs/APIs, check whether those codes can change. To keep references stable, you can use an internal ID alongside a separate display code with uniqueness rules.

### 7.4. Should Status History Be Its Own Entity?

An `orders.status` column only reflects the **current status**. If you need to know "who moved it from `draft` to `confirmed` and when," consider an event entity `OrderStatusEvent` with event ID, `order_id`, old/new status, timestamp, and actor. Current state and history answer two different questions.

### 7.5. A Local Identifier Is Insufficient for a Data Warehouse

When replicating `orders` from multiple stores into a data warehouse, keeping only `local_order_no` can cause collisions: two sources both have order 1001. The analytical warehouse must retain **the full identifier scope**, such as `(source_system, store_id, local_order_no)`, or map to a warehouse key with source traceability.

This is why identifier design at the operational layer impacts downstream aggregation quality and analytics operations.

## 8. Process for Identifying Entities, Attributes, and Identifiers

A practical workflow to use when interviewing domain stakeholders:

1. **Gather scenarios and verbs:** who creates what, who modifies what, what relates to what? E.g., "customer places order," "order contains product."
2. **List candidate entities:** customer, product, order, order line, payment... Do not rush to turn every noun into a table.
3. **Define lifecycles and scope:** can customers change emails? Can products be discontinued? Can orders be cancelled? Can an order line exist on its own?
4. **Assign attributes to the true owner:** purchase quantity and selling price belong to the order line, not the product; customer name belongs to the customer.
5. **Choose identifiers and uniqueness scopes:** global ID or per-store local code? Composite key or surrogate? Which attributes are mutable?
6. **Map relationships, cardinalities, and optionality:** a customer has many orders; a line must belong to one order and one product; a draft order may not have lines yet.
7. **List constraints and edge cases:** duplicate email entry, deleting a sold product, price changes, an order with duplicate SKU lines, duplicate payment, `NULL` data.
8. **Map to tables/keys and test against real queries:** fetch a customer's order history, order total, find products in an order, update address.
9. **Test data mutations:** if name, email, price, status, or display order changes, do all references remain accurate?

Do not wait until all tables are created to discuss identifiers. If two instances of an entity cannot yet be distinguished, **relationship and foreign key design is at risk of being wrong from the start**.

## 9. Common Modeling Mistakes

| Error-Prone Practice | Problem Caused | How to Fix |
| --- | --- | --- |
| Using `full_name` to identify customers. | Duplicate names and renames break references. | Choose a stable ID; keep name as an attribute. |
| Using email as primary key while allowing frequent email changes. | Every change may require updating many referencing relations. | Consider an internal ID and separate email uniqueness constraints per business rules. |
| Storing `product_name_1`, `product_name_2` in `orders`. | Line count is unbounded, hard to query and constrain. | Use `OrderItem` referencing `Product`. |
| Putting `quantity` in `products` to represent ordered quantity. | Different transactions overwrite each other. | Put purchase quantity in `OrderItem`; inventory is a separate concept. |
| Storing only the product's current price and recomputing old orders. | Historical order totals change when product prices rise. | Store the price per transaction line with consistency rules. |
| Treating UI list index 1, 2, 3 as an identifier. | Filtering/sorting causes updates or deletes on the wrong row. | Pass real identifiers on operations. |
| Assuming `FOREIGN KEY` enforces all business rules. | Confirmed orders with zero lines can still exist. | Add appropriate business/transaction checks. |
| Creating a separate table for every attribute. | Complex model with no benefit. | Split only when an attribute has clear relationships, lifecycle, or querying needs. |
| Cramming everything into a single table. | Redundant data, hard to protect integrity and update consistently. | Decompose entities and relationships appropriately; consider normalization. |
| Using local IDs as system-wide IDs when integrating multiple sources. | Two distinct entities can be mistakenly merged. | Carry namespace/source or use managed identity mapping. |

## 10. Worked Exercises

### Exercise 1 — Entity vs. Attribute

A clinic management app needs to store patients, appointments, patient date of birth, appointment time, doctors, and contact phone numbers. Provide a preliminary classification.

**Suggested Answer:** `Patient`, `Appointment`, and `Doctor` are entity candidates. `birth_date` belongs to `Patient`; `appointment_at` belongs to `Appointment`. Phone number can be a patient attribute if only one number is needed; if multiple numbers, verification, and history are needed, consider a related entity. Appointments reference the patient and doctor via identifiers.

### Exercise 2 — Why Avoid Email as Primary Key?

Customer 42 changes email from `lan@example.test` to `lan.new@example.test`. Should existing orders change who the buyer is?

**Answer:** No. If `customer_id = 42` is a stable identifier, existing orders continue referencing customer 42; only the email attribute is updated per business rules. Email may still need uniqueness enforcement without being the primary key.

### Exercise 3 — Which Entity Owns the Attribute?

In one order, a customer buys two copies of `BOOK-DB01` at unit price 120,000 VND. The next day, the store lists the book at 130,000 VND. Where should `quantity` and `unit_price` for that purchase be stored?

**Answer:** `quantity` and `unit_price` for the purchase belong to `OrderItem`. `Product.current_price` reflects the current price; do not auto-update prices already recorded on order lines.

### Exercise 4 — Composite Keys

Table `order_items` uses primary key `(order_id, line_no)`. Two rows exist: `(1001, 1)` and `(1002, 1)`. Is this a primary key collision?

**Answer:** No, because the two **pairs** of values differ. `line_no = 1` is only unique within a single order; it is not a table-wide identifier on its own.

### Exercise 5 — Many-to-Many Relationships

A learner can enroll in many courses, and a course can have many learners. Each enrollment has `enrolled_at` and `result`. Where should these two attributes be placed?

**Suggested Answer:** Create an associative entity `Enrollment` between `Student` and `Course`, holding `enrolled_at` and `result`. Choose the right identity: if each learner enrolls once per course, `(student_id, course_id)` can work; if re-enrollment across multiple terms is allowed, include term/attempt or an `enrollment_id`.

### Exercise 6 — Missing Constraint

`OrderItem` already has a foreign key pointing to `Order`. Does that guarantee every `confirmed` order has at least one line?

**Answer:** No. A foreign key only guarantees **if an order line exists, the referenced order must exist**. Requiring confirmed orders to have lines needs a confirmation rule checked inside a transaction or a suitable DBMS mechanism.

### Exercise 7 — Code Scope

Two stores A and B both have display order number `1001`. Propose how to distinguish them when loading into an analytical warehouse.

**Answer:** Use a composite identifier like `(store_id, local_order_no)` if the organization guarantees uniqueness for that pair, or map to a global `order_id`; when distinguishing source systems is also needed, keep `source_system`. Never treat two orders sharing number 1001 as the same order.

### Exercise 8 — Separate Entity for Address?

An order must store the delivery address at order checkout. Customers can change their default address later. Should the order merely point to the customer's current address record?

**Suggested Answer:** Not if history must preserve the exact address delivered/committed to. Store an **address snapshot on the order** or an immutable address version; base the choice on reuse, mutability, and traceability needs.

### Exercise 9 — SQL with Identifiers

To retrieve order 1001 and the customer's name, why is joining on `orders.customer_id = customers.customer_id` more accurate than joining on customer name?

**Answer:** Constrained identifiers pinpoint exactly which customer placed the order; names can collide or change. Joining by name can mismatch or duplicate rows.

### Exercise 10 — Order Lines and Display Position

If `line_no` is part of the primary key `(order_id, line_no)` and the UI lets users drag-and-drop to reorder lines, should `line_no` be renumbered on every drag-and-drop?

**Suggested Answer:** Avoid mutating a key that is being referenced. You can add a separate `sort_position` for display order while keeping `line_no` stable as an identifier component, or design a separate `order_item_id`. If the key truly must change, ensure all references are updated consistently.

## Key Takeaways

**Good entity modeling begins with accurately identifying what exists, what data describes it, and how to recognize the same object across changes.** Entities have identity and lifecycles; attributes have meanings, domains, and owners; identifiers must be sufficiently unique and stable within the business scope.

When translating to the relational model, **primary keys** identify rows, **foreign keys** link rows, and `NOT NULL`, `UNIQUE`, and `CHECK` protect part of data integrity. Do not mistake names, emails, local codes, or **UI display order numbers** for durable identifiers without verifying their rules. Finally, test the model against real create, update, delete, link, and lookup operations — because **correct data is not just data that can be stored, but data that continues to represent the business accurately as the system evolves**.
