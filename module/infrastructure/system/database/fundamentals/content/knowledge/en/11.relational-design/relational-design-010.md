# Designing Reference Data, Statuses, and Units of Measure

> **Chapter:** Relational Design  
> **Module:** DATABASE_FUNDAMENTALS

A sales system stores an order with status `CONFIRMED`, a rice product with quantity `1.250`, and a price of `20.000`. Without knowing what `CONFIRMED` means, whether `1.250` is measured in **kg** or **g**, and whether `20.000` is **VND/kg** or **VND/piece**, these numbers and codes are insufficient to process the order accurately.

Three seemingly small data groups that determine the quality of a relational design are:

1. **Reference data:** controlled code lists shared across many records, such as order status codes, measurement kinds, and unit codes.
2. **Business state:** the current situation of an entity within its lifecycle, such as `DRAFT`, `CONFIRMED`, or `SHIPPED`, along with rules governing valid state transitions.
3. **Units of measure:** the quantitative meaning of a number, such as `kg`, `g`, `L`, `mL`, or `pcs`, together with conversion rules and precision.

Good design must both help users interpret values and enable the DBMS to enforce verifiable constraints, supporting SQL, transactions, concurrency, indexes, service integrations, and analytics. This lesson belongs to **DATABASE_FUNDAMENTALS**, directly connecting relational/non-relational models, table structures, keys, normalization, basic SQL, and data operations.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **reference data**, **master data**, **transactional data**, and **event/historical data**.
2. Choose how to represent controlled catalogs using **foreign keys**, `CHECK`, enum types, or other solutions per requirements.
3. Design **stable codes**, display labels, effective status, and policies for changing reference codes.
4. Model **current state**, **valid state transitions**, and **state transition history** without confusing them.
5. Store quantities, units of measure, measurement kinds, and unit prices under an explicit contract; control unit conversions.
6. Use **primary keys, composite foreign keys, `UNIQUE`, `NOT NULL`, `CHECK`**, and transactions to protect integrity.
7. Analyze common errors involving normalization, missing data, deprecated codes, concurrency, and reporting.

## 1. Distinguishing Data Categories Before Designing Tables

In a sales application, not every table plays the same role.

| Data Category | Characteristics | Examples |
|---|---|---|
| **Reference data** | Controlled, reused catalog of accepted values, usually relatively small | `order_statuses`, `measurement_units` |
| **Master data** | Profiles of relatively long-lived business objects | `products`, `customers` |
| **Transactional data** | Generated when business operations execute | `orders`, `order_lines`, `payments` |
| **Event/historical data** | Records what happened along with timestamp/change source | `order_status_history`, quantity adjustment logs |

For example, row `('CONFIRMED', 'Confirmed')` in the status table is **reference data**. Order `DH-DEMO-001` having status `CONFIRMED` is **transactional data**. The order transitioning from `DRAFT` to `CONFIRMED` at 10:00 is a **business event** if recorded.

Do not confuse "reference" with "never changes." Display names, availability, regulations, or catalog versions can change over time. Nor should you confuse "master data" with "reference data": product `GAO-001` is an independently managed business entity, not merely a shared enumerated value.

### Why Not Repeat Both Code and Label in Every Row?

The following orders design looks simple:

| order_code | status_code | status_label |
|---|---|---|
| DH001 | DRAFT | Nháp |
| DH002 | DRAFT | Bản nháp |
| DH003 | CONFIRMED | Xác nhận |

If `status_label` should be determined by `status_code`, storing both redundantly in every order risks **update anomalies**: the same `DRAFT` code displaying inconsistent labels.

Normalize into two tables:

```text
order_statuses(status_code PK, display_name, ...)
orders(order_id PK, status_code FK -> order_statuses.status_code, ...)
```

Each order stores the **code**, while labels are read from the catalog via `JOIN`. If you need to preserve **the label at document issuance time**, store a separate snapshot with clear historical semantics; that is an intentional business rule, distinct from copying labels for current display.

## 2. Designing Reference Data Tables

### 2.1. Codes, Labels, and Control Attributes

An order status table may include:

| Column | Meaning |
|---|---|
| `status_code` | Stable code referenced by tables and services |
| `display_name` | User-facing display label |
| `is_terminal` | Indicates whether the status is considered final in the current workflow |
| `is_selectable` | Allows selecting the status in certain future operations |
| `description` | Explains business rules if needed |

Codes should carry **consistent semantics**; do not use display labels as identifiers if labels can be translated or edited. For instance, `CONFIRMED` stays constant whether the UI renders "Đã xác nhận" or another language translation.

For a catalog shared across systems, document:

- **Namespace:** is the code unique system-wide, per tenant, or per source?
- **Owner:** which team/system has authority to issue, edit, or deprecate codes?
- **Code contract:** can a code be renamed or reused?
- **Effective period:** from what timestamp can a code be used for new data?
- **Compatibility:** will older systems recognize a newly added code?
- **Deletion rules:** what happens to historical transactional data referencing deprecated codes?

