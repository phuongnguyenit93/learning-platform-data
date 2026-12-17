# Choosing Data Types from Business Semantics, Value Domains, and Usage

> **Chapter:** Data Types · **Module:** `DATABASE_FUNDAMENTALS`  
> **Scope:** Designing data types for tables and attributes in a database management system, connected to the relational model, keys, integrity constraints, SQL, transactions, indexes, and data operations.  
> **Running example:** A customer, product, order, and payment management system for a store in Vietnam. Practical statements use **PostgreSQL**; specific naming and limits must be adjusted according to business requirements.

A field containing a string of digits is not necessarily a numeric type. A column named "price" should not necessarily use `FLOAT`. Two fields that look like date and time may require completely different data types. Choosing data types based solely on visual appearance easily introduces errors in calculations, searches, sorting, constraints, and integrations.

**Guiding principle:** Choose data types based on **business semantics**, **valid value domains**, and **the operations the application will perform (usage)**. Storage size and performance also matter, but they are secondary considerations after determining the right semantics.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **physical types** (`INTEGER`, `TEXT`, `DATE`, etc.) from **business value domains** (positive quantity, unique SKU, order timestamp with time zone).
2. Choose appropriate types for IDs, product codes, phone numbers, monetary amounts, quantities, ratios, text, dates and times, statuses, and flexible data.
3. Explain the differences between **integers, exact decimals, and floating-point numbers**, as well as the impact of rounding.
4. Design how to store **instants, calendar dates, local times, and time zones**.
5. Combine data types with `NOT NULL`, `CHECK`, `UNIQUE`, `FOREIGN KEY`, default values, and data conversion rules.
6. Recognize risks caused by `NULL`, implicit conversion, losing leading zeros, domain overflow, and changing types in a running system.
7. Make decisions that can be explained, tested, and evolved as requirements grow.

## 2. Three Questions That Determine a Data Type

Suppose a registration form has the following fields:

| Field | Sample Data | At First Glance | What to Ask Before Choosing a Type |
|---|---|---|---|
| Customer code | `000123` | All digits | Is this an **identifier** or a number for arithmetic? Should leading zeros be preserved? |
| Phone number | `+84901234567` | Has a `+` sign and digits | Is addition/subtraction needed? Are there formatting characters? |
| Purchase quantity | `3` | Whole number | Can it be negative, zero, or exceed several billion? |
| Selling price | `299000` | Whole number | Is the unit VND or another minor currency unit? Are there fractional parts? |
| Discount rate | `0.1250` | Decimal number | Are exactly 4 decimal places required? |
| Birth date | `1997-06-15` | Date | Are time of day and time zone needed? |
| Order timestamp | `2026-12-15T09:30:00+07:00` | Date and time | Is this an **absolute instant** or a local appointment? |
| Order status | `confirmed` | String | Which set of statuses is allowed, and can it change in the future? |

Three core questions:

**(1) What does this value represent?** A phone number is a **contact identifier string**, not a mathematical quantity. A price is a **financial quantity** requiring exact calculation according to rounding rules. A birth date is a **calendar date**, not a representation of a single instant.

**(2) Which values are in the valid domain?** Choosing `INTEGER` is not enough if quantity must be > 0; choosing `TEXT` is not enough if a product code must be unique and non-empty; choosing `NUMERIC` is not enough if monetary amounts cannot be negative.

**(3) How will the system operate on that value?** Does it need addition/subtraction/multiplication, numeric sorting, exact lookup, text search, grouping by date, range filtering by time, or API serialization? Access patterns influence type choice, indexing, and data normalization.

One more practical question: **How far can values grow?** Current stock being 10 does not mean the data domain will always stay below 256; country codes may need a code catalog; the system might expand to multiple currencies or markets.

## 3. A Repeatable Selection Process

Apply the following sequence to **each column**:

1. **Name the business concept:** `customer_id` is an identifier key; `stock_on_hand` is current available quantity; `ordered_at` is the instant an event occurred.
2. **Write examples and counterexamples:** `sku = '0007-A'` is valid; `quantity = -2` is invalid; `birth_date = 'unknown'` is not a valid `DATE` value.
3. **Lock down the domain:** base type, min/max range, precision, handling of missing/unknown values, uniqueness rules, allowed code set or statuses.
4. **List operations:** filtering with `=`/`<`/`>`, summing, case-insensitive matching, sorting chronologically, querying JSON, joining by foreign keys.
5. **Choose SQL type and constraints:** balance correctness, simplicity, DBMS support, indexing, and cost.
6. **Test boundary values:** 0, negative, very large, empty, `NULL`, Unicode characters, leap years, time zones, prices with many digits.
7. **Document rationale and evolution plan:** for example, "`unit_price_vnd` uses `NUMERIC(14,0)` because VND is integer currency requiring exact arithmetic; if foreign currencies are added, the model will be extended."

