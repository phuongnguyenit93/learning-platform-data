# Choosing Data Types by Value Domain and Storage Cost

## Learning Objectives

After this lesson, you will be able to:

- Determine the value domain, precision, and validation rules before choosing a data type for a column.
- Compare the storage costs of numeric, string, temporal, UUID, JSON, and binary data types.
- Explain how row width affects page density, buffer cache, I/O, and index size.
- Avoid errors involving numeric overflow, rounding, time zones, collation, implicit type conversion, and NULL representation.
- Design schemas with data types suited to actual queries, constraints, and read/write workloads.

## 1. Choosing a Data Type Is a Semantic and Performance Decision

A data type describes the domain of values a column is allowed to hold and how the database management system (DBMS) stores, compares, computes, indexes, and transmits those values. Choosing a data type therefore directly affects business correctness, storage capacity, and processing cost.

In the DATABASE_PERFORMANCE module, the data model needs to support goals such as reducing row size, keeping indexes compact, limiting I/O, helping the optimizer produce accurate estimates, and avoiding unnecessary type conversions. However, choosing a type that is too narrow just to save a few bytes can cause numeric overflow or force schema changes as data grows.

The principle is to choose the smallest type that still safely represents the entire valid value domain over the expected lifecycle of the data. The value domain must include boundary values, growth, data imported from other systems, and known future requirements.

Before choosing a type, answer the following:

- Can values be negative or only non-negative?
- What are the minimum and maximum values?
- Is there a fractional part? If so, how many digits of precision are required?
- What is the unit of measurement: VND, cents, seconds, milliseconds, meters, or percent?
- Does it need to be compared by order, by range, or used as a join key?
- Does the data need to preserve the exact format entered by the user or only the normalized value?
- Are there rules regarding NULL, uniqueness, code domains, or time zones?

## 2. Value Domains and Integer Types

Integer types are suitable for counts, numeric identifiers, quantities, coded statuses, and values without a fractional part. Choose the width based on the value domain, not on current row counts or sample metrics.

### Common Widths

| Type | Typical Data Size | Typical Signed Range |
| --- | ---: | --- |
| 8-bit integer | 1 byte | -128 to 127 |
| 16-bit integer | 2 bytes | -32,768 to 32,767 |
| 32-bit integer | 4 bytes | -2,147,483,648 to 2,147,483,647 |
| 64-bit integer | 8 bytes | approximately -9.22 × 10^18 to 9.22 × 10^18 |

These are typical widths and value domains. Type names, unsigned types, and storage details vary across DBMSs.

| DBMS | Selected Integer Types |
| --- | --- |
| PostgreSQL | `smallint` (2 bytes), `integer` (4 bytes), `bigint` (8 bytes) |
| MySQL | `TINYINT` (1 byte), `SMALLINT` (2), `MEDIUMINT` (3), `INT` (4), `BIGINT` (8); supports `UNSIGNED` |
| SQL Server | `tinyint` (1 byte, non-negative), `smallint` (2), `int` (4), `bigint` (8) |

### Do Not Choose a Type That Is Too Narrow

Suppose a table currently has 20,000 customers. Using a 16-bit type for `customer_id` might suffice right now if only positive numbers are used, but the signed range only goes up to 32,767. As the system grows, the column may hit the limit and require a migration on a large table along with its foreign keys, indexes, and integrated systems.

For primary keys, consider the data growth rate, lifespan, number of records that may be imported from multiple sources, and potential data merges. `bigint` uses more bytes than `int`, but provides a large range and avoids an expensive type change later.

### Signed and Unsigned

MySQL supports `UNSIGNED` integer types, extending the upper non-negative range. PostgreSQL does not have a direct equivalent unsigned integer type; SQL Server `tinyint` is non-negative, while larger integer types are signed.

Do not choose unsigned merely because a column is normally non-negative if the application needs portability across multiple DBMSs. You can use a signed type together with a CHECK constraint `value >= 0` to express the domain rule in a more portable way.

Example:

```sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    quantity INTEGER NOT NULL CHECK (quantity >= 0)
);
```

A CHECK constraint protects the data domain on the database side. The data type still needs to be wide enough for the maximum valid value.

## 3. Exact Decimals and Floating-Point Numbers

Not every number with a fractional part should use the same type.