### 2.2. Creating a Status Catalog in PostgreSQL

SQL statements in this lesson use **PostgreSQL**. Syntax and feature support may differ in other DBMSs.

```sql
CREATE TABLE order_statuses (
    status_code VARCHAR(16) PRIMARY KEY,
    display_name VARCHAR(100) NOT NULL,
    is_terminal BOOLEAN NOT NULL DEFAULT FALSE,
    is_selectable BOOLEAN NOT NULL DEFAULT TRUE,
    description TEXT,
    CONSTRAINT ck_status_code_nonblank
        CHECK (BTRIM(status_code) <> '')
);

INSERT INTO order_statuses
    (status_code, display_name, is_terminal, is_selectable)
VALUES
    ('DRAFT',     'Nháp',          FALSE, TRUE),
    ('CONFIRMED', 'Đã xác nhận',   FALSE, TRUE),
    ('SHIPPED',   'Đã giao hàng',  TRUE,  TRUE),
    ('CANCELLED', 'Đã hủy',        TRUE,  TRUE);
```

In this example:

- `PRIMARY KEY(status_code)` guarantees codes are unique and non-`NULL`.
- `display_name` is not a key: it can change for presentation purposes.
- `is_terminal` records workflow semantics; it **does not automatically block state updates**.
- `is_selectable` helps the application avoid suggesting a code for new records, yet **foreign keys do not automatically reject** references to codes with `is_selectable = FALSE`.
- `description` can be `NULL`; if explanation is mandatory, add `NOT NULL` and content rules.

**Note:** marking `is_selectable = FALSE` is not deleting the record. A deprecated status may still need to stay so historical orders remain readable.

### 2.3. Foreign Keys Protect Valid Catalog Membership

Suppose the orders table stores `status_code` referencing `order_statuses`. Then:

```sql
status_code VARCHAR(16) NOT NULL
            REFERENCES order_statuses(status_code)
```

The DBMS rejects an unknown code such as `'IN_TRANSIT_UNKNOWN'`. However, this condition only verifies **the code exists in the catalog**, not **whether transitioning from DRAFT to SHIPPED is permitted**. Those are two separate rules.

### 2.4. Lookup Table, CHECK, and ENUM: How to Choose?

| Representation | Example | Advantages | Limitations |
|---|---|---|---|
| **Lookup table + FK** | `orders.status_code` referencing `order_statuses` | Stores labels, descriptions, usage flags, validity; shared across tables | Must manage catalog data, JOINs, and change workflows |
| **CHECK with value list** | `CHECK (status IN ('DRAFT','CONFIRMED'))` | Concise when value set is tiny and rarely changes | Adding a code typically requires schema alteration; hard to attach metadata |
| **DBMS ENUM** | PostgreSQL ENUM type | Data type constrains values; concise definitions | Modifying value sets, integration, and portability depend on DBMS |
| **Free text** | Unconstrained `status TEXT` | Easy to insert new values | Prone to typos, inconsistent codes, and broken reports |

There is no rule that "every enumerated value must be its own table." When the set is tiny and fixed by software contracts, `CHECK` or ENUM can fit. When you need **metadata, multi-app sharing, localization, effective dates, or catalog administration**, a lookup table is usually more flexible.

### 2.5. Business Code or Technical Key for Reference Tables?

A very small status catalog can use `status_code` as its primary key because codes are short, stable, and meaningful across the system.

If the catalog aggregates data from multiple vendors where codes can change or collide across sources, a technical identifier `status_id` may make sense. Even then, add a uniqueness constraint on **(source_system, status_code)** matching the defined scope.

**A surrogate key does not prevent duplicate reference codes.** Always design business-code uniqueness regardless of whether the primary key is auto-incrementing or UUID.

## 3. Current State Differs from State Transition Rules

An order may carry current status `CONFIRMED`. Yet can it move directly from `DRAFT` to `SHIPPED`? Looking solely at the `status_code` column will not tell you.

In this example, the workflow is defined as:

```mermaid
flowchart LR
    D["DRAFT\nDraft"]
    C["CONFIRMED\nConfirmed"]
    S["SHIPPED\nShipped"]
    X["CANCELLED\nCancelled"]
    D --> C
    D --> X
    C --> S
    C --> X
```

This diagram means:

- `DRAFT → CONFIRMED`: allowed.
- `DRAFT → CANCELLED`: allowed.
- `CONFIRMED → SHIPPED`: allowed.
- `CONFIRMED → CANCELLED`: allowed.
- Direct transition `DRAFT → SHIPPED`: **not allowed** in the assumed model.
- `SHIPPED` and `CANCELLED` are **terminal states**, with no outgoing transitions defined.

These are **illustrative business rules**, not the sole valid order workflow. Real systems may include returns, failed deliveries, post-shipping cancellations, or intermediate states.

### 3.1. Storing Allowed State Transitions

A second reference table can declare the edges of the diagram:

```sql
CREATE TABLE order_status_transitions (
    from_status_code VARCHAR(16) NOT NULL
        REFERENCES order_statuses(status_code),
    to_status_code VARCHAR(16) NOT NULL
        REFERENCES order_statuses(status_code),
    PRIMARY KEY (from_status_code, to_status_code),
    CONSTRAINT ck_distinct_order_statuses
        CHECK (from_status_code <> to_status_code)
);

INSERT INTO order_status_transitions
    (from_status_code, to_status_code)
VALUES
    ('DRAFT', 'CONFIRMED'),
    ('DRAFT', 'CANCELLED'),
    ('CONFIRMED', 'SHIPPED'),
    ('CONFIRMED', 'CANCELLED');
```

The transition set is **process reference data**. However, merely creating `order_status_transitions` **does not yet force** every `UPDATE orders SET status_code = ...` to obey that table. The application or a DBMS enforcement mechanism must **actively check and enforce** the transition rules.

A transitions table can include authorized roles, business preconditions, or display ordering. Avoid turning it into a table with dozens of unclear boolean flags; each condition should be clearly defined and tested.

## 4. Designing Orders with Status Foreign Key and Version

Create `orders` with **order code**, **current status**, and **version number** supporting safe updates:

```sql
CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_code VARCHAR(30) NOT NULL UNIQUE,
    status_code VARCHAR(16) NOT NULL DEFAULT 'DRAFT'
        REFERENCES order_statuses(status_code),
    status_version BIGINT NOT NULL DEFAULT 0
        CHECK (status_version >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO orders (order_code)
VALUES ('DH-DEMO-001');
```

The rules:

- `status_code` always belongs to the `order_statuses` catalog.
- `DEFAULT 'DRAFT'` is the initial state assumed by this lesson.
- `status_version` helps detect cases where two processes modify status concurrently.
- `order_code` is the business code for order lookup; `order_id` is the technical key for referencing from other tables.

**Do not use `status_version` as a substitute for history.** Knowing the current version is 5 does not tell you what previous states were or who changed them.

### 4.1. Conditional Update Checking Transition Edges

In PostgreSQL, you can attempt transitioning an order from `DRAFT` to `CONFIRMED` in a single statement:

```sql
UPDATE orders AS o
SET
    status_code = 'CONFIRMED',
    status_version = o.status_version + 1
WHERE o.order_code = 'DH-DEMO-001'
  AND o.status_version = 0
  AND EXISTS (
      SELECT 1
      FROM order_status_transitions AS t
      WHERE t.from_status_code = o.status_code
        AND t.to_status_code = 'CONFIRMED'
  )
RETURNING o.order_id, o.order_code, o.status_code, o.status_version;
```

With the newly inserted sample row, successful execution yields `status_code = 'CONFIRMED'` and `status_version = 1`.

This statement combines:

1. **Locating the exact order** by business code.
2. **Checking the expected version** to avoid silently overwriting if another process already changed status.
3. **Validating the transition edge** against the currently stored status.
4. **Updating status and version in one statement**, returning the updated record on success.

If `RETURNING` yields **0 rows**, it could mean **order not found**, **version changed**, or **invalid transition**. The application must inspect the cause and return an informative message; never assume "no SQL error" means the transition succeeded.

**Scope of protection:** this pattern protects **write paths using this statement**. `order_status_transitions` is not automatically enforced by a column constraint on `orders.status_code`, so another direct `UPDATE` could bypass the rule. If every write path must strictly obey the transition graph, restrict update privileges or enforce checks inside the DBMS, such as via a properly designed and concurrency-tested procedure or trigger.

### 4.2. Concurrency and Additional Business Rules

Suppose two processes both read `status_version = 0`:

- Process A transitions `DRAFT → CONFIRMED` and bumps version to 1.
- Process B still tries to transition based on version 0.

The `status_version = 0` condition prevents B from **silently acting on stale state** after A updated first. B must re-read the status and decide whether to retry.

However, transition conditions are not the entirety of business rules. For instance, **confirming an order only when it has at least one line item**, or **shipping only after payment**. Such cross-table conditions require additional transaction, locking, or enforcement controls. Separate `SELECT` followed by `UPDATE` is not safe against concurrent writes on other connections.

## 5. Status History Is Event Data, Not a Lookup Catalog

Suppose you need to know **who** confirmed an order and **when**. Do not pile columns `status_1`, `status_2`, `status_3` onto the orders table.

A history table can look like:

```sql
CREATE TABLE order_status_history (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    from_status_code VARCHAR(16) NOT NULL
        REFERENCES order_statuses(status_code),
    to_status_code VARCHAR(16) NOT NULL
        REFERENCES order_statuses(status_code),
    changed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    changed_by VARCHAR(100) NOT NULL,
    reason TEXT
);
```

Each row describes a **state transition**, not an option in a catalog. If requirements mandate recording history for every transition, write **the `orders` update and the history insert in the same transaction**, or use a DBMS mechanism guaranteeing consistency between the two operations.