A small **decision table** is worth far more than a rigid rule like "all IDs use integers" or "all strings use `VARCHAR(255)`".

## 4. Integers: Quantities, Ordering, and Identifiers

### 4.1. When to Use Integer Types?

Integers fit when a value is a **count or whole-number quantity**: product quantity, visit count, sort order position, number of holding days.

| PostgreSQL Type | Typical Size | Signed Value Range | Usage |
|---|---:|---|---|
| `SMALLINT` | 2 bytes | −32,768 to 32,767 | Quantities with a small, guaranteed-stable domain |
| `INTEGER` / `INT` | 4 bytes | −2,147,483,648 to 2,147,483,647 | Standard quantities and counters |
| `BIGINT` | 8 bytes | Roughly ±9.22 × 10¹⁸ | Large counters, incrementing numeric keys, totals in minor currency units if chosen |

Choose a type large enough for the **expected long-term** domain. `BIGINT` uses more space than `INTEGER` in certain structures; however, using `SMALLINT` to save a few bytes and then hitting the limit increases the cost of changing it later.

Example stock column:

```sql
stock_on_hand INTEGER NOT NULL DEFAULT 0
    CHECK (stock_on_hand >= 0)
```

`INTEGER` states "this is an integer"; `CHECK` states "negative stock is not allowed." Both parts are necessary. For an order line item, the requirement might be:

```sql
quantity INTEGER NOT NULL CHECK (quantity > 0)
```

Do not define `quantity` as `TEXT` merely because data enters the API as a string. The application must **validate and convert under control** from the request before passing an integer parameter to the DB.

### 4.2. Quantities Can Exceed the Domain and Expressions Can Overflow

If a counter can accumulate billions of hits, `INTEGER` risks exceeding its limit. When summing or adding, also check the result type of the expression. PostgreSQL returns `BIGINT` for `SUM(integer)`, but that **does not prevent an `INTEGER` column from overflowing when updating the column's own value**.

Not every overflow bug can be fixed simply by altering the type after corrupted data has already occurred. You must evaluate value domains against growth, arithmetic correctness, and update pressure.

### 4.3. Numeric Identifiers Are Still Not Numbers for Arithmetic

Same "all digits" look, different nature:

| Field | Meaning | Choice |
|---|---|---|
| `inventory_count = 12` | Quantity for addition/subtraction | `INTEGER` with `CHECK` |
| `customer_code = '000012'` | Assigned code, preserves leading zeros | `TEXT` or `VARCHAR(n)` |
| `postal_code = '07000'` | Area/postal code | `TEXT` |
| `phone = '+84901234567'` | Contact string | `TEXT` |
| `order_id = 1024` | System-generated internal ID | `BIGINT` or `UUID` depending on strategy |
| `external_transaction_id = '000045'` | Partner-supplied code | `TEXT` to preserve exact representation |

If `'000012'` is coerced into the number `12`, the system **loses leading zeros**. For external identifiers, characters such as letters, hyphens, and letter casing can also be valid components.

## 5. Currency, Ratios, and Exact Arithmetic

### 5.1. Why Is `FLOAT` Unsuitable for Settling Money?

Binary floating-point types such as `REAL` and `DOUBLE PRECISION` store **approximate values**. Many familiar decimals, such as 0.1, have no finite representation in binary. Therefore, certain additions or comparisons can incur small rounding errors.

In contrast, `NUMERIC(p, s)` / `DECIMAL(p, s)` stores **exact decimal numbers within the defined precision/scale**, making it suitable for monetary amounts and ratios requiring exact computation. In PostgreSQL, `p` is the **total number of significant digits** and `s` is the number of digits after the decimal point; for example, `NUMERIC(12,2)` allows up to 10 integer digits and 2 fractional digits.

| Meaning | Suggested Type | Reason |
|---|---|---|
| Item price in VND, business uses whole VND only | `NUMERIC(14,0)` or `BIGINT` in VND units | No floating point; exact arithmetic |
| Unit price with two decimal places per business rule | `NUMERIC(14,2)` | Decimal precision is explicitly bounded |
| Discount ratio 0 to 1, requiring four decimal places | `NUMERIC(5,4)` with `CHECK` | Easy to control domain and rounding rules |
| Temperature/sensor measurements with many real numbers | `DOUBLE PRECISION` if error tolerance is allowed | Fast approximate arithmetic with wide range |
| Stock count in pieces | `INTEGER` | No fractional part |

Illustrative SQL snippet:

```sql
CREATE TABLE pricing_example (
    product_code TEXT PRIMARY KEY,
    unit_price_vnd NUMERIC(14, 0) NOT NULL
        CHECK (unit_price_vnd >= 0),
    discount_ratio NUMERIC(5, 4) NOT NULL DEFAULT 0
        CHECK (discount_ratio BETWEEN 0 AND 1)
);

INSERT INTO pricing_example
    (product_code, unit_price_vnd, discount_ratio)
VALUES ('MOU-01', 300000, 0.1250);

SELECT
    unit_price_vnd,
    discount_ratio,
    unit_price_vnd * (1 - discount_ratio) AS discounted_amount
FROM pricing_example
WHERE product_code = 'MOU-01';
```

The mathematical result in the example is `300000 × (1 − 0.1250) = 262500` VND. Real monetary calculation also requires rules on **when to round**, whether discounts apply per line or per order, taxes, fees, and reconciliation.

**Note:** `NUMERIC(14,0)` does not automatically reject an input with fractional digits; PostgreSQL may **round** to the declared scale upon assignment. If business rules forbid fractional money inputs upfront, validate inputs and conversion rules at the application layer or a validation checkpoint before casting.

### 5.2. Storage Units and Multi-Currency

Two common approaches:

- **Store integer minor currency units** (`BIGINT` or an appropriate integer type): for example, 10.25 USD represented as 1025 cents. However, each currency has its own minor-unit decimal rule; you must store `currency_code` and an interpretation policy.
- **Store exact decimals** (`NUMERIC`): can fit multi-currency or exchange-rate calculations, provided scale and rounding rules are specified per case.

There is no single default scale suitable for every currency, exchange rate, and accounting requirement. **Unit price**, **exchange rate**, **tax rate**, and **settled amount** may require different precisions; do not use one generic `FLOAT` column for all of them.

### 5.3. Do Not Confuse "Current Price" with "Purchased Price"

`products.current_price_vnd` is the current price; `order_items.unit_price_vnd` is the locked transaction price. Both may use `NUMERIC(14,0)` in the example, but their **semantics and modification rules differ**. Good type design does not replace storing proper historical snapshots.

## 6. Text, Codes, Phone Numbers, and Unicode

### 6.1. `TEXT`, `VARCHAR(n)`, or `CHAR(n)`?

In PostgreSQL:

- `TEXT`: variable-length character string with no declared character limit.
- `VARCHAR(n)`: string with a declared length limit; useful when the limit is a **genuine constraint** of the value domain.
- `CHAR(n)`: fixed-length character type with blank-padding and special comparison behavior; usually unnecessary for codes simply because they "normally have n characters."

In PostgreSQL, there is no reliable general performance advantage to defaulting to `VARCHAR(255)` instead of `TEXT`. Choose a length limit when the business genuinely dictates one; if the domain is richer than a length cap, use `CHECK`.

```sql
sku TEXT NOT NULL UNIQUE
    CHECK (char_length(sku) BETWEEN 1 AND 64)
```

To avoid leading/trailing whitespace, add `CHECK (sku = btrim(sku))` or normalize input per the API contract. `char_length` measures length in DB **characters**, not bytes; in Unicode, a **single displayed character** can consist of multiple Unicode code points, so SQL character length does not always match the character count perceived by the user.

### 6.2. Phone Numbers and Postal Codes: Store as Strings

Phone numbers can start with `0` or a `+` sign; inputs may contain country codes and separators. You do not perform addition/subtraction or numeric sorting on phone numbers.

```sql
phone_e164 TEXT,
postal_code TEXT
```

For example, storing `'+84901234567'`. The name `phone_e164` implies the application normalizes to E.164 format before saving; use an appropriate phone validation library rather than a homegrown regex alone. If storing raw user-entered numbers, use a different name and define a normalization policy.

**Email** is also text, not an immutable identifier key. Consider normalization, uniqueness requirements, format validation, and case-comparison behavior. In PostgreSQL, `UNIQUE(email)` on `TEXT` can be case-sensitive by default depending on collation settings; if case-insensitive matching is desired, intentionally design the index/type and data policy.

### 6.3. Collation and Sorting Order

Choosing `TEXT` does not mean `ORDER BY name` produces identical results across every machine and language. **Collation** affects sorting and certain string comparisons; Unicode handling, accent sensitivity, and case sensitivity depend on DBMS configuration.

When an application serves Vietnamese, test accented data such as "Ánh", "Anh", and "Ân" against the actual collation configuration. **Exact matching of IDs or technical codes** and **searching accented names** may require different normalization/indexing strategies. Do not arbitrarily strip accents or lowercase every string if doing so destroys business meaning.

