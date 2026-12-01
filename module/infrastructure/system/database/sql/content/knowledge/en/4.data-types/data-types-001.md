# Choosing SQL Data Types by Meaning, Domain, and Precision

A column in a database does not merely store bytes. A column's data type also expresses the **meaning of the data**, restricts valid values, determines how comparisons and calculations work, and affects memory, indexes, and scalability. Choosing the wrong type can lose digits, allow nonsensical states, or prevent queries from leveraging indexes.

For example, a phone number like `0901234567` consists of digits, but it is not a quantity for addition or subtraction. A price like `19.99` requires exact decimal arithmetic; a transaction timestamp needs a temporal representation; a measured ratio may tolerate approximate rounding error. Therefore, you should never choose a type solely based on the surface appearance of a value.

> The examples use SQL syntax close to PostgreSQL. Type names, length limits, and the behavior of `TIMESTAMP`, `BOOLEAN`, `ENUM`, `JSON`, `UUID`, and storage internals differ across PostgreSQL, MySQL, SQL Server, Oracle, and SQLite. Always consult the documentation of your specific DBMS when implementing.

## 1. Three Questions Before Choosing a Type

1. **Meaning:** Is this a quantity, money, ratio, identifier, text, calendar date, point in time, state, or binary data? What operations are valid on it?
2. **Domain:** What are the minimum/maximum values, number of digits, text length, allowed value set, `NULL` possibility, and expected growth?
3. **Precision:** Is rounding allowed? If it is a decimal number, how many integer digits and fractional digits are needed? If it is a time value, do you need second, millisecond, or microsecond resolution? If it is text, do you need to preserve all Unicode characters?

Only after answering these should you weigh storage cost, query performance, application compatibility, and schema evolution flexibility.

| Data | Usually Suitable Type | Why |
|---|---|---|
| Integer product quantity | `INTEGER` / `BIGINT` | Arithmetic addition, subtraction, comparison; clear numeric domain |
| Price, monetary amount with fixed decimal places | `DECIMAL(p,s)` / `NUMERIC(p,s)` | Exact decimal calculation |
| Scientific measurement with margin of error | `REAL` / `DOUBLE PRECISION` | Approximate real-number representation across a very wide range |
| Phone number, postal code | `VARCHAR(n)` or `TEXT` | Preserves leading zeros, `+` signs, hyphens, and avoids arithmetic |
| SKU code, invoice code | `VARCHAR(n)` | Identifier that may contain letters, digits, and separators |
| Name, description | `VARCHAR(n)` / `TEXT` | Unicode text data |
| Date of birth, due date | `DATE` | Only calendar date needed, no time of day |
| Daily opening hours | `TIME` | Only time of day needed; time zone must be handled by context |
| Record creation timestamp | `TIMESTAMP WITH TIME ZONE` or equivalent | Needs to pinpoint an instant on the timeline |
| Yes/no | `BOOLEAN` | Accurately represents a two-state logical domain, with `NULL` if unknown |
| Random identifier | `UUID` if supported by DBMS | Unique identifier without assuming numeric meaning |
| Raw file, image | `BLOB` / `BYTEA` | Stores raw bytes, not text |

## 2. Integers: Choose Based on Actual Domain

Common integer type families include `SMALLINT`, `INTEGER` (`INT`), and `BIGINT`. In PostgreSQL, they use 2, 4, and 8 bytes respectively, with signed value ranges:

| PostgreSQL Type | Value Range |
|---|---:|
| `SMALLINT` | −32,768 to 32,767 |
| `INTEGER` | −2,147,483,648 to 2,147,483,647 |
| `BIGINT` | −9,223,372,036,854,775,808 to 9,223,372,036,854,775,807 |

Other systems may provide `TINYINT`, `UNSIGNED` types, or different limits. Never assume every system supports the exact same types or numeric ranges.

If `quantity` is never negative, `INTEGER` combined with `CHECK (quantity >= 0)` expresses the business rule. If an event counter could grow past 2.1 billion, consider `BIGINT` from the start. Auto-incrementing primary keys often use `BIGINT` at large scale, though actual requirements and index overhead still need to be weighed.

```sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    quantity INTEGER NOT NULL DEFAULT 0,
    CONSTRAINT ck_inventory_quantity CHECK (quantity >= 0)
);
```

