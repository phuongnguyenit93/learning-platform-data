# Drawing ER Models, Identifying Relationships and Optionality

## Practice Objectives

After this practice lesson, learners will be able to:

1. Read business requirements and translate nouns, events, and rules into entities, attributes, and relationships.
2. Identify primary keys, foreign keys, and associative entities for many-to-many relationships.
3. Explicitly specify cardinality and optionality/participation at both ends of a relationship.
4. Distinguish between one-to-one, one-to-many, many-to-many, and recursive relationships.
5. Draw ERDs using Crow's Foot notation, validate the model against business rules, and translate the model into table structures.
6. Identify assumptions that must be confirmed before implementing the model in a database.

This lesson belongs to the **Integrated Exercises** chapter of the `DATABASE_FUNDAMENTALS` module. It focuses on moving from business descriptions to an Entity-Relationship (ER) model, specifically addressing two frequently confused questions: **how many entities on the other side can one entity link to**, and **whether that link is mandatory**.

We will use an online retail system as a running scenario. Examples translate into relational schemas and PostgreSQL SQL so learners can verify the model after drawing it.

## 1. Reading Requirements Before Drawing

A good ERD starts from clear business rules, not from arbitrarily placing rectangles and connecting lines.

Scenario:

An online store needs to manage customers, orders, products, and payments. Each customer has a unique ID, full name, and email. In this exercise, email is assumed to be mandatory and unique. A customer may have placed no orders or may place many orders. Each order belongs to exactly one customer. An order has a unique ID, creation timestamp, and status.

An order must have at least one line item. Each line item records the ordered product, quantity, and unit price at purchase time. A product may never appear in any order or may appear in many line items. Each line item belongs to exactly one order and references exactly one product.

An order may have no payments yet or may have one or more payments. Each payment belongs to exactly one order and has a transaction ID, timestamp, and amount. The store also classifies products into categories: a product belongs to exactly one category, and a category may have no products yet or may have many products.

### 1.1. Breaking Descriptions into Rules

| Statement in Requirements | Rule for the Model |
| --- | --- |
| A customer may have placed no orders or may place many orders. | `CUSTOMER` participates in a relationship with `ORDER` with a count from 0 to many. |
| Each order belongs to exactly one customer. | Each `ORDER` must link to exactly 1 `CUSTOMER`. |
| An order must have at least one line item. | Each `ORDER` has from 1 to many `ORDER_ITEM`s. |
| Each line item belongs to exactly one order. | Each `ORDER_ITEM` must link to exactly 1 `ORDER`. |
| A product may never have been ordered. | `PRODUCT` can link to 0 line items. |
| A line item references exactly one product. | Each `ORDER_ITEM` must link to exactly 1 `PRODUCT`. |
| An order may have no payments or many payments. | `ORDER` links to `PAYMENT` with 0 to many on the order's side. |
| A product belongs to exactly one category. | Each `PRODUCT` must belong to exactly 1 `CATEGORY`. |

Phrases to pay attention to:

- **"exactly one," "must have," "always belongs to"** usually indicate `min = 1` and `max = 1` on the described entity's side.
- **"may have none," "optional," "may not occur"** usually indicate `min = 0`.
- **"many," "one or more," "unlimited"** usually indicate `max = N`.
- **"at most one"** indicates `max = 1`; `min` may be 0 or 1 depending on the business rule.

Do not infer optionality solely from cardinality. "A customer has many orders" does not tell us whether a newly created customer is required to place an order. You must read "may have placed no orders" to determine `min = 0`.

## 2. Distinguishing Cardinality and Optionality

These two concepts answer two different questions:

- **Cardinality (maximum count):** At most how many records on the other side can one record on this side link to? Usually denoted by `1` or `N`.
- **Optionality/participation (minimum count):** Is a record required to participate in the relationship? Usually denoted by `0` or `1`.

In min-max notation, each end of a relationship is written as a pair `(min, max)`:

| Notation | Meaning |
| --- | --- |
| `(0,1)` | Zero or at most one. |
| `(1,1)` | Mandatory, exactly one. |
| `(0,N)` | Optional (zero) or many. |
| `(1,N)` | Mandatory at least one, possibly many. |

For example, the `CUSTOMER` — `ORDER` relationship:

- Looking from one `CUSTOMER`: has `(0,N)` `ORDER`s.
- Looking from one `ORDER`: has `(1,1)` `CUSTOMER`.

This means a customer can exist without orders, whereas an order cannot exist without a customer.

### 2.1. Crow's Foot Notation

Crow's Foot places symbols at each end of a relationship line:

| Symbol at One End | Min-Max | Meaning |
| --- | --- | --- |
| Circle + crow's foot | `(0,N)` | Zero or many. |
| Bar + crow's foot | `(1,N)` | One or many. |
| Circle + bar | `(0,1)` | Zero or one. |
| Two bars | `(1,1)` | Exactly one, mandatory. |

In an ERD, the symbol placed next to an entity describes how many records of that entity can connect to a single record on the opposite side. Therefore, you must read relationships from both directions rather than just looking at which end has the crow's foot.

### 2.2. Visual Example

```mermaid
erDiagram
    CUSTOMER ||--o{ SALES_ORDER : places
    SALES_ORDER ||--|{ ORDER_ITEM : contains
    PRODUCT ||--o{ ORDER_ITEM : appears_in
    CATEGORY ||--o{ PRODUCT : classifies
    SALES_ORDER ||--o{ PAYMENT : receives
```

Reading each relationship:

- `CUSTOMER ||--o{ SALES_ORDER`: Each order has exactly one customer; a customer may have zero or many orders.
- `SALES_ORDER ||--|{ ORDER_ITEM`: Each line item belongs to exactly one order; each order has at least one line item.
- `PRODUCT ||--o{ ORDER_ITEM`: Each line item references exactly one product; a product may appear in zero or many line items.
- `CATEGORY ||--o{ PRODUCT`: Each product belongs to one category; a category may have zero products.
- `SALES_ORDER ||--o{ PAYMENT`: Each payment belongs to one order; an order may have zero or many payments.

The diagram expresses rules at the conceptual level. When implementing with foreign keys, certain rules such as "each order must have at least one line item" require additional mechanisms and are not enforced by standard foreign keys alone.

## 3. Finding Entities and Attributes

An **entity** is an object or concept that requires storing dedicated data, can be uniquely identified, and has a lifecycle within the business scope.

In the retail scenario:

| Entity | Example Attributes | Identifying Key |
| --- | --- | --- |
| `CUSTOMER` | `customer_id`, `full_name`, `email` | `customer_id` |
| `SALES_ORDER` | `order_id`, `customer_id`, `created_at`, `status` | `order_id` |
| `PRODUCT` | `product_id`, `category_id`, `product_name`, `current_price` | `product_id` |
| `CATEGORY` | `category_id`, `category_name` | `category_id` |
| `ORDER_ITEM` | `order_id`, `line_no`, `product_id`, `quantity`, `unit_price` | `order_id + line_no` |
| `PAYMENT` | `payment_id`, `order_id`, `transaction_ref`, `paid_at`, `amount` | `payment_id` |

### 3.1. How to Identify Entities

When reading requirements, ask yourself:

1. Does this object have multiple attributes that need to be stored?
2. Can it exist independently of a specific event?
3. Does it need to be looked up, updated, or referenced from multiple places?
4. Does it have its own identifier or identification rules?

For example:

- Customers and products are clear entities.
- An order is an entity because it has status, creation time, and a processing lifecycle.
- A line item is an associative entity because it records the relationship between an order and a product while having its own attributes such as quantity and unit price.
- "Shipping address at order placement" might need to be stored as a snapshot on the order, even if the customer also has a table of current addresses.

Not every noun in the requirements becomes a table. A simple attribute like `full_name` is typically a column; a concept with its own lifecycle, multiple attributes, and distinct relationships may be an entity.