## 7. Dates, Times, and Time Zones: Three Different Semantics

One of the hardest bugs to spot is using the same timestamp type for every time concept.

| Concept | Example | Typically Suitable PostgreSQL Type |
|---|---|---|
| **Calendar date** | Birthday `1997-06-15`, public holiday | `DATE` |
| **Time of day** | Store opens at `08:30` local time | `TIME WITHOUT TIME ZONE` |
| **Absolute instant** | Order placed at `2026-12-15 09:30:00+07` | `TIMESTAMPTZ` |
| **Local date-time without time zone** | Appointment `2026-12-20 09:00` at a location | `TIMESTAMP WITHOUT TIME ZONE` **paired with time zone info** when an actual instant must be determined |
| **Duration / interval** | Processing SLA of 2 days 3 hours | `INTERVAL` depending on rules |

### 7.1. `DATE` Is Not a `TIMESTAMP` Set to 00:00

A birth date only carries the meaning of a **day**. If forced into a time-zoned timestamp, time zone conversion can shift the displayed day. Use `DATE` when the problem does not require an instant.

### 7.2. `TIMESTAMPTZ` Represents an Instant

In PostgreSQL, `TIMESTAMPTZ` stores the semantics of **an absolute point in time** and displays it in the session's time zone when queried. It **does not preserve the literal input time zone name or UTC offset**.

```sql
SELECT
    TIMESTAMPTZ '2026-12-15 09:30:00+07'
        AT TIME ZONE 'UTC' AS utc_time,
    TIMESTAMPTZ '2026-12-15 09:30:00+07'
        AT TIME ZONE 'Asia/Ho_Chi_Minh' AS local_time;
```

In the example, `utc_time` is `2026-12-15 02:30:00` and `local_time` is `2026-12-15 09:30:00`. These `AT TIME ZONE` output values are date-times without time zone metadata; **the underlying instant is still one and the same**.

Do not write a local date-time string without an offset into `TIMESTAMPTZ` assuming all systems will interpret it identically: the outcome can depend on the session's `TimeZone`. APIs should use ISO 8601 format with an explicit offset or clear UTC rules.

### 7.3. Future Appointments Need Local Context

"The store in city X opens at 09:00 every day" is a **local clock rule**, not just a single UTC instant. If the event occurs in a region with Daylight Saving Time (DST), converting once to UTC and reusing that instant for every day can fail.

For meetings or operating schedules across regions, store **local time and IANA time zone name** (e.g., `Asia/Ho_Chi_Minh`) or an appropriate calendar model. For events that have already occurred, `TIMESTAMPTZ` is usually suitable for recording the actual timestamp.

### 7.4. Filtering by Date Without Breaking Indexes

Suppose you need orders placed on 15/12/2026 in Vietnam time. Use a **half-open interval [start, end)** so no final milliseconds/microseconds of the day are missed:

```sql
SELECT order_id, placed_at
FROM orders
WHERE placed_at >= TIMESTAMPTZ '2026-12-15 00:00:00+07'
  AND placed_at <  TIMESTAMPTZ '2026-12-16 00:00:00+07'
ORDER BY placed_at;
```

Comparing the column directly against two boundary values gives an index on `placed_at` a much better chance of being used effectively than applying an arbitrary function to every row before comparing. In regions with DST, compute **both local midnight instants** using time zone rules rather than assuming every day is always exactly 24 hours.

## 8. Booleans, Statuses, and Finite Domains

### 8.1. `BOOLEAN` Only Fits Yes/No Choices

For example, `is_active BOOLEAN NOT NULL DEFAULT TRUE` expresses a clear two-state attribute.

However, `is_payment_success BOOLEAN` can lack clarity: if `FALSE`, is it pending, failed, or cancelled? In that case, using an **explicit status domain** is better.

```sql
status TEXT NOT NULL
    CHECK (status IN ('pending', 'succeeded', 'failed', 'cancelled'))
```

Do not encode statuses as magic numbers `1`, `2`, `3` without definitions and constraints: numeric codes are hard to read, prone to semantic drift, and cause reporting mistakes.

### 8.2. Choosing `CHECK`, `ENUM`, or a Lookup Table?

| Option | Suitable When | Notes |
|---|---|---|
| `TEXT` + `CHECK (... IN (...))` | Short list, rarely changes, foundational SQL | Modifying the list requires altering the constraint |
| PostgreSQL `ENUM` | Value set is DB-managed and relatively stable | Value lifecycle changes depend on DDL capabilities; harder to migrate DBMS |
| Reference table + `FOREIGN KEY` | Catalog has metadata, descriptions, sort order, managed as data | Adds a table and joins, but scales flexibly |
| `BOOLEAN` | Strictly two states with unambiguous meaning | Insufficient to express multi-step workflows |