### DECIMAL/NUMERIC for Values Requiring Exactness

`DECIMAL(p, s)` or `NUMERIC(p, s)` represents a decimal number with declared precision and scale:

- `p` is the total number of significant digits stored.
- `s` is the number of digits to the right of the decimal point.

For example, `DECIMAL(12, 2)` allows up to 12 digits in total, with 2 digits in the fractional part. This is usually the right choice for currency, prices, taxes, or measurements requiring deterministic rounding rules.

```sql
CREATE TABLE invoice_lines (
    line_id BIGINT PRIMARY KEY,
    quantity DECIMAL(12, 3) NOT NULL,
    unit_price DECIMAL(19, 4) NOT NULL,
    line_total DECIMAL(19, 2) NOT NULL
);
```

The precision and storage size of DECIMAL/NUMERIC depend on the DBMS. Do not assume every product stores the same number of bytes for the same precision.

### FLOAT/REAL/DOUBLE for Approximate Values

Floating-point types use an approximate binary representation. Many decimal numbers such as 0.1 cannot be represented exactly in finite binary form, so calculations can introduce small rounding errors.

FLOAT/REAL/DOUBLE are suitable for scientific measurements, simulations, statistics, or algorithms that tolerate approximation and require a wide dynamic range. They are generally unsuitable for storing money that requires exact reconciliation.

Example:

```sql
-- Monetary value requiring exact precision
unit_price DECIMAL(19, 4) NOT NULL

-- Measured temperature that can tolerate approximation per application requirements
temperature DOUBLE PRECISION
```

### Storing Money as Integers in the Minor Unit

Another design is to store money as an integer in the smallest unit, such as cents or VND depending on the currency. This avoids floating-point errors, but requires specifying the unit, the number of decimal places per currency, and rounding rules.

Do not assume every currency has two decimal places. If the system supports multiple currencies, you need to store the currency code and appropriate scale rules. Using DECIMAL is often simpler when financial calculations require explicit precision/scale.

### Controlling Overflow and Rounding

Overflow can happen not only in columns but also in intermediate expressions. For example, `quantity * unit_price` can exceed the precision of the result type if `quantity` is large or the scale is insufficient.

Check the following:

- The precision and scale of each operand.
- The result type of multiplication, division, SUM, and AVG in the DBMS.
- Rounding rules at each step and at the time of storage.
- The maximum business value, not just existing data.
- Behavior when a value exceeds the domain: raising an error, rounding, or truncating depending on the DBMS and configuration.

## 4. BOOLEAN, Status Codes, and ENUM

True/false values should use the BOOLEAN type or an equivalent if the DBMS supports it. Avoid storing `true`, `false`, `yes`, `no`, `1`, `0` as arbitrary strings because it increases storage and makes comparison predicates prone to inconsistency.

Not every DBMS has the same physical Boolean type. PostgreSQL has `boolean`; SQL Server typically uses `bit`; MySQL has a `BOOL`/`BOOLEAN` alias based on `TINYINT(1)`. Use the type and conventions of the target platform.

For small sets of statuses, you can use numeric codes or short strings combined with a CHECK constraint or a lookup table:

```sql
CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    status VARCHAR(16) NOT NULL
        CHECK (status IN ('PENDING', 'PAID', 'CANCELLED'))
);
```

ENUM can save space or enforce a set of values in some DBMSs, but how values are added/sorted and portability differ across platforms. If statuses change frequently, require metadata descriptions, need translations, or have their own business relationships, a reference/lookup table is usually more flexible.

Do not use integers without an explicit mapping table to encode statuses. When reading data or analyzing logs, the code `3` has no meaning unless you know which status it represents.

## 5. Choosing String Types by Length and Semantics

String types need to reflect maximum length, character set, comparison rules, and whitespace handling.

### CHAR and VARCHAR

- `CHAR(n)` represents a fixed-length string and may pad with spaces according to DBMS rules.
- `VARCHAR(n)` represents a variable-length string with a declared length limit.
- `TEXT` or large string types are suitable for long content, though you must check product limits and indexing capabilities.

There is no rule that CHAR is always faster than VARCHAR. For variable-length data, VARCHAR usually avoids storing unnecessary padding. CHAR can be suitable for fixed-length codes, provided you understand its whitespace comparison semantics.