### 3.2. Mandatory and Optional Attributes

Beyond relationship optionality, attributes themselves can also be mandatory or optional:

- `NOT NULL`: a value must be present in every row.
- Nullable: the value is unknown, not applicable, or not yet provided depending on data semantics.

For example:

- `CUSTOMER.full_name` can be `NOT NULL`.
- `CUSTOMER.email` can be `NOT NULL` if the business requires an email for every customer; if customers can register via another method, it may be optional.
- `PAYMENT.paid_at` may not exist yet while the payment record is in an initialized state, depending on the state model.

Column `NOT NULL` and relationship optionality are two distinct constraint levels. A `NOT NULL` foreign key usually indicates that the child record must reference a parent record; a `NOT NULL` attribute column simply indicates that the attribute's value must be present.

## 4. Identifying Keys and Associative Entities

### 4.1. Primary Keys

Every entity needs a way to identify a record:

- Use a natural key if the value is unique, stable, and fits business rules.
- Use a surrogate key such as an integer or UUID when natural keys can change, are long, or encode meanings that shouldn't be tied into relationships.
- A primary key must be unique and non-null.

In the example, `customer_id`, `order_id`, `product_id`, and `payment_id` are surrogate keys.

### 4.2. Many-to-Many Relationships Require Associative Entities

An order has many products; a product can appear in many orders. This is an N:N relationship between `SALES_ORDER` and `PRODUCT`.

In the relational model, do not store a repeating list of `product_id` values inside a single order column. Instead, create an associative entity `ORDER_ITEM`:

```mermaid
erDiagram
    SALES_ORDER ||--|{ ORDER_ITEM : has
    PRODUCT ||--o{ ORDER_ITEM : referenced_by
    SALES_ORDER {
        bigint order_id PK
    }
    PRODUCT {
        bigint product_id PK
    }
    ORDER_ITEM {
        bigint order_id PK, FK
        integer line_no PK
        bigint product_id FK
        integer quantity
        numeric unit_price
    }
```

`ORDER_ITEM` can use a composite key `(order_id, line_no)` because line numbers only need to be unique within an order. `product_id` is a foreign key referencing `PRODUCT`.

The unit price at purchase time must be stored in `ORDER_ITEM`. If you only reference `PRODUCT.current_price`, whenever a product's price changes, the historical value of past orders would change as well, corrupting transaction history.

### 4.3. Choosing Keys for Associative Entities

| Approach | Example | When Appropriate |
| --- | --- | --- |
| Composite key of two foreign keys | `(order_id, product_id)` | A product appears at most once per order. |
| Composite key with line number | `(order_id, line_no)` plus `product_id` | A product can appear in multiple lines of the same order, or line order must be preserved. |

Do not choose composite keys purely out of habit. Read the business rules regarding line items, product bundling, promotions, and edit history.

## 5. Exercise 1 — Identifying Relationships and Optionality

For each relationship, fill in min-max for both ends:

| Relationship | From First Side | From Second Side |
| --- | --- | --- |
| `CUSTOMER` — `SALES_ORDER` | One `CUSTOMER` has `(0,N)` `SALES_ORDER`s. | One `SALES_ORDER` has `(1,1)` `CUSTOMER`. |
| `SALES_ORDER` — `ORDER_ITEM` | One `SALES_ORDER` has `(1,N)` `ORDER_ITEM`s. | One `ORDER_ITEM` has `(1,1)` `SALES_ORDER`. |
| `PRODUCT` — `ORDER_ITEM` | One `PRODUCT` has `(0,N)` `ORDER_ITEM`s. | One `ORDER_ITEM` has `(1,1)` `PRODUCT`. |
| `CATEGORY` — `PRODUCT` | One `CATEGORY` has `(0,N)` `PRODUCT`s. | One `PRODUCT` has `(1,1)` `CATEGORY`. |
| `SALES_ORDER` — `PAYMENT` | One `SALES_ORDER` has `(0,N)` `PAYMENT`s. | One `PAYMENT` has `(1,1)` `SALES_ORDER`. |