**There is no single optimal type for every status.** Order status, payment status, and product type have different change lifecycles; design each independently.

## 9. `NULL`, Default Values, and "None" vs. "Unknown"

In SQL, `NULL` represents **absence/unknownness of a value**—it is not equivalent to 0, an empty string, or `FALSE`.

| Data | Possible Meaning |
|---|---|
| `phone = NULL` | No phone number recorded |
| `phone = ''` | Empty string entered/stored; usually should be rejected unless meaningful |
| `discount_amount_vnd = 0` | Has a value and the discount is 0 |
| `discount_amount_vnd = NULL` | Unknown/not applicable, depending on specification |
| `is_verified = FALSE` | Explicitly known to be unverified, if business rules define it so |
| `is_verified = NULL` | Verification status unknown |

Key SQL rules to remember:

```sql
-- Wrong intent: "=" does not test for NULL in the usual way.
SELECT customer_id FROM customers WHERE phone_e164 = NULL;

-- Correct way to find missing data:
SELECT customer_id FROM customers WHERE phone_e164 IS NULL;
```

`NULL = NULL` does not evaluate to `TRUE` in SQL three-valued logic. For many constraint types, `CHECK` only rejects rows when the condition is **FALSE**, whereas an expression evaluating to `UNKNOWN` due to `NULL` may pass. Therefore:

```sql
-- Insufficient to enforce that quantity must have a value:
quantity INTEGER CHECK (quantity > 0)

-- Must combine NOT NULL and CHECK:
quantity INTEGER NOT NULL CHECK (quantity > 0)
```

Similarly, in PostgreSQL, `UNIQUE` allows multiple `NULL` values by default because they are not considered equal for uniqueness checks; if the domain requires "everyone must have a unique email," both `NOT NULL` and `UNIQUE` are needed. PostgreSQL provides `NULLS NOT DISTINCT` in supported versions if different `NULL` handling is required.

**DEFAULT** only supplies a value when the statement omits the column or explicitly specifies `DEFAULT`. It **does not** prevent the application from intentionally sending `NULL`. Use `NOT NULL` when the business truly forbids missing values, and choose semantically valid defaults. For instance, `created_at DEFAULT now()` makes sense for creation time; `birth_date DEFAULT CURRENT_DATE` is semantically wrong because "birth date unknown" does not mean "born today."

## 10. Semi-Structured Data, Binary Files, and Specialized Types

### 10.1. When to Use `JSONB`?

Some product attributes vary by category, such as keyboard switch type, monitor resolution, or connection standard. PostgreSQL provides `JSONB` to store JSON structures and query internal attributes.

```sql
specifications JSONB NOT NULL DEFAULT '{}'::jsonb
    CHECK (jsonb_typeof(specifications) = 'object')
```

Example:

```json
{
  "connection": "bluetooth",
  "battery_rechargeable": true,
  "dpi": 1600
}
```

`JSONB` works well for schema-flexible metadata, but it should not become an excuse to dump **all mandatory business data** into an unvalidated field. IDs, unit prices, payment statuses, foreign keys, and attributes frequently involved in transactions should still be modeled explicitly when strong constraints and indexing are needed. PostgreSQL provides JSONB validation and indexing mechanisms, but critical fields still deserve dedicated design.

### 10.2. `BYTEA`, BLOBs, or Object Storage?

Binary data can include images or documents. PostgreSQL supports `BYTEA`, but large product images, videos, or downloadable files are usually stored in **object storage**, while the database stores the object path/key, metadata, permissions, and integrity verification data.

Do not store temporary filesystem paths or public URLs as immutable identifiers if they can change; use stable storage keys by design.

### 10.3. UUID, ARRAY, and Spatial Data

- **`UUID`:** appropriate when generating distributed identifiers without relying on a centralized counter; takes more bytes than a `BIGINT` but offers advantages in certain integration patterns.
- **`ARRAY`:** useful for data that is genuinely a simple structured list of values; however, many-to-many ID lists should usually use a junction table to ensure foreign keys and clean querying.
- **`JSONB`:** fits flexible attributes, but schema governance, update overhead, and indexing must be evaluated.
- **Coordinate/spatial data:** if radius searches, geographic distances, and exact geospatial operations are needed, look at specialized types/extensions like PostGIS; do not assume two `DOUBLE PRECISION` numbers suffice for all geographic rules.

The goal is not to memorize as many types as possible. Choose based on **the operations and constraints genuinely required**.

## 11. Complete Schema Design for the Store