**Distinguishing numbers from identifiers:** `employee_number` can be an integer if the application genuinely treats it as a count and there are no leading zeros. Conversely, `customer_code = '000047'` must be stored as a string if the 6-character length and leading zeros are part of the code.

## 3. Exact Decimals and Approximate Floating-Point Numbers

### `DECIMAL(p,s)` / `NUMERIC(p,s)`

`p` (*precision*) is the total number of decimal digits; `s` (*scale*) is the number of digits after the decimal point. Thus, `DECIMAL(12,2)` typically holds up to 10 integer digits and 2 fractional digits, such as `1234567890.12`; it cannot store `12345678901.23` because that exceeds the total precision of 12 digits.

```sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    unit_price NUMERIC(12, 2) NOT NULL,
    tax_rate NUMERIC(7, 6) NOT NULL,
    CONSTRAINT ck_price_nonnegative CHECK (unit_price >= 0),
    CONSTRAINT ck_tax_range CHECK (tax_rate BETWEEN 0 AND 1)
);
```

Some systems may round an input number to `s` digits before checking limits; do not rely on `NUMERIC(12,2)` to automatically **reject** every value with more than two decimal places. If rejection rather than rounding is required, validate at the input layer and/or add constraints suited to the DBMS.

Currency is not just a data type: you must define the currency unit, smallest fractional unit, rounding rules, and tax calculation method. For instance, storing `amount NUMERIC(18,2)` alongside `currency_code CHAR(3)` may fit when the system only supports currencies with two decimal places; if it supports multiple currencies with different fractional rules, design according to those specific requirements. Another option is storing the count of minor units as `BIGINT` once the unit is clearly specified and conversions are controlled.

### `REAL` / `FLOAT` / `DOUBLE PRECISION`

Floating-point types typically use approximate binary representations per the IEEE 754 standard (depending on the DBMS). They are suitable for measurements, simulations, sensor data, and calculations that tolerate rounding error; they are unsuitable as the default type for monetary amounts requiring exact decimal results.

For example, the decimal value `0.1` generally cannot be represented exactly in binary floating point. Therefore, adding `0.1 + 0.2` in floating point may not compare exactly equal to `0.3` in certain contexts. When using floating-point numbers, compare with an appropriate tolerance and avoid exact equality checks unless the algorithm guarantees it.

**Rule of thumb:** values requiring financial reconciliation, monetary calculation, or exact regulatory ratios → `NUMERIC/DECIMAL`; measurements or simulations needing a wide range and tolerating error → approximate floating-point types.

## 4. Strings and Unicode: Lengths Must Follow Data Rules