### 5.1. Self-Check Questions

For each relationship, answer:

1. Can a record on side A exist without linking to side B?
2. Can a record on side B exist without linking to side A?
3. At most how many records can exist on the other side?
4. Is this rule a business rule only, or is it already enforced by a constraint?

Example with `CUSTOMER` — `SALES_ORDER`:

- A new customer may not have placed an order yet: `CUSTOMER` participates optionally.
- An order must have a customer: `SALES_ORDER` participates mandatorily.
- A customer can place many orders: the `ORDER` side is many.
- An order belongs to only one customer: the `CUSTOMER` side is one.

## 6. Translating ERD to a Relational Schema

Basic conversion rules:

1. Each strong entity typically becomes a table.
2. Simple attributes become columns.
3. Identifying keys become `PRIMARY KEY`.
4. 1:N relationships normally place the foreign key on the N side.
5. 1:1 relationships can place the foreign key on one side with `UNIQUE`; choose the side based on optionality and lifecycle.
6. N:N relationships become a junction/associative table containing foreign keys from both sides.
7. Mandatory participation on a reference is normally expressed with `NOT NULL` on the foreign key.

### 6.1. PostgreSQL DDL Example

```sql
CREATE TABLE customer (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE
);

CREATE TABLE category (
    category_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    category_name TEXT NOT NULL UNIQUE
);

CREATE TABLE product (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    category_id BIGINT NOT NULL
        REFERENCES category(category_id),
    product_name TEXT NOT NULL,
    current_price NUMERIC(12, 2) NOT NULL
        CHECK (current_price >= 0)
);

CREATE TABLE sales_order (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES customer(customer_id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status TEXT NOT NULL
);

CREATE TABLE order_item (
    order_id BIGINT NOT NULL
        REFERENCES sales_order(order_id),
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id BIGINT NOT NULL
        REFERENCES product(product_id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, line_no)
);

CREATE TABLE payment (
    payment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL
        REFERENCES sales_order(order_id),
    transaction_ref TEXT UNIQUE,
    paid_at TIMESTAMPTZ,
    amount NUMERIC(12, 2) NOT NULL CHECK (amount > 0),
    status TEXT NOT NULL
);
```

The constraints above enforce several rules:

- A product must reference an existing category.
- An order must reference an existing customer.
- Each line item must reference an existing order and product.
- Quantities must be positive; unit prices and current prices must be non-negative.
- Each line within an order has a unique line number.
- Emails and transaction references do not duplicate when present.

The schema above does not yet enforce that every `SALES_ORDER` has at least one `ORDER_ITEM`. A foreign key from `ORDER_ITEM` to `SALES_ORDER` only guarantees that a line item does not reference a non-existent order; it does not force every order to have children. A standard `CHECK` constraint also cannot count rows in another table. The minimum-one-line-item rule must be controlled in the order creation transaction, via a properly designed constraint trigger, or through a business workflow check before the order transitions to a valid active state.

## 7. One-to-One Relationships and Optionality

A 1:1 relationship occurs when each record on either side links to at most one record on the other side. For example, a login account may have a dedicated settings profile; a settings profile belongs to exactly one account.

However, min-max must still be defined:

- One `ACCOUNT` may have 0 or 1 `PROFILE`: `(0,1)` on the `PROFILE` side.
- Every `PROFILE` must belong to exactly 1 `ACCOUNT`: `(1,1)` on the `ACCOUNT` side.

This can be implemented with a `UNIQUE` foreign key:

```sql
CREATE TABLE account (
    account_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    username TEXT NOT NULL UNIQUE
);

CREATE TABLE account_profile (
    profile_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    account_id BIGINT NOT NULL UNIQUE
        REFERENCES account(account_id),
    display_name TEXT
);
```