Below is a small **PostgreSQL** example. Assume the store operates solely in whole VND, every product code is unique, purchase price must be captured separately, an order line item cannot duplicate an order–product pair, and each payment has a unique request idempotency key.

```sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_code TEXT NOT NULL UNIQUE
        CHECK (char_length(customer_code) BETWEEN 1 AND 32),
    full_name TEXT NOT NULL
        CHECK (char_length(btrim(full_name)) > 0),
    email TEXT NOT NULL,
    phone_e164 TEXT,
    birth_date DATE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Illustrative rule: disallow duplicate emails when compared after lower().
-- Real email verification and normalization policies require additional design.
CREATE UNIQUE INDEX uq_customers_email_lower
    ON customers (lower(email));

CREATE TABLE products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku TEXT NOT NULL UNIQUE
        CHECK (char_length(sku) BETWEEN 1 AND 64),
    product_name TEXT NOT NULL
        CHECK (char_length(btrim(product_name)) > 0),
    current_price_vnd NUMERIC(14,0) NOT NULL
        CHECK (current_price_vnd >= 0),
    stock_on_hand INTEGER NOT NULL DEFAULT 0
        CHECK (stock_on_hand >= 0),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    specifications JSONB NOT NULL DEFAULT '{}'::jsonb
        CHECK (jsonb_typeof(specifications) = 'object')
);

CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES customers(customer_id) ON DELETE RESTRICT,
    placed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    requested_delivery_date DATE,
    status TEXT NOT NULL DEFAULT 'created'
        CHECK (status IN ('created', 'confirmed', 'cancelled'))
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL
        REFERENCES orders(order_id) ON DELETE RESTRICT,
    product_id BIGINT NOT NULL
        REFERENCES products(product_id) ON DELETE RESTRICT,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_vnd NUMERIC(14,0) NOT NULL
        CHECK (unit_price_vnd >= 0),
    PRIMARY KEY (order_id, product_id)
);

CREATE TABLE payments (
    payment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    order_id BIGINT NOT NULL
        REFERENCES orders(order_id) ON DELETE RESTRICT,
    amount_vnd NUMERIC(14,0) NOT NULL
        CHECK (amount_vnd > 0),
    status TEXT NOT NULL
        CHECK (status IN ('pending', 'succeeded', 'failed')),
    idempotency_key TEXT NOT NULL UNIQUE,
    provider_transaction_id TEXT UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

### Why Was Each Type Chosen?

| Column | Type | Rationale by Semantics, Domain, and Operations |
|---|---|---|
| `customer_id`, `order_id` | `BIGINT IDENTITY` | Internal identifier, can grow large; used as PK/FK, no business arithmetic |
| `customer_code`, `sku` | `TEXT` + `UNIQUE` + length | Codes may contain letters/leading zeros, need exact lookup |
| `full_name`, `product_name` | `TEXT` + `CHECK` | Unicode text, must have content; display/search |
| `email` | `TEXT` + expression index | Text; matching behavior needs dedicated policy |
| `phone_e164` | `TEXT`, nullable | Contact number, not a number for arithmetic |
| `birth_date` | `DATE` | Calendar date, carries no time of day |
| `placed_at`, `created_at` | `TIMESTAMPTZ` | Event instant, filtered/sorted chronologically |
| `requested_delivery_date` | `DATE`, nullable | Customer-chosen date, may not be selected |
| `current_price_vnd`, `unit_price_vnd`, `amount_vnd` | `NUMERIC(14,0)` | Exact monetary arithmetic in whole VND |
| `stock_on_hand`, `quantity` | `INTEGER` + `CHECK` | Integer quantities, non-negative or positive domain |
| `is_active` | `BOOLEAN` | Two-state flag |
| `status` | `TEXT` + `CHECK` | Finite status domain, readable |
| `idempotency_key` | `TEXT` + `UNIQUE` | Request-identifying token; preserves exact representation |
| `specifications` | `JSONB` | Flexible metadata by product category |

**What this schema does not automatically enforce:** an order has at least one line item; total succeeded payments do not exceed the order total; prices are locked at order placement; stock is not oversold under concurrent buyers. Such **cross-table or cross-transaction** rules require additional business logic, transactions, locking, and/or advanced mechanisms. Correct data types are a **necessary condition, not a sufficient condition**, for overall system correctness.

### Loading Type-Consistent Sample Data

```sql
INSERT INTO customers
    (customer_code, full_name, email, phone_e164, birth_date)
VALUES
    ('000123', 'Nguyễn An', 'an@example.test',
     '+84901234567', DATE '1997-06-15');

INSERT INTO products
    (sku, product_name, current_price_vnd, stock_on_hand, specifications)