A safe application processing pattern can be:

1. Start a transaction; lock the order row or apply appropriate version conditions.
2. Read the prior status, validate the transition edge and other business preconditions.
3. Update status, increment version, and insert history accurately reflecting **from/to status**.
4. Commit if all steps succeed; roll back on error.

If history is written in a separate transaction, a failure between the two operations can leave **current status and history out of sync**. For transition events sent to external systems, also use reliable messaging mechanisms (such as the outbox pattern) and idempotency.

### Can Current Status Be Derived from History?

Yes, if the system stores **every event completely** and defines ordering, deduplication, and correction rules. However, storing only events and computing current status on read trades off query complexity and performance.

For many foundational applications, keeping `orders.status_code` for fast reads and `order_status_history` for auditing is easier to understand. In that setup, consistency between both places must be protected.

## 6. Units of Measure Must Tie to Measurement Kinds

The number `1.250` could mean **1.250 kg**, **1,250 g**, or **1.250 liters** depending on conventions. To prevent misinterpretation, model **measurement kinds**, **units**, and **precision**.

Some measurement kinds:

| Measurement Kind | Example Code | Common Units | Convertible Within the Same Kind? |
|---|---|---|---|
| **Mass** | `MASS` | kg, g | Yes: `1 kg = 1000 g` |
| **Volume** | `VOLUME` | L, mL | Yes: `1 L = 1000 mL` |
| **Count** | `COUNT` | pcs | Counted in whole pieces; converting with "box" requires product packaging rules |
| **Duration** | `DURATION` | seconds, minutes | Yes for fixed durations; calendar "months" have no fixed second count |

**Never add 3 kg directly to 2 liters** merely because both are `NUMERIC`. Conversion factors only make sense between units of the same measurement kind or with an explicitly defined **physical/business conversion rule**, such as converting mass to volume via material density.

### 6.1. Standardizing Units: Raw Value, Unit Code, and Base Unit

Two common approaches:

- **Store in a fixed unit:** column `weight_g BIGINT` always stores grams, convenient when all data shares one kind and resolution.
- **Store alongside a unit code:** `quantity NUMERIC` and `unit_code`; suitable when users enter multiple units, original units must be preserved, or products span multiple kinds.

When multiple measurement kinds exist, a unit code alone does not reveal valid conversions. You can create `measurement_kinds` and `measurement_units`, where each unit belongs to **one measurement kind** and carries a factor to **the base unit** chosen for that kind.

Example selection:

- `MASS`: base unit is **kg**; factors `kg → kg = 1`, `g → kg = 0.001`.
- `VOLUME`: base unit is **L**; factors `L → L = 1`, `mL → L = 0.001`.
- `COUNT`: base unit is **pcs**; factor `pcs → pcs = 1`.

These are **internal conventions of this example**, not necessarily identical to SI base units used across all domains.

### 6.2. Creating Unit Reference Tables

```sql
CREATE TABLE measurement_kinds (
    kind_code VARCHAR(16) PRIMARY KEY,
    display_name VARCHAR(80) NOT NULL
);

CREATE TABLE measurement_units (
    unit_code VARCHAR(16) PRIMARY KEY,
    kind_code VARCHAR(16) NOT NULL
        REFERENCES measurement_kinds(kind_code),
    display_name VARCHAR(80) NOT NULL,
    to_base_factor NUMERIC(24,12) NOT NULL
        CHECK (to_base_factor > 0),
    CONSTRAINT uq_unit_kind_code UNIQUE (kind_code, unit_code)
);

INSERT INTO measurement_kinds (kind_code, display_name)
VALUES
    ('MASS', 'Khối lượng'),
    ('VOLUME', 'Thể tích'),
    ('COUNT', 'Số chiếc');

INSERT INTO measurement_units
    (unit_code, kind_code, display_name, to_base_factor)
VALUES
    ('kg',  'MASS',   'Kilôgam',   1.000000000000),
    ('g',   'MASS',   'Gram',      0.001000000000),
    ('L',   'VOLUME', 'Lít',       1.000000000000),
    ('mL',  'VOLUME', 'Mililít',   0.001000000000),
    ('pcs', 'COUNT',  'Chiếc',     1.000000000000);
```

Each row in `measurement_units` records **unit code**, **measurement kind**, **label**, and **factor to base unit**. `CHECK(to_base_factor > 0)` fits because this example only uses **pure multiplicative conversions with positive factors**.

`to_base_factor` uses scale 12 to illustrate decimal precision; that does not mean every conversion in the world is exact in 12 decimal places.

### Not Every Conversion Is Purely Multiplicative

- Converting **°C to K** requires adding an offset, not just multiplying by a factor.
- Converting **calendar months to seconds** requires a reference date and calendar rules, not a fixed factor.
- Converting **boxes to pieces** can depend on **product, packaging spec, and effective date**: does one box hold 6 or 12 pieces?
- Converting **mass to volume** can depend on density and measurement conditions.