`UNIQUE(account_id)` ensures an account does not have more than one profile. `NOT NULL` ensures a profile always belongs to an account. Yet this structure still allows an account without a profile; that reflects optionality on the account side.

If the business requires every account to always have a profile, a foreign key placed on `profile` is insufficient to enforce the reverse direction. Both can be created within the same transaction and validated at the business layer, or enforced with appropriate constraints/triggers matching the model.

## 8. Recursive (Self-Referencing) Relationships

An entity can link to itself. For example, an employee may report to another employee manager:

```mermaid
erDiagram
    EMPLOYEE o|--o{ EMPLOYEE : manages
```

Interpretation:

- An employee may have no direct manager (e.g., a director) or have exactly one manager.
- A manager may have zero or many direct reports.

Implemented via a self-referencing foreign key:

```sql
CREATE TABLE employee (
    employee_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name TEXT NOT NULL,
    manager_id BIGINT REFERENCES employee(employee_id),
    CHECK (manager_id IS NULL OR manager_id <> employee_id)
);
```

`manager_id` permits `NULL`, so an employee can exist without a manager. The foreign key ensures the referenced manager exists. `CHECK` prevents an employee from being their own manager, though it does not prevent longer cycles like A manages B, B manages C, and C manages A. If the business forbids all cycles, additional checks are needed on updates.

## 9. Exercise 2 — Drawing an ERD for a Library System

Requirements:

- A member may borrow books multiple times or may never have borrowed any.
- Each loan belongs to exactly one member.
- A loan must include at least one book.
- A book title may never have been borrowed or may appear in many loans.
- Items in a loan can be returned on different dates; each loan line records the loan's due date and actual return date.

Identify:

1. The core entities.
2. What associative entity is needed?
3. Cardinality and optionality at both ends.
4. Primary keys and foreign keys for each table.
5. Which constraints can be expressed via `NOT NULL`, `UNIQUE`, `CHECK`, and `FOREIGN KEY`?

### 9.1. Analysis Hints

Core entities may include:

- `MEMBER`: library member.
- `LOAN`: a borrowing event/transaction.
- `BOOK`: book title.
- `LOAN_ITEM`: each individual book entry within a loan.

Relationships:

| Relationship | Min-Max |
| --- | --- |
| `MEMBER` — `LOAN` | One `MEMBER` has `(0,N)` `LOAN`s; one `LOAN` has `(1,1)` `MEMBER`. |
| `LOAN` — `LOAN_ITEM` | One `LOAN` has `(1,N)` `LOAN_ITEM`s; one `LOAN_ITEM` has `(1,1)` `LOAN`. |
| `BOOK` — `LOAN_ITEM` | One `BOOK` has `(0,N)` `LOAN_ITEM`s; one `LOAN_ITEM` has `(1,1)` `BOOK`. |

### 9.2. Reference ERD

```mermaid
erDiagram
    MEMBER ||--o{ LOAN : makes
    LOAN ||--|{ LOAN_ITEM : includes
    BOOK ||--o{ LOAN_ITEM : borrowed_as
    MEMBER {
        bigint member_id PK
        text full_name
    }
    LOAN {
        bigint loan_id PK
        bigint member_id FK
        timestamptz borrowed_at
    }
    BOOK {
        bigint book_id PK
        text title
    }
    LOAN_ITEM {
        bigint loan_id PK, FK
        integer line_no PK
        bigint book_id FK
        date due_date
        date returned_at
    }
```

This model tracks book titles rather than individual physical copies. If the library holds multiple physical copies of the same title and needs to know precisely which physical copy is checked out, a `BOOK_COPY` entity with its own copy barcode/ID is needed; `LOAN_ITEM` will then reference `BOOK_COPY` instead of referencing only `BOOK`.

## 10. Exercise 3 — Validating the Model Against Edge Cases

An ERD can look plausible and still contradict business reality. Test the following scenarios:

| Scenario | Question to Ask |
| --- | --- |
| Newly registered customer, no purchases yet | Does the model allow a `CUSTOMER` without an `ORDER`? |
| Newly created order, no line items added yet | Is this a valid temporary state or an invalid order? |
| Newly created product, never sold yet | Does the model allow a `PRODUCT` without an `ORDER_ITEM`? |
| An order paid in multiple installments | Does `PAYMENT` allow multiple rows sharing the same `order_id`? |
| Same product appears twice in the same order | Does the `ORDER_ITEM` key allow two lines with the same `product_id`? |
| Category with no products | Can a `CATEGORY` exist independently? |
| Senior employee with no manager | Does `manager_id` allow `NULL`? |

If the model's answer differs from the business's answer, adjust cardinality, optionality, or constraints.

### 10.1. Rules Not Expressible by Relationship Lines Alone

Some complex rules require additional constraints or logic:

- Every confirmed order must have at least one line item.
- Total payments must not exceed the amount due, unless the business supports refunds/adjustments.
- A product can only be sold if it is active.
- An employee cannot be a subordinate of one of their own descendants.
- Actual return date cannot be earlier than the borrow date.

An ERD describes structure and relationships, but it does not automatically capture all temporal, state-based, and cross-row rules. Document these business rules separately to implement them with `CHECK`, `FK`, `UNIQUE`, triggers, transactions, or application logic as appropriate.

## 11. Step-by-Step Process for Drawing an ERD

Use the following workflow for a new problem:

1. **Read requirements:** Highlight nouns, verbs, quantifiers, and mandatory indicators.
2. **List entities:** Identify objects with distinct identities and lifecycles.
3. **List attributes:** Identify descriptive attributes, optional attributes, and attributes that should become separate entities.
4. **Choose keys:** Look for stable natural keys or surrogate keys; define composite keys where needed.
5. **Identify relationships:** Use business verbs to name relationships.
6. **Specify min-max at both ends:** Answer minimum and maximum participation separately.
7. **Resolve N:N relationships:** Create associative entities and place relationship attributes inside them.
8. **Draw the ERD:** Use a consistent notation, explicitly marking PK/FK and relationship names.
9. **Test edge cases:** Check standalone existence, empty/missing relations, and intermediate states.
10. **Translate to a relational schema:** Place FKs on the N side, add `UNIQUE` for 1:1, `NOT NULL` for mandatory references, and `CHECK` for value domains.
11. **Cross-check requirements:** Ensure every major business statement maps to a corresponding rule or constraint.

### 11.1. Pre-Submission ERD Checklist

- [ ] Every entity has a clear primary key.
- [ ] Attributes are placed on the right entity.
- [ ] Every relationship is named and readable from both directions.
- [ ] Cardinality is specified for both ends.
- [ ] Optionality is specified for both ends.
- [ ] N:N relationships have associative entities.
- [ ] 1:1 relationships have appropriate uniqueness rules.
- [ ] Foreign keys are placed on the correct side.
- [ ] Mandatory participation rules are distinguished from attribute `NOT NULL` constraints.
- [ ] Business rules not directly expressible in the ERD are documented separately.
- [ ] The model has been tested against zero-related-data, multi-record, and edge-case scenarios.

## 12. Common Design Mistakes

**Mistake 1 — Writing only `1:N` without optionality.**  
`(0,N)` and `(1,N)` carry different business meanings. Define `min` at each end.

**Mistake 2 — Assuming a `1:N` relationship means the N side is always mandatory.**  
Maximum cardinality N tells nothing about `min`. An N-side record may or may not be required to reference the 1 side depending on the business.

**Mistake 3 — Placing the foreign key on the 1 side in a `1:N` relationship.**  
Normally the FK resides on the N side so each N-side record references one 1-side record.

**Mistake 4 — Storing a list of IDs in a single column to represent N:N.**  
This breaks FK enforcement, querying, updates, and data integrity. Use an associative/junction table.

**Mistake 5 — Omitting relationship attributes when creating a junction table.**  
Quantity, unit price at purchase, or start/end dates belong to the relationship itself and should live in the associative entity.