`CHAR(n)` is a fixed-length string that may be space-padded; `VARCHAR(n)` limits length; `TEXT` suits content without a short, fixed length limit. In PostgreSQL, do not assume `VARCHAR(n)` is faster than `TEXT`: storage and performance depend on the DBMS, data, indexes, and queries.

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name VARCHAR(200) NOT NULL,
    phone VARCHAR(32),
    postal_code VARCHAR(20),
    notes TEXT
);
```

A few important considerations:

- Phone numbers can start with `0`, contain `+84`, spaces, or extensions. Store them as strings, and normalize formatting separately if needed for search.
- Postal codes, item codes, and card numbers serve as identifiers and are not used in arithmetic; avoid integer types even if they consist only of digits.
- Personal names have diacritics, multiple scripts, and variable lengths; design for Unicode and verify an appropriate collation. Length in **characters** does not always equal length in **bytes** or the number of user-perceived characters.
- `CHAR(n)` is not inherently better than `VARCHAR(n)` for fixed codes. Trailing space padding can affect comparisons and application handling; check your DBMS behavior.
- A `VARCHAR(n)` limit should come from a business rule or protocol specification, not an arbitrary number like 255 on every column.

**Collation** affects sorting and comparison, such as case and accent sensitivity. Choose a collation that fits the linguistic needs, and keep in mind that `UNIQUE` constraints can be affected by the comparison rules in use. If you need case-insensitive email lookups, define an explicit normalization/comparison policy and matching index.

## 5. Dates, Times, and Time Zones

This group is very easy to get wrong because multiple distinct concepts look similar when displayed as digits.

| Data Meaning | Suggested Type | Example |
|---|---|---|
| Calendar date independent of time | `DATE` | `2026-11-14` |
| Time of day | `TIME` | `09:30:00` |
| Local date and time without a time zone | `TIMESTAMP WITHOUT TIME ZONE` | A meeting scheduled for 09:30 under local rules |
| An instant occurring globally | `TIMESTAMP WITH TIME ZONE` in PostgreSQL | The moment an order was placed |

In PostgreSQL, `TIMESTAMP WITH TIME ZONE` (`timestamptz`) represents **an absolute instant in time**, normalized internally and displayed in the session's time zone; it **does not preserve the original time zone name** such as `Asia/Ho_Chi_Minh`. If the business needs to know the time zone chosen by the user, store that information separately. Other DBMSs, especially SQL Server and MySQL, have different types and behaviors; do not equate them just because the names look similar.

```sql
CREATE TABLE appointments (
    appointment_id BIGINT PRIMARY KEY,
    starts_at TIMESTAMPTZ NOT NULL,
    time_zone VARCHAR(64) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

For recurring appointments at 09:00 every morning local time, storing only a `TIMESTAMPTZ` is insufficient to compute future occurrences across Daylight Saving Time transitions. Store the local schedule rule and the IANA time zone name if the problem requires it. Never store critical timestamps as arbitrary `VARCHAR` strings, as you lose type checking and invite formatting, sorting, and comparison bugs.

## 6. Booleans, State Sets, and `NULL`

`BOOLEAN` fits true/false attributes such as `is_active`. In SQL, `NULL` represents a missing or unknown value; logical expressions can evaluate to `UNKNOWN` under three-valued logic. Thus, `NULL` is not synonymous with `FALSE`.

```sql
CREATE TABLE user_settings (
    user_id BIGINT PRIMARY KEY,
    notifications_enabled BOOLEAN NOT NULL DEFAULT FALSE
);
```

If an attribute has multiple states such as `PENDING`, `PAID`, and `CANCELLED`, using `BOOLEAN` violates the semantic domain. You can use `VARCHAR` with `CHECK`, a lookup table with a foreign key, or `ENUM` if supported by the DBMS. The choice depends on how often the state set changes and metadata management needs.

```sql
CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    status VARCHAR(16) NOT NULL DEFAULT 'PENDING',
    CONSTRAINT ck_order_status CHECK (status IN ('PENDING', 'PAID', 'CANCELLED'))
);
```

`NOT NULL` is part of domain design. Allow `NULL` when it genuinely means "not provided" or "unknown," rather than using an empty string, `0`, or a sentinel date like `1900-01-01` as a placeholder without a business definition.

## 7. UUID, JSON, Binary, and Specialized Types

- **UUID:** fits distributed identifiers or non-guessable IDs. A UUID does not mean the data is encrypted or secret; random UUIDs can alter index locality compared to sequential IDs. When UUIDs are needed, prefer a native `UUID` type if supported by the DBMS.
- **JSON/JSONB:** suited for extensible attributes with varying structure or integration payloads. Core fields that are frequently filtered, joined, or constrained should be explicit relational columns; do not dump the entire model into a JSON column just to avoid schema design. `JSONB` is specific to PostgreSQL and differs from `JSON` in behavior and indexing.
- **BLOB/BYTEA:** stores binary bytes such as documents or images; consider storing objects in object storage and keeping the URI/metadata in the DB when files are large or need independent distribution.
- **ARRAY, INTERVAL, spatial types (GIS):** use when semantics and operations demand them, while verifying support, indexing, and DBMS lock-in.

## 8. Data Types and Constraints Must Go Together

A data type only enforces the **technical** domain; constraints express the **business** domain. `INTEGER` can still hold negative numbers; `NUMERIC(12,2)` can still hold negative prices; `VARCHAR(3)` can still hold three invalid characters.

```sql
CREATE TABLE order_items (
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL,
    sku VARCHAR(40) NOT NULL,
    quantity INTEGER NOT NULL,
    unit_price NUMERIC(14, 2) NOT NULL,
    discount_rate NUMERIC(5, 4) NOT NULL DEFAULT 0,
    CONSTRAINT pk_order_items PRIMARY KEY (order_id, line_no),
    CONSTRAINT ck_line_no CHECK (line_no > 0),
    CONSTRAINT ck_quantity_positive CHECK (quantity > 0),
    CONSTRAINT ck_price_nonnegative CHECK (unit_price >= 0),
    CONSTRAINT ck_discount_rate CHECK (discount_rate BETWEEN 0 AND 1)
);
```

The design above ensures quantity is greater than 0, unit price is non-negative, and discount rate is between 0 and 1. `discount_rate NUMERIC(5,4)` provides a resolution of 0.0001; if finer precision is needed, increase the scale. Production systems also require foreign keys to orders/products, state transition rules, and proper transactions.

Do not treat `CHECK` as the answer for every validation. For instance, validating a standards-compliant email address in practice is very complex, so application validation is usually combined with essential database constraints. Use `UNIQUE` for non-duplication rules and `FOREIGN KEY` for referential integrity.

## 9. From Business Requirements to DDL: A Practical Example

Suppose a sales application needs to store:

| Attribute | Requirement | Decision |
|---|---|---|
| Order ID | Identifier, no arithmetic | `BIGINT` as primary key |
| Customer code | May contain letters and leading zeros | `VARCHAR(30)` |
| Total amount | Up to 12 integer digits and 2 decimal digits | `NUMERIC(14,2)` |
| Currency | Three-letter ISO code | `CHAR(3)` with catalog validation at an appropriate layer |
| Placed timestamp | Comparable across time zones | `TIMESTAMPTZ` (PostgreSQL) |
| Status | Only a fixed set of valid values | `VARCHAR(16)` + `CHECK` |
| Notes | Unpredictable text length | `TEXT` |

```sql
CREATE TABLE sales_orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_code VARCHAR(30) NOT NULL,
    total_amount NUMERIC(14, 2) NOT NULL,
    currency_code CHAR(3) NOT NULL,
    placed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status VARCHAR(16) NOT NULL DEFAULT 'PENDING',
    note TEXT,
    CONSTRAINT ck_total_amount CHECK (total_amount >= 0),
    CONSTRAINT ck_currency_code CHECK (currency_code ~ '^[A-Z]{3}$'),
    CONSTRAINT ck_sales_status CHECK (status IN ('PENDING', 'PAID', 'CANCELLED'))
);
```

`GENERATED ALWAYS AS IDENTITY`, `TIMESTAMPTZ`, and the regex operator `~` here follow PostgreSQL; adjust them when porting across DBMSs. A three-uppercase-letter constraint **does not guarantee** that the currency code actually exists in ISO 4217: guaranteeing that requires a valid reference catalog and an update policy for it.

### How to Verify Before Finalizing a Schema

1. List a few valid and **invalid** values for each column, including boundary values.
2. Estimate annual growth limits: record count, maximum total value, longest code length.
3. Identify required calculations, comparisons, sorting, filters, and indexes.
4. Specify policies for rounding, time zones, Unicode, `NULL`, and data normalization.
5. Write `NOT NULL`, `CHECK`, `UNIQUE`, and `FOREIGN KEY` constraints from business invariants; test inserting boundary values on the target DBMS.
6. Verify type mapping between the database and application, such as Java `BigDecimal` for `NUMERIC`, `LocalDate` for `DATE`, `Instant` or `OffsetDateTime` depending on how instants are mapped, and `Long` for `BIGINT`. Mapping and time zone handling also depend on the driver/JPA and configuration.

## 10. Common Mistakes

| Wrong Choice | Consequence | Fix |
|---|---|---|
| Using `FLOAT` for monetary amounts requiring reconciliation | Binary representation rounding error | `DECIMAL/NUMERIC` with explicit precision and scale |
| Using `INT` for phone numbers/postal codes | Drops leading zeros, cannot store `+` | Use a string type |
| Using `VARCHAR` for timestamps | Hard to validate and perform date/time operations | Use an appropriate date/time type |
| Using `TIMESTAMP` without time zone context | Discrepancies across multi-region integrations | Distinguish local wall-clock time from absolute instants |
| Choosing `VARCHAR(255)` for every string | Fails to express business limits | Define realistic limits or use `TEXT` |
| Choosing `SMALLINT` just to save bytes | Risk of value range overflow | Estimate growth and pick a sufficiently wide range |
| Using `BOOLEAN` for multiple states | Cannot represent full business lifecycle | Use a constrained state set |
| Using `NULL` or sentinel values ambiguously | Ambiguous data, incorrect queries | Define `NULL` semantics and apply constraints |
| Putting all attributes into JSON | Hard to validate, join, and tune queries | Design relational columns for core attributes |

## Conclusion

The process of choosing data types should start with **meaning → domain → precision**, followed by adding business constraints and testing on the actual DBMS. A well-chosen data type helps the database prevent bad data from the start, preserve required precision, support clear queries, and reduce future schema migration costs.