Such conversions require **their own models** (scale and offset, packaging specifications, time-versioned rules, etc.). Do not force them into `to_base_factor` just to reduce table count.

## 7. Controlling Units on Products and Order Lines

Suppose rice is managed by **mass**, while storage boxes are managed by **piece count**. Each product should know which measurement kind is valid for its quantities.

### 7.1. Products Table with Inventory Unit

```sql
CREATE TABLE products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_code VARCHAR(30) NOT NULL UNIQUE,
    product_name VARCHAR(150) NOT NULL,
    kind_code VARCHAR(16) NOT NULL
        REFERENCES measurement_kinds(kind_code),
    stock_unit_code VARCHAR(16) NOT NULL,
    CONSTRAINT fk_product_stock_unit_same_kind
        FOREIGN KEY (kind_code, stock_unit_code)
        REFERENCES measurement_units (kind_code, unit_code),
    CONSTRAINT uq_product_kind UNIQUE (product_id, kind_code)
);

INSERT INTO products
    (product_code, product_name, kind_code, stock_unit_code)
VALUES
    ('GAO-001', 'Gạo', 'MASS', 'kg'),
    ('HOP-001', 'Hộp đựng', 'COUNT', 'pcs');
```

The composite foreign key `(kind_code, stock_unit_code)` prevents assigning `stock_unit_code = 'L'` to a product with `kind_code = 'MASS'`. Because `measurement_units` declared `UNIQUE(kind_code, unit_code)`, PostgreSQL has a valid unique column set to reference.

**Note:** `UNIQUE(product_id, kind_code)` in this example creates a composite target for order lines even though `product_id` is already the primary key. This is a technical constraint enabling the DBMS to verify **product and measurement kind stay aligned**, not a rule saying "each measurement kind has only one product."

### 7.2. Order Lines Table with Quantity Units

```sql
CREATE TABLE order_lines (
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id BIGINT NOT NULL,
    kind_code VARCHAR(16) NOT NULL,
    quantity NUMERIC(18,3) NOT NULL CHECK (quantity > 0),
    quantity_unit_code VARCHAR(16) NOT NULL,
    unit_price_vnd NUMERIC(18,4) NOT NULL CHECK (unit_price_vnd >= 0),

    PRIMARY KEY (order_id, line_no),

    CONSTRAINT fk_line_product_same_kind
        FOREIGN KEY (product_id, kind_code)
        REFERENCES products(product_id, kind_code),

    CONSTRAINT fk_line_quantity_unit_same_kind
        FOREIGN KEY (kind_code, quantity_unit_code)
        REFERENCES measurement_units(kind_code, unit_code),

    CONSTRAINT ck_whole_pieces
        CHECK (quantity_unit_code <> 'pcs'
               OR quantity = TRUNC(quantity))
);
```

Reading the schema:

- `product_id` must reference a product **having the same `kind_code`** as the order line.
- `quantity_unit_code` must belong to **the same `kind_code`**. You cannot record a `MASS` rice product with unit `mL` of `VOLUME`.
- Quantity must be **greater than 0**.
- For unit `pcs` in this illustrative model, quantity must be an integer; for `kg`, `1.250` is valid.
- `unit_price_vnd` is defined as **VND per single `quantity_unit_code`**. Therefore `quantity × unit_price_vnd` yields the line amount in VND before rounding.

Thus, although `kind_code` appears in order lines, this repetition is **intentional to form two composite foreign keys**. The DBMS enforces consistency with both the product and the unit. With only two single-column FKs `product_id` and `quantity_unit_code`, each reference could be individually valid while **mismatched in measurement kind**.

### 7.3. Writing Example Data

```sql
INSERT INTO order_lines
    (order_id, line_no, product_id, kind_code,
     quantity, quantity_unit_code, unit_price_vnd)
SELECT
    o.order_id, 1, p.product_id, p.kind_code,
    1.250, 'kg', 20000.0000
FROM orders AS o
JOIN products AS p ON p.product_code = 'GAO-001'
WHERE o.order_code = 'DH-DEMO-001';
```

This line represents **1.250 kg of rice at 20,000 VND/kg**, so the unrounded line total is **25,000 VND**.

If `'kg'` is changed to `'mL'` while keeping `kind_code = 'MASS'`, the write is rejected by `fk_line_quantity_unit_same_kind`, even though `mL` is an **existing unit code** in the reference table. That is the payoff of protecting **cross-column relationships**, rather than validating each column in isolation.

### 7.4. Computing Line Totals While Preserving Units

```sql
SELECT
    o.order_code,
    l.line_no,
    p.product_name,
    l.quantity,
    l.quantity_unit_code,
    l.unit_price_vnd,
    ROUND(l.quantity * l.unit_price_vnd, 0)
        AS line_total_vnd
FROM order_lines AS l
JOIN orders AS o ON o.order_id = l.order_id
JOIN products AS p ON p.product_id = l.product_id
WHERE o.order_code = 'DH-DEMO-001'
ORDER BY l.line_no;
```