In PostgreSQL, `text` and `varchar` have similar storage behavior in most cases; the `varchar(n)` limit acts primarily as a length constraint. SQL Server distinguishes `char`/`varchar` from `nchar`/`nvarchar`; Unicode types have their own storage calculation rules. MySQL depends on the charset and collation of the column/table.

### Unicode and Character Sets

If data can contain Vietnamese or multiple languages, choose a character set that fully supports Unicode. Never assume one character always takes one byte. UTF-8 uses 1 to 4 bytes per code point; UTF-16 typically uses 2 or 4 bytes.

The length in `VARCHAR(n)` may be counted in characters or bytes depending on the DBMS and charset. Check the product documentation, especially when integrating data from multiple systems.

### Collation and Comparison

Collation determines string comparison and sorting rules, such as case sensitivity, accent sensitivity, and dictionary order. Two columns with different collations can trigger conversions or complicate JOIN/ORDER BY queries.

Choose the collation based on business rules and keep it consistent across columns that are frequently joined or compared. Do not change a collation just to force index usage, because doing so can alter search semantics.

### Storing Phone Numbers, Postal Codes, and Identifiers

Values that look like numbers but are not used for arithmetic should be stored as strings:

- Phone numbers may have a `+` sign, country code, and leading zeros.
- Postal codes may contain letters and leading zeros.
- Order codes may have prefixes or separators.
- Account numbers may exceed integer ranges or need to preserve formatting.

If stored as numeric types, leading zeros can be lost and arithmetic operations have no business meaning.

## 6. Dates, Times, Time Zones, and Precision

Date and time handling requires distinguishing an absolute point in time (instant) from a local date and time.

- **DATE:** calendar date, without a time of day.
- **TIME:** time of day, not tied to a date.
- **TIMESTAMP/DATETIME:** date and time; time zone semantics depend on the DBMS and specific type.
- **Timestamp with time zone / datetimeoffset:** types with semantics related to time zones or offsets specific to the DBMS.

### Storing Absolute Points in Time

For event timestamps such as a successful payment, login, or notification delivery, you usually need to store an instant that can be converted consistently. A common convention is to accept input with a time zone, normalize it to UTC in the application layer or DBMS, and display it in the user's time zone.

PostgreSQL `timestamp with time zone` (`timestamptz`) stores the instant according to its internal representation and displays it in the session's time zone; it does not preserve the original time zone name entered by the user. `timestamp without time zone` is simply a local date-time with no time zone attached.

MySQL `TIMESTAMP` converts between the session time zone and an internal UTC value according to product rules; `DATETIME` stores the date-time value without automatically converting according to the session time zone.

SQL Server has `datetime2`, which does not store an offset; `datetimeoffset` stores the date-time along with an offset. An offset is not synonymous with a time zone region name that carries DST rules.

### Storing Local Schedules

An appointment such as 9:00 AM on May 15 in a specific city is a local date-time tied to a time zone region. If you only store a UTC timestamp without keeping the zone, its meaning can break when DST rules or local schedules change.

For future schedules, consider storing both the local date-time and the IANA time zone ID such as `Asia/Ho_Chi_Minh`, along with a policy for handling time zone rule changes. For events that have already occurred, storing a UTC instant is usually necessary to compare ordering and exact timing.

### Temporal Precision

Not all DBMSs share the same precision. Some types store microseconds, while others have different precision or allow specifying fractional seconds precision. Choose precision according to the data source and business requirements; there is no need to store nanoseconds if the device only measures to the millisecond.

For durations, use an interval/duration type if appropriate for the DBMS and business logic, or store an integer with an explicit unit. Do not store durations as strings like `"00:05:30"` if you frequently need to add, subtract, or filter by ranges.

## 7. UUIDs and Identifier Keys

A UUID is a 128-bit identifier, typically occupying 16 bytes in binary form. Its hyphenated string representation is usually 36 characters long, excluding string type and collation overhead.

For example, UUIDs can be useful when IDs must be generated across multiple services or nodes without requesting sequential numbers from a central database. However, UUIDs are not automatically better than BIGINT.