VALUES
    ('MOU-01', 'Chuột Bluetooth', 300000, 8,
     '{"connection": "bluetooth", "battery_rechargeable": true}'::jsonb);

-- Use keys returned from the DB in the application; do not guess IDs.
INSERT INTO orders (customer_id, requested_delivery_date, status)
SELECT customer_id, DATE '2026-12-20', 'created'
FROM customers
WHERE customer_code = '000123'
RETURNING order_id, placed_at;
```

In a real workflow, the application should retrieve `order_id` via `RETURNING`, validate products, and insert line items **within the same transaction** as inventory reservation rather than guessing that the ID will be 1. The selling price is fetched from an authoritative source and recorded as `unit_price_vnd` when finalizing the order.

## 12. How Do Data Types Affect SQL and Indexes?

An appropriate type ensures comparisons and sorting behave meaningfully:

- `INTEGER` or `NUMERIC` sorts by **numeric value**: 2 < 10. If stored as `TEXT`, lexicographical order may sort `'10'` before `'2'`.
- `DATE` and `TIMESTAMPTZ` enable chronological filtering/sorting and interval arithmetic; non-standard date strings easily sort incorrectly.
- `TEXT` supports string matching and text search; collation and case-insensitive matching must be chosen intentionally.
- `BOOLEAN` makes flag queries explicit; multi-level statuses need dedicated types/domains.
- `JSONB` has dedicated operators and indexing mechanisms, though lookup strategies must reflect actual JSON structure.

Common index examples:

```sql
CREATE INDEX idx_orders_customer_placed
ON orders (customer_id, placed_at DESC);

CREATE INDEX idx_products_active_price
ON products (is_active, current_price_vnd);
```

These are only **index candidates**. PostgreSQL already creates indexes for `PRIMARY KEY` and `UNIQUE` constraints, so avoid redundant indexes. Index costs include storage and write overhead; effectiveness depends on selectivity, data distribution, and execution plans.

### Avoid Casting Columns Whenever Possible

If `customer_id` is `BIGINT`, pass an appropriately typed integer parameter from the application; do not treat every key as a string and cast the column:

```sql
-- Unnecessary and can block index usage by casting the column to TEXT:
SELECT * FROM customers WHERE customer_id::TEXT = '123';