Suppose the billing policy **rounds each line to whole VND**. Using `NUMERIC` avoids binary floating-point errors in decimal currency math, though **rounding rules must still be explicitly specified**. Summing already-rounded lines can differ from rounding once after summing all intermediate values.

**Caution on unit prices:** if list price is quoted per **kg** while the customer enters quantity in **g**, never multiply grams by the VND/kg price. Convert quantity to kg or convert unit price to VND/g first.

## 8. Unit Conversion with the Right Formula and Scope

Using factors to the base unit:

\[
q_{\text{base}} = q_{\text{source}}\times f_{\text{source}},
\qquad
q_{\text{target}} = \frac{q_{\text{base}}}{f_{\text{target}}}.
\]

Where `f_source` and `f_target` are factors **to the same base unit**, and both units must share **the same measurement kind**.

Example:

\[
1250\ \text{g} \times \frac{0.001\ \text{kg}}{1\ \text{g}}
= 1.250\ \text{kg}.
\]

On the lesson's reference data, you can convert **1250 g → kg**:

```sql
SELECT
    1250::NUMERIC * src.to_base_factor / dst.to_base_factor
        AS quantity_kg
FROM measurement_units AS src
JOIN measurement_units AS dst
    ON dst.kind_code = src.kind_code
WHERE src.unit_code = 'g'
  AND dst.unit_code = 'kg';
-- quantity_kg = 1.250000000000... (display scale depends on calculation)
```

The condition `dst.kind_code = src.kind_code` prevents converting `kg` to `L` using factors from incompatible measurement kinds.

### When Both Raw and Canonical Values Must Be Stored

Inputs from scales or partners may arrive in g, kg, mL, and L. When source auditability is required, a record can store:

```text
raw_quantity      = 1250
raw_unit_code     = g
canonical_qty     = 1.250
canonical_unit    = kg
conversion_rule   = "mass-to-kg / version 1"
```

Storing both values can be helpful, yet creates **redundant data**: you must ensure they stay aligned under the specified rule/version. If source retention is unneeded, you can store one canonical value and supply display units on read.

A shared `canonical_qty` column should never be summed across **MASS** and **VOLUME** together. Aggregate **by measurement kind**, or separate distinct measurement groups in the data model.

### Storage Precision Is Not Measurement Accuracy

`quantity NUMERIC(18,3)` can store `1.250 kg`, yet does not prove the physical scale is accurate to 1 gram. Storage resolution, instrument accuracy, and measurement error are distinct concepts.

If a conversion factor has an infinite decimal expansion or custom rounding rules, storing `to_base_factor NUMERIC(24,12)` can lose precision. For high-precision domains, consider storing **integer numerator/denominator**, a controlled conversion function, or versioned conversion rules.

## 9. Reference Validity and Changing Catalogs Without Breaking Old Data

Suppose the company stops allowing `CANCELLED` for new orders under a revised process. Previously cancelled orders must still be readable accurately.

### Three Options When Changing a Catalog

| Action | What Happens | Risk |
|---|---|---|
| **Hard-delete the reference code** | Row removed from catalog table | May be rejected by FK or destroy ability to interpret historical data if link breaks |
| **Edit the code directly** | Referencing rows see a new code | External systems using the old code lose alignment; depending on FK, may require cascading updates |
| **Keep the code, mark deprecated** | History stays linked; app stops offering code on creation | Must enforce the "do not pick deprecated code" rule |

In many cases, **keeping old codes and marking them deprecated** is a clean way to preserve history. However, `is_selectable = FALSE` is only metadata; **FKs still accept existing codes**, so restrictions on new selections must be enforced in the application, procedures, or DBMS if strictly required.

### When Catalog Entries Are Time-Effective

A code may be valid from date A to date B. For instance, a packaging rule "1 box = 12 pieces" might change per product version. If historical transactions must be recalculated, never apply current factors in place of the factor effective at write time.

You can store **effective versions** of reference data:

| Attribute | Role |
|---|---|
| `reference_code` | Catalog business code |
| `valid_from`, `valid_to` | Effective time interval with clear boundary convention |
| `version_id` | Technical version identifier, if needed |
| `conversion_factor` | Rule value in that version |
| `source` | Issuing or approving source |

If one code has multiple versions, **you cannot use `reference_code` alone as a table-wide unique key**; model keys and constraints per version. Prevent **overlapping effective intervals** if business rules demand a single active version at any point in time. PostgreSQL provides specialized mechanisms for interval constraints, though exact design depends on temporal data types and business rules.

### Translating Display Labels

Instead of creating `display_name_vi`, `display_name_en`, `display_name_fr` on every table, a multilingual system can use a dedicated table:

```text
order_status_labels(
    status_code FK,
    language_code,
    display_name,
    PRIMARY KEY (status_code, language_code)
)
```

Code `CONFIRMED` stays constant while labels vary by language. The `display_name` column in the initial status table can serve as the default label under this pattern. Never use translated labels as join keys or business comparison keys.