| Characteristic | Sequential BIGINT | Random UUID |
| --- | --- | --- |
| Key size | Typically 8 bytes | 16 bytes in binary; display string is longer |
| Distributed generation | Requires an ID allocator or range partitioning | Can be generated independently with very low collision probability |
| B-tree insertion order | Usually good locality when monotonically increasing | Random UUIDs can insert into many regions of the tree |
| Secondary index size | Smaller keys generally keep indexes compact | Wide keys can make secondary indexes larger |

Random UUIDs such as UUIDv4 can increase page splits and reduce locality when used as a clustered key or primary key in a B-tree storage structure. Time-ordered UUIDs such as UUIDv7 can improve insertion locality compared to purely random UUIDs, but are still wider than BIGINT and require checking implementation details.

If using UUIDs, store them using a native UUID type or 16-byte binary form when supported by the DBMS, rather than a 36-character string in every index. In MySQL, you can use `BINARY(16)` with a consistent byte-order convention. Do not change byte order arbitrarily across services.

## 8. JSON, XML, and Semi-Structured Data

JSON is well suited for flexible payloads, attributes that vary by object type, or data that needs to be stored together as a document. However, if a JSON field is frequently used for filtering, JOINs, sorting, partitioning, or constraints, consider promoting that field to a strongly typed column.

Example:

```sql
CREATE TABLE events (
    event_id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    event_type VARCHAR(40) NOT NULL,
    occurred_at TIMESTAMP NOT NULL,
    payload JSON
);
```

`tenant_id`, `event_type`, and `occurred_at` are stable attributes used for filtering and analysis, so they can be placed as columns. `payload` holds extensible attributes.

Indexes on JSON carry their own overhead and depend on the DBMS's operators, operator classes, or generated/computed column mechanisms. Do not index the entire payload if queries only target a single scalar; specialized indexes can be large and expensive to maintain on writes.

XML or other document types require similar considerations: choose a native type when structural manipulation is needed and tooling support is good; use text when you only need to store the raw content, while still enforcing encoding and validation at the appropriate layer.

## 9. BINARY, BLOB, and Large Data

Binary data such as images, files, encrypted content, or compressed payloads can be stored in BLOB/BYTEA/VARBINARY or an external object storage system.

Storing large data inline in rows can make rows wide, increase I/O, and force queries that only need metadata to read across more pages if they unnecessarily fetch the payload. Many DBMSs have mechanisms to store large data out-of-row or in overflow pages, but accessing the payload still incurs extra I/O.

Consider storing metadata in the database and large content in object storage when:

- Payloads are very large and commonly streamed.
- Distribution via CDN or separate storage lifecycle policies are needed.
- Database backup/restore should not carry the entire file storage volume.
- The application can manage references, access permissions, and consistency between metadata and objects.

Storing outside the database introduces distributed consistency challenges: a record may exist while the file has not yet been uploaded, or the file may have been deleted while metadata remains. You need to design upload states, retries, cleanup, and idempotency.

If storing BLOBs in the database, use a type with an appropriate size limit, exclude the payload from list queries, and consider partitioning or a separate table for large data.

## 10. NULL, DEFAULT, and Domain Constraints

NULL indicates a missing or unknown value, and is not synonymous with 0, an empty string, or FALSE. Allowing NULL affects query logic, aggregations, and calculations.

Make explicit decisions on the following:

- Is the column required to have a value? If so, use NOT NULL.
- Is a default value genuinely a business value, or does it merely mask missing data from the application?
- Does NULL mean unknown, not applicable, or not yet provided? If those meanings differ, model them explicitly.
- Are CHECK, UNIQUE, or FOREIGN KEY constraints needed to protect the data domain?

Example:

```sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    weight_kg DECIMAL(10, 3),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    price DECIMAL(19, 2) NOT NULL CHECK (price >= 0)
);
```

`weight_kg` can be NULL if the weight is unknown; `is_active` defaults to TRUE if that is the business rule; `price` is required and non-negative. Do not set DEFAULT 0 for weight just to avoid NULL if 0 implies the product actually has zero mass.

NULL also affects indexes and joins. UNIQUE behavior with multiple NULLs varies across DBMSs and index types; verify your product's behavior. When joining with `=`, NULL does not match NULL under standard SQL logic.

## 11. How Data Types Affect Row Width and Page Density

Databases typically read and write by page or block. When rows are wide, fewer rows fit per page, the table requires more pages, and the buffer cache holds fewer records.

For example, consider a table with the following columns:

- `id BIGINT`.
- `status VARCHAR(20)`.
- `created_at TIMESTAMP`.
- `description TEXT`.
- `payload JSON`.

If most queries only need `id`, `status`, and `created_at`, frequently running `SELECT *` can cause the application to read and transfer `description` and `payload` unnecessarily. Splitting rarely accessed payloads into a detail table or using a two-step query can reduce the cost of list flows.

Row width affects:

- The number of rows that can fit on each page.
- Total page count of the table and indexes.
- Number of pages read for a table scan or range scan.
- Cache footprint and the probability of keeping hot pages resident.
- The amount of data written to the transaction log/WAL on insert or update.
- Network transfer cost and deserialization overhead in the application.

You cannot calculate exact row size merely by summing the declared widths of columns. There are also row headers, null bitmaps, alignment, offsets/slots, padding, variable-length overhead, compression, row versions, and out-of-row storage mechanisms. Use DBMS statistics tools to measure actual sizes.

## 12. How Data Types Affect Index Size

Indexes typically store keys and a row locator or covered columns. Wide keys reduce the number of entries per page, which can increase tree height, index storage size, and the number of pages read.

For example, if a table uses a string UUID as its primary key and multiple secondary indexes must carry that key as the row locator, secondary index size can be significantly larger than when using a 64-bit key. The exact details depend on how the DBMS organizes tables and secondary indexes.

For composite indexes, every added column makes each index entry wider. Adding columns merely to cover an infrequent query can increase INSERT/UPDATE costs across every transaction.

Choose consistent data types between JOIN columns and foreign keys. If one side uses BIGINT while the other uses VARCHAR, the DBMS may have to perform type conversion, impacting index access and cardinality estimates. Aligning types, lengths, and collations makes joins cleaner and more predictable.

## 13. Implicit Type Conversion and Index Usage

When two operands have different types, the DBMS may perform an implicit conversion. Where the conversion occurs can affect whether an index can be used.

For example, if `customer_id` is BIGINT but the application binds the parameter as a string, the DBMS may have to convert types. Exact behavior depends on the product and type precedence rules.

Prioritize the following:

- Bind parameters using the exact type matching the column.
- Use the same type for primary keys and foreign keys.
- Avoid wrapping indexed columns in CAST or functions when unnecessary.
- If you must search on a normalized expression, consider an expression index or generated/computed column.
- Inspect the actual execution plan to confirm seek/scan behavior and conversion warnings.

Example:

```sql
-- Column customer_id is BIGINT: pass a BIGINT parameter
SELECT order_id
FROM orders
WHERE customer_id = ?;

-- Avoid converting the column in the predicate unless necessary
SELECT order_id
FROM orders
WHERE CAST(customer_id AS VARCHAR(30)) = ?;
```

Not every CAST disables index usage; some DBMSs can optimize it or use an expression index. However, unnecessary conversions make query behavior unpredictable and can degrade cardinality estimates.

## 14. Example Schema Design by Value Domain

Suppose an e-commerce system needs to store customers, orders, and line items. An illustrative design for PostgreSQL:

```sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email VARCHAR(320) NOT NULL UNIQUE,
    phone VARCHAR(32),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES customers(customer_id),
    status VARCHAR(16) NOT NULL
        CHECK (status IN ('PENDING', 'PAID', 'CANCELLED')),
    currency_code CHAR(3) NOT NULL,
    total_amount NUMERIC(19, 2) NOT NULL
        CHECK (total_amount >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    line_number SMALLINT NOT NULL CHECK (line_number > 0),
    product_id BIGINT NOT NULL,
    quantity NUMERIC(12, 3) NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(19, 4) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, line_number)
);
```

Key design decisions:

- BIGINT identifier keys provide a large growth range and use the same type in foreign keys.
- Email is a string because it is not used in calculations; the 320-character limit should be confirmed against product policy.
- Phone is a string to preserve plus signs, country codes, and leading zeros.
- Creation timestamp uses TIMESTAMPTZ because it needs to represent an instant.
- Status uses a short string with a CHECK constraint to ensure data stays within the valid value set.
- Currency code is stored separately because monetary amounts require knowing the currency unit.
- Quantity and unit price use NUMERIC with business-appropriate scales.
- `line_number` uses SMALLINT only when the maximum number of lines per order is strictly bounded; otherwise, choose a wider type.