**Mistake 6 — Assuming `NOT NULL` guarantees every parent entity has children.**  
`NOT NULL` on an FK guarantees a child row references a parent; it does not force every parent row to have at least one child.

**Mistake 7 — Using `UNIQUE` without considering `NULL`.**  
In PostgreSQL, `UNIQUE` by default allows multiple rows with `NULL` in the constrained column; if the business requires a value to be present and unique, both `NOT NULL` and `UNIQUE` are typically needed.

**Mistake 8 — Choosing a composite key that fails to reflect line item rules.**  
If the same product can appear multiple times in a single order, `(order_id, product_id)` is insufficient; `line_no` may be needed.

**Mistake 9 — Letting historical data depend on current attributes.**  
Unit price at order placement must be stored on the order line; do not derive it from the product's current price.

**Mistake 10 — Assuming the ERD expresses all business rules.**  
Cross-row, temporal, or state-transition rules require additional constraints and logic.

## 13. Self-Check Questions

**Question 1.** A customer may have placed no orders yet, but every order must belong to exactly one customer. What are the min-max values for `CUSTOMER` and `SALES_ORDER`?

*Suggested answer:* `CUSTOMER` has `(0,N)` `SALES_ORDER`; `SALES_ORDER` has `(1,1)` `CUSTOMER`.

**Question 2.** How do cardinality and optionality differ?

*Suggested answer:* Cardinality describes the maximum count; optionality describes the minimum count and whether participation is mandatory.

**Question 3.** How is an N:N relationship between orders and products converted into tables?

*Suggested answer:* Create an associative table `ORDER_ITEM` holding FKs to `SALES_ORDER` and `PRODUCT`, while storing relationship attributes like quantity and unit price.

**Question 4.** Why does `NOT NULL` on `order_item.order_id` not guarantee every order has at least one line item?

*Suggested answer:* It only forces each line item to reference an order; it does not force every order to have at least one line item.

**Question 5.** A category may have no products yet. What is the min-max of `CATEGORY` with respect to `PRODUCT`?

*Suggested answer:* One `CATEGORY` has `(0,N)` `PRODUCT`; each `PRODUCT` belongs to `(1,1)` `CATEGORY` if requirements state a product must belong to exactly one category.

**Question 6.** When should you use the composite key `(order_id, line_no)` for `ORDER_ITEM`?

*Suggested answer:* When line numbers are unique within each order and the same product can appear on multiple lines.

**Question 7.** How is a 1:1 relationship represented in a relational model?

*Suggested answer:* Place an FK on one side and add `UNIQUE` to limit it to at most one linked record; add `NOT NULL` if the reference on that side is mandatory.

**Question 8.** Why is a relationship line in an ERD insufficient to enforce the rule "a confirmed order must have at least one line item"?

*Suggested answer:* The FK enforces the reference direction from line item to order, not the reverse; transactions, triggers, or status-validation logic are required.

**Question 9.** How is a relationship where an employee reports to another employee modeled?

*Suggested answer:* A recursive/self-referencing relationship, typically using `manager_id` as an FK referencing `employee.employee_id`.

**Question 10.** Before finalizing an ERD, what scenarios should be checked?

*Suggested answer:* Entities existing independently, zero relationships, multiple relationships, incomplete states, `NULL` values, edge cases, and business rules not expressible directly in the ERD.

## Summary

Drawing an ERD is the process of turning business requirements into verifiable entities, attributes, keys, and relationships. For every relationship, determine **min-max at both ends** separately: cardinality answers at most how many records can link, while optionality answers whether a link is mandatory. Crow's Foot notation displays both visually.

When translating to a relational model, 1:N relationships normally place the FK on the N side, 1:1 relationships require `UNIQUE`, and N:N relationships require an associative table. `NOT NULL` on an FK guarantees a child row has a parent, not that every parent row has a child. Always validate the ERD against edge cases and document business rules requiring extra constraints or logic separately.