-- Explicitly typed expression matching the column:
SELECT * FROM customers WHERE customer_id = 123;
```

Some DBMS engines can optimize certain casts, but you should not rely on ambiguous implicit casts. Aim for consistent types across **PK and FK**, between application parameters and columns, and within ETL pipelines.

## 13. Safe Type Conversion and Schema Evolution

Data designs evolve over time. For instance, `stock_on_hand` starts as `SMALLINT` but demand grows; or a legacy `price` column is `TEXT` containing mixed `'300000'`, `'300.000'`, and `'N/A'` values.

### 13.1. Converting Strings to Numbers Is Not Just `ALTER COLUMN`

You must handle:

1. **Inspect the actual data domain:** are there `NULL`s, empty strings, negative numbers, thousand separators, currency symbols, or out-of-range values?
2. **Define the conversion:** does `'300.000'` mean three hundred thousand or three hundred point zero? Separator conventions depend on locale; do not guess.
3. **Clean and validate:** normalize inputs, isolate malformed rows, and verify before writing new data.
4. **Plan the migration:** for large tables or zero-downtime systems, consider adding a new column, backfilling in batches, controlled dual-write/dual-read, switching the application, and then dropping the old column.
5. **Verify post-change:** check row counts, compare monetary totals, inspect constraints and indexes, and observe live queries.

Directly changing a column type with `ALTER TABLE` can require locks and table rewrites depending on the conversion and DBMS; never assume every change is instantaneous or non-disruptive.

### 13.2. Risks from External Systems

APIs, message queues, mobile apps, and data warehouses may have different numeric types. In JavaScript, the `Number` type cannot accurately represent every integer above `2^53 − 1`; thus, large `BIGINT` IDs can lose precision if passed through JSON as ordinary numbers in certain clients. Establish clear API conventions for IDs, such as representing `BIGINT` IDs as strings when clients lack safe big-integer support.

Date-time values also require **contracted formats and time zones**; do not use `'15/12/26'` when another system might parse it as month/day/year.

## 14. Practice Exercises and Answers

### Exercise 1 — Code with Leading Zeros

A store has partner code `'000043'`. Should `INTEGER` be chosen because it consists entirely of digits?

**Answer:** No. This is an identifier whose representation matters, so use `TEXT`/`VARCHAR` with length/format constraints to preserve leading zeros.

### Exercise 2 — Prices and Floating-Point Numbers

A product price is 12.50 USD and requires tax calculation. Should it be stored as `REAL` or `NUMERIC`?

**Answer:** Prefer `NUMERIC` with appropriate precision/scale, or an integer in minor currency units alongside a currency code. `REAL` is approximate and unsuitable as the authoritative source for monetary amounts requiring exact reconciliation.

### Exercise 3 — Flag or Status

A payment can be `pending`, `succeeded`, or `failed`. Should only `is_paid BOOLEAN` be used?

**Answer:** Insufficient to represent three states. Use a status field with a finite domain; "is paid?" can be derived from the status data and reconciliation rules.

### Exercise 4 — Birth Date and Instant

What types should `birth_date` and `ordered_at` use?

**Answer:** `birth_date DATE` because it is purely a calendar date; `ordered_at TIMESTAMPTZ` because an absolute instant is needed and display may vary by time zone.

### Exercise 5 — Can `NULL` Bypass `CHECK`?

Can `quantity INTEGER CHECK (quantity > 0)` accept `NULL`?

**Answer:** Yes. With `NULL`, the comparison evaluates to `UNKNOWN`, and `CHECK` does not reject it. To forbid missing data, `NOT NULL` is required.

### Exercise 6 — Sorting Numeric Strings

A table stores `quantity` as `TEXT`, containing `'2'`, `'10'`, and `'9'`. Does ascending `ORDER BY quantity` sort in numeric order?

**Answer:** Not guaranteed. String ordering can produce `'10'`, `'2'`, `'9'` under lexicographical comparison. Use a numeric type and domain checks if the data represents quantities.

### Exercise 7 — Two Price Columns

Why must `products.current_price_vnd` and `order_items.unit_price_vnd` remain two separate columns even though both have type `NUMERIC(14,0)`?

**Answer:** One is the **current** price that can change; the other is the **locked historical** price protecting order totals and auditability. Same type, different business facts.

### Exercise 8 — Large IDs over an API

An application uses `BIGINT` IDs while the web frontend uses JavaScript `Number`. What risk arises when IDs exceed the safe integer limit?

**Answer:** JavaScript `Number` can round and lose precision. The API contract should transmit IDs as strings or use an appropriate, consistent big-integer representation.

### Exercise 9 — Flexible Metadata

Keyboards need `switch_type`, monitors need `refresh_rate`. Should `product_id`, `price`, and `stock` all be placed into a single `JSONB` field for simplicity?

**Answer:** `JSONB` can be used for category-flexible attributes, but keys, prices, and inventory participating in transactions and constraints should generally have explicit columns. Avoid using `JSONB` as a replacement for the entire business model.

## 15. Checklist When Evaluating a Data Column

| Question | Decision Example |
|---|---|
| Is it a **quantity** or an **identifier**? | `quantity INTEGER`, `phone_e164 TEXT` |
| Must formatting be preserved (leading zeros, `+`, hyphens)? | `sku TEXT` |
| What are min/max and decimal places? | `NUMERIC(14,0)` + `CHECK` for VND |
| Can the value be missing? What does missing mean? | `birth_date DATE NULL`, `created_at TIMESTAMPTZ NOT NULL` |
| Are there uniqueness or referential rules? | `UNIQUE(sku)`, `FOREIGN KEY(customer_id)` |
| How do users calculate/sort/filter on it? | `TIMESTAMPTZ` for time ranges; `INTEGER` for quantities |
| Are there Unicode or case-comparison requirements? | Email and names need explicit policies |
| Can values grow or change format? | `BIGINT` for massive counters; migration plan |
| Must data integrate across APIs, queues, or warehouses? | Standardize ID, currency, and date-time formats |
| Does the column need an index? | Based on actual queries, selectivity, and write cost |

## 16. Core Takeaways

**Choosing a data type is a business-modeling decision, not merely storage optimization.** A well-designed column conveys accurate semantics, covers the full domain, supports required operations, and is paired with integrity constraints.

- **Quantities** use integers with valid domains; **codes and phone numbers** are text even when composed of digits.
- **Money and financial ratios** require exact decimal representation or integer currency units with explicit rounding rules; avoid using `FLOAT` to settle money.
- **Birth dates** are `DATE`; **event timestamps** are typically `TIMESTAMPTZ`; local appointments require time zone context.
- **`NULL` differs from 0, empty string, and false**; `NOT NULL`, `CHECK`, `UNIQUE`, and `FOREIGN KEY` protect distinct rules.
- **Data types, queries, indexes, transactions, and interchange formats** must be designed cohesively.

In **DATABASE_FUNDAMENTALS**, selecting the right data types lays the groundwork so subsequent topics—SQL, normalization, transactions, concurrency, indexing, and data warehousing—operate accurately, testably, and maintainably.