This is a guiding example, not a ready-made schema for every system. You must verify email length, line items per order, currency rules, identifier policies, and PostgreSQL version requirements.

## 15. Data Type Selection Process

1. **Describe the business domain.** Document min/max values, units, precision, format, and whether values can be missing.
2. **Identify operations.** Will the column be used in arithmetic, equality comparisons, range filtering, sorting, JOINs, or display only?
3. **Choose a semantically accurate type.** Use integers for counts; DECIMAL/NUMERIC or minor-unit integers by rule for money; appropriate time-zone-aware types for instants.
4. **Estimate growth.** Consider maximum record counts, data retention lifespan, multi-source ingestion, and ID limits.
5. **Account for row and index costs.** Evaluate column width, primary keys, row locators, composite indexes, and large payloads.
6. **Define constraints.** Use NOT NULL, CHECK, UNIQUE, and FOREIGN KEY to enforce the data domain.
7. **Verify DBMS compatibility.** Check physical width, precision, charset, collation, time zone, and type conversion behavior.
8. **Verify drivers and application code.** Bind parameters with the right types, preserve precision during serialization, and avoid unintended local time zone conversions.
9. **Measure with a representative workload.** Compare page counts, index sizes, logical/physical reads, CPU, throughput, and latency.
10. **Monitor production data.** Check distributions, values approaching limits, NULLs, string lengths, and growth over time.

## 16. Common Mistakes

- **Choosing an integer too small for current data.** It may hit the limit as the system grows and require a complex migration.
- **Using FLOAT for money.** Binary approximation errors can skew calculations and reconciliation.
- **Using numeric types for phone numbers or codes with leading zeros.** Formatting is lost and arithmetic has no meaning.
- **Storing local date-time as if it were a UTC instant.** This can cause time shifts when users are in different time zones or when DST rules change.
- **Using VARCHAR for everything.** String types do not protect value domains and can break arithmetic, constraints, or proper sorting.
- **Using CHAR for variable-length strings.** Padding and whitespace comparison rules can cause unexpected behavior.
- **Storing UUIDs as strings in every index.** This can make keys and indexes wider than necessary.
- **Putting all attributes into JSON.** Fields frequently used in JOINs, filters, or constraints may belong in relational columns.
- **Choosing precision/scale arbitrarily.** Intermediate calculations can overflow or round unexpectedly.
- **Mismatched types between FK and PK.** This can cause implicit conversions and reduce JOIN efficiency.
- **Optimizing individual bytes while ignoring migration cost.** A narrower type is not worth it if it soon requires altering a large table and its indexes.
- **Assuming declared width equals actual storage size.** Headers, alignment, NULLs, variable-length overhead, and storage engines change actual sizes.

## 17. Pre-Creation or Column-Change Checklist

- [ ] Valid value domain and boundary values are defined.
- [ ] Integer types are wide enough for projected growth.
- [ ] Money and exact decimals use appropriate precision/scale.
- [ ] Units of measurement and rounding rules are documented.
- [ ] Strings support Unicode and have appropriate lengths.
- [ ] Collations match business comparison rules.
- [ ] Date/time columns clearly distinguish DATE, local time, and timezone-aware instants.
- [ ] UUIDs or numeric keys are chosen based on ID generation, locality, and index size.
- [ ] Frequently queried JSON fields are evaluated for column extraction or proper indexing.
- [ ] Large payloads are retrieved selectively and have a storage strategy.
- [ ] NULL, DEFAULT, CHECK, UNIQUE, and FK accurately express data rules.
- [ ] PK, FK, and application parameter types are compatible.
- [ ] Row size, index size, page count, and cache/I/O impact have been measured.
- [ ] Migration cost and backward compatibility with existing data have been evaluated.

## Conclusion

Choosing data types according to their value domain protects correctness and prevents premature limits; choosing appropriately sized types reduces row width, index footprint, cache pressure, and I/O. Distinguish integers from exact decimals, approximate numbers, string identifiers, absolute instants, JSON, and binary payloads. At the same time, keep key types consistent, define NULL and collation semantics clearly, and control precision and time zones. Finally, verify physical sizes and execution plans on a representative workload to balance storage cost with scalability and maintainability.