## 10. NULL, Unknown Values, and Sentinel Codes

An important design question: what does **"no value"** mean?

Examples:

- A `DRAFT` order with no courier yet: `delivery_staff_id IS NULL` can make sense.
- A measured quantity of **0 kg** differs from **not yet weighed**: `0` is not synonymous with `NULL`.
- A unit code `'UNKNOWN'` might help report source inputs missing units, yet if uncontrolled can make conversions formally valid while meaningless in business logic.

Do not invent codes like `'N/A'`, `'0'`, or `'OTHER'` just to dodge `NULL` without defining:

1. Does this represent **missing info**, **not applicable**, or a real valid category?
2. Is transactional data allowed to be written without a unit/status?
3. Which calculations must halt or error upon encountering that code?
4. Do staging/draft inputs need separation from confirmed transactional data?

In the lesson's `order_lines` table, `quantity_unit_code NOT NULL` reflects a decision: **never write an order line with a quantity whose unit is unknown**. In temporary staging areas, missing units might be permitted, provided validation runs before moving data into official transaction tables.

## 11. Impact on Queries, Indexes, and Data Warehouses

### 11.1. Querying Catalogs with JOIN

```sql
SELECT
    o.order_code,
    o.status_code,
    s.display_name AS status_name,
    o.created_at
FROM orders AS o
JOIN order_statuses AS s
    ON s.status_code = o.status_code
ORDER BY o.created_at DESC;
```

If the application updates `'Đã xác nhận'` to `'Xác nhận thành công'`, existing orders keep `status_code = 'CONFIRMED'` and queries display the updated label without touching individual order rows.

### 11.2. Indexes Matching Query Patterns

Small reference tables usually need only the `PRIMARY KEY` index. The `orders` table can grow huge; if frequently filtering by status and sorting by creation timestamp, you can **test**:

```sql
CREATE INDEX idx_orders_status_created
ON orders (status_code, created_at DESC);
```

Indexes help certain queries while consuming space and adding write overhead. Measure on real data, inspect existing indexes, and use `EXPLAIN`/`EXPLAIN ANALYZE` appropriately; do not mechanically index every foreign key or reference code column.

### 11.3. Data Warehouses: Preserving Historical Meaning

In a data warehouse, decide whether reports measure:

- **Order status as of right now.**
- **Order status as of end-of-day / reporting period.**
- **State transition events** during the period.
- **Sold quantities normalized to the same measurement kind and standard unit.**
- **Amounts in the same currency**, or converted with explicit exchange rates, sources, and timestamps.

An `order_status_history` event table supports calculating processing durations and transition counts; a current-orders table only shows **the latest state**, not all intermediate changes.

For units of measure, if conversion factors or packaging rules change over time, recomputing historical reports must know **which rule was in force**. Separating **transactional data**, **current reference data**, and **versioned reference data** keeps reports reconcilable.

## 12. Practical Design Workflow

When adding a status or unit field to a system, a team can follow these steps.

| Step | Questions to Answer | Output |
|---|---|---|
| **1. Define meaning** | Which lifecycle does the status describe? Which quantity does the number measure? | Written definition |
| **2. List valid codes** | Who issues codes? Within what scope are they unique? | Code catalog and owner |
| **3. Define rules** | Which transitions are allowed? Which units are compatible? | Transition table, unit matrix |
| **4. Choose storage model** | `CHECK`, ENUM, or lookup table? Versioning needed? | Logical schema and constraints |
| **5. Define transactions** | Can two concurrent actions break rules? | Transaction boundaries and concurrency controls |
| **6. Choose precision** | How many digits do quantities/prices need? Where is rounding applied? | `NUMERIC` types and calculation contract |
| **7. Check compatibility** | Do APIs, legacy data, reports, and importers interpret codes identically? | Migration and reconciliation plan |
| **8. Test edge cases** | Unknown codes, wrong unit kinds, invalid transitions, stale versions? | Valid/invalid and concurrency test cases |
| **9. Operate** | Who may update catalogs? Are validity windows, history, and error monitoring needed? | Catalog governance workflow |

A well-designed reference table is not just "a small table." It is part of the **data contract**, with an owner, change rules, and cross-table or cross-service impact.

## 13. Common Misconceptions

| Misconception | More Accurate Understanding |
|---|---|
| "Reference data never changes." | Catalogs can change labels, add codes, deprecate codes, or carry effective versions. |
| "Status code and status label are interchangeable." | Code is the identifier; label is for display and can change or be localized. |
| "A foreign key to statuses ensures all state transitions are valid." | FKs only verify **the target code exists**; transition rules need separate enforcement. |
| "A terminal status flag automatically prevents updates." | `is_terminal` is just data; enforcement logic must block prohibited updates. |
| "Current status contains full history." | Requires transition events or an intentional history mechanism. |
| "Having `status_version` means transactions are unnecessary." | Versioning only detects conflicts under matching updates; multi-step invariants still require transactions. |
| "Two quantities of type `NUMERIC` can always be added." | Must verify **measurement kind and unit**. |
| "Any unit code in the reference table works for any product." | Must enforce **unit compatibility with the product's measurement kind**. |
| "A VND unit price can multiply any quantity unit." | Unit price has units **VND per quantity unit** and must be aligned by conversion. |
| "Conversion factors are always fixed multiplications." | Some conversions require offsets, calendars, product packaging specs, or measurement conditions. |
| "Marking a reference code unselectable makes the FK reject it." | FKs still accept existing codes; usage restrictions must be enforced separately. |
| "Deleting old codes from catalogs keeps data clean." | Can break historical references; consider deprecation and history retention policies. |
| "Having a catalog table eliminates input normalization." | Input codes still require contract normalization and source/scope checks. |
| "All systems reading the same status table see the same meaning over time." | Rules can evolve; historical reporting sometimes needs versioned effective semantics. |

## 14. Self-Check Exercises

**Question 1.** Distinguish `order_statuses`, `orders`, and `order_status_history` by data category. Why can't a single table replace all three functions?

**Question 2.** Two orders both have `status_code = 'DRAFT'`, yet one displays "Nháp" and the other "Bản nháp." Propose a design avoiding update anomalies.

**Question 3.** Does `FOREIGN KEY (status_code) REFERENCES order_statuses(status_code)` automatically forbid jumping directly from `DRAFT` to `SHIPPED`?

**Question 4.** In the lesson's state transition diagram, which states can follow `CONFIRMED`? Is `SHIPPED` a terminal state?

**Question 5.** When an `UPDATE` checking `status_version` returns 0 rows, what can you conclude and what can you not conclude?

**Question 6.** Why must status updates and history inserts happen in the same transaction when full audit history is required?

**Question 7.** A product is marked kind `MASS`, yet an order line specifies unit `mL`. How do the two composite foreign keys in the example catch this error?

**Question 8.** Convert `1250 g` to `kg` given `g.to_base_factor = 0.001` and `kg.to_base_factor = 1`. Can the same formula convert kg to L?

**Question 9.** Given `quantity = 2` and `unit_price_vnd = 10000`, what must you know before concluding the line total is 20,000 VND?

**Question 10.** A unit code still appears in historical data but should no longer be used in new transactions. Why might deleting it from the reference table be inappropriate? What mechanism prevents choosing it on creation?

**Question 11.** Should "one box holds 12 pieces" be stored as a global conversion factor `box → pcs = 12` for all products?

**Question 12.** When summing quantities across orders, can you directly add `10 kg + 500 g + 2 L`? Propose how to aggregate them.

### Suggested Answers

1. `order_statuses` is **reference data**; `orders` is **transactional data**; `order_status_history` is **event/historical data**. They store different granularities and rules.
2. Store canonical labels in **the status table**, store only the code on orders, and `JOIN` to display; if historical labels on documents must be preserved, store intentional snapshots separately.
3. **No.** Foreign keys only check code existence; transition rules require extra enforcement mechanisms.
4. `CONFIRMED → SHIPPED` or `CONFIRMED → CANCELLED`; `SHIPPED` is terminal in the example.
5. The statement **updated zero rows**; possibly due to nonexistent order, mismatched version, or invalid transition edge. You cannot pinpoint the cause from 0 rows alone.
6. Prevents state changing without history being logged (or history recording an event without state changing), keeping both changes atomic.
7. One FK protects `(product_id, kind_code)`, the other protects `(kind_code, quantity_unit_code)`; `mL` belongs to `VOLUME`, mismatching `MASS`.
8. `1250 × 0.001 / 1 = 1.25 kg`. **Do not** convert kg to L using the same factor table because they belong to different measurement kinds.
9. You must know **which unit** `quantity` uses, whether `unit_price_vnd` means **VND per that unit** or another unit, and the rounding policy.
10. Deletion may be blocked by FKs or destroy historical interpretability; keep the code, mark it deprecated, and enforce non-selection in write paths or the DBMS.
11. **Not by default.** Packaging ratios can vary by product, version, and time; use a dedicated model.
12. Convert `500 g = 0.5 kg` and sum mass to `10.5 kg`; `2 L` must be aggregated **separately as volume**, unless a valid domain conversion rule applies.

## Key Takeaways

- **Reference data** defines controlled codes/units; **transactional data** uses those codes; **history** records changes that occurred.
- **FKs to catalogs** guarantee a code exists, yet do not automatically enforce **state transition rules** or **deprecation rules**.
- Distinguish **current state, valid transitions, version numbers, and historical logs**; each solves a different problem.
- **Quantities have meaning only with measurement kinds and units**; unit prices must match quantity units, and conversions must follow confirmed rules.
- **Composite foreign keys** can enforce consistency between products and units, while **transactions and concurrency controls** protect multi-step invariants.
- Good design accounts for **catalog evolution, time effectiveness, historical data, API boundaries, and data warehouses**, not just initial sample rows.
