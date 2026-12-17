# Data Type Mapping, NULL, Dates/Times, and Precision Between Applications and Databases

> **Chapter:** Application Connections  
> **Scope:** DATABASE_FUNDAMENTALS — building foundations in database management systems, relational and non-relational models, table structures, keys, and integrity constraints; learners understand normalization, foundational SQL, transactions, concurrency control, indexing, and principles for selecting, connecting to, and operating data stores.

## 1. Why Does Data Type Mapping Matter?

An ordering application receives a monetary amount from the UI, converts it to a programming language data type, sends it through a database driver, stores it in a SQL column, and reads it back for display. If each layer interprets the value differently, data can become corrupted even when every SQL statement succeeds.

Common bugs:

- An amount of `19.99` is stored as a floating-point number and develops binary rounding errors during calculations.
- An identifier `9007199254740993` gets rounded when passing through a JavaScript `Number`.
- A birth date `2001-04-03` is converted to a UTC timestamp and then displayed as the previous day in another timezone.
- A field omitted from an API payload turns into SQL `NULL`, even though business logic intended to preserve the existing value.
- `NULL` values are compared using `=`, causing queries to return unexpected empty results.
- A microsecond-precision timestamp gets rounded or truncated to milliseconds in an application layer.
- A driver converts date/time types using the host machine's default timezone, causing data behavior to shift when deployed to another environment.

These issues surface at the boundaries between four layers:

1. **Business domain model:** what does the value mean? For example, a birth date, monetary amount, identifier, or event timestamp.
2. **Application data types:** `int`, `long`, `BigDecimal`, `Date`, `DateTime`, `Decimal`, `string`, `null`, or language-specific types.
3. **Driver/protocol:** how parameters are encoded, transmitted, and decoded between the application and the DBMS.
4. **SQL data types:** `INTEGER`, `BIGINT`, `NUMERIC`, `DATE`, `TIMESTAMP`, `TIMESTAMP WITH TIME ZONE`, `UUID`, `JSONB`, ...

**Proper mapping begins with data semantics, followed by choosing compatible types across the application, driver, and database.** Never select types solely because two names sound similar.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish between business domain types, application types, driver types, and SQL types.
2. Choose appropriate integers, exact decimals, floating-point numbers, strings, booleans, UUIDs, and JSON types.
3. Distinguish `NULL`, omitted fields, empty strings, and default values.
4. Explain SQL three-valued logic and the use of `IS NULL`, `COALESCE`, and `COUNT`.
5. Distinguish `DATE`, `TIME`, `TIMESTAMP`, and timestamps with time zones.
6. Handle timezones, UTC, and local wall-clock times across daylight saving time (DST) transitions.
7. Understand decimal precision and scale, timestamp precision, and rounding behavior.
8. Use parameter binding instead of SQL string concatenation.
9. Identify data type limitations in languages such as Java, JavaScript, Python, and .NET.
10. Design round-trip tests ensuring data preserves its meaning across writes and reads.

## 2. Four Type Layers That Must Align

Suppose an API receives an order payload:

```json
{
  "orderId": "9223372036854775000",
  "amount": "125000.50",
  "createdAt": "2026-12-15T08:30:45.123456+07:00",
  "deliveryDate": "2026-12-20",
  "note": null
}
```

A data contract must clarify:

- Is `orderId` a 64-bit identifier or an opaque string? Are arithmetic operations allowed on it?
- Is `amount` currency requiring exact calculation or an approximate measurement?
- Is `createdAt` a global instant in time or local wall-clock time?
- Is `deliveryDate` a calendar date without time or timezone?
- Does `note: null` mean the user explicitly cleared the note, or did the API just lack data?

Then map them:

| Meaning | Candidate application types | Candidate SQL types |
|---|---|---|
| Small count | `short` / `int16` | `SMALLINT` |
| Standard integer | `int` / `int32` | `INTEGER` |
| 64-bit ID | `long` / `int64` or string per contract | `BIGINT` |
| Money / exact decimal | `BigDecimal`, `Decimal`, decimal library | `NUMERIC(p,s)` / `DECIMAL(p,s)` |
| Approximate scientific measurement | `float`, `double` | `REAL`, `DOUBLE PRECISION` |
| True/false flag | `boolean` / `bool` | `BOOLEAN` |
| Unicode text | `String`, `string`, `str` | `TEXT`, `VARCHAR(n)` |
| Calendar date | `LocalDate`, `DateOnly`, `date` | `DATE` |
| Time of day | `LocalTime`, `TimeOnly` | `TIME` |
| Date-time without timezone | `LocalDateTime`, timezone-naive `DateTime` | `TIMESTAMP WITHOUT TIME ZONE` |
| Absolute instant | `Instant`, `OffsetDateTime`, `DateTimeOffset`, aware `datetime` | `TIMESTAMP WITH TIME ZONE` |
| UUID identifier | `UUID`, `Guid` | `UUID` or equivalent |
| JSON data | Strongly typed object/struct or JSON value | `JSON`, `JSONB` or equivalent |
| Binary data | byte array / buffer | `BYTEA`, `BLOB`, `VARBINARY` |

This table is a conceptual guide. Actual mapping depends on the DBMS, driver version, ORM framework, and connection configuration.

### 2.1. Do not equate type names across systems

For example, `long` in Java is a 64-bit signed integer, and `BIGINT` in PostgreSQL is also a 64-bit signed integer. Those two align cleanly.

However, `Number` in JavaScript is an IEEE-754 double and only represents integers accurately up to `2^53 - 1`. It cannot accurately hold the full range of SQL `BIGINT`.

Similarly, `Date` in JavaScript stores instants at millisecond resolution; it cannot preserve all six fractional second digits of a microsecond-precision PostgreSQL timestamp.

### 2.2. SQL types are part of the contract

Column types govern more than storage footprint. They also dictate:
- Value domain.
- Comparison rules.
- `NULL` handling.
- Precision/scale.
- How indexes operate.
- Casting and arithmetic rules.
- How drivers encode/decode values.

Changing a column type can constitute an API contract change, not merely an internal technical migration.

## 3. Integers: SMALLINT, INTEGER, and BIGINT

Integers suit quantities, counters, surrogate keys, and values without fractional parts.

In PostgreSQL:

| Type | Size | Signed range |
|---|---:|---:|
| `SMALLINT` | 2 bytes | -32,768 to 32,767 |
| `INTEGER` | 4 bytes | -2,147,483,648 to 2,147,483,647 |
| `BIGINT` | 8 bytes | -9,223,372,036,854,775,808 to 9,223,372,036,854,775,807 |

Example:

```sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    available_quantity INTEGER NOT NULL CHECK (available_quantity >= 0),
    reorder_level SMALLINT NOT NULL CHECK (reorder_level >= 0)
);
```

### 3.1. Choose types based on domain range

Do not pick `SMALLINT` just because current values are small. Estimate the maximum value that may arise over the system's lifetime.

Examples:
- Star ratings from 1 to 5 can use `SMALLINT` or `INTEGER` with a `CHECK`.
- Inventory quantities may require `INTEGER` or `BIGINT` depending on scale.
- Cumulative event counters can exceed `INTEGER` limits.
- Auto-generated IDs must account for growth rates and operational lifespan.

### 3.2. Overflow

If a value exceeds a type's range, the DBMS or application language may raise an error, wrap around in certain language arithmetic, or coerce types under specific rules. Never assume identical overflow behavior.

PostgreSQL example:

```sql
SELECT 2147483647::INTEGER + 1;
```

This operation throws an error because the result exceeds `INTEGER` range. In applications, validate bounds before computing or choose a sufficiently wide type.

### 3.3. BIGINT in JavaScript

JavaScript `Number` guarantees exact integer representation only within:

```js
Number.MAX_SAFE_INTEGER
// 9007199254740991
```

If a database returns a `BIGINT` larger than this limit, a driver may:
- Return a string.
- Return a `BigInt`.
- Return a `Number` and lose precision.
- Throw an error depending on configuration.

Read driver documentation and establish a consistent contract. `BigInt` cannot be passed directly to `JSON.stringify` by default in JavaScript; APIs often serialize large IDs as decimal strings to transmit JSON without losing digits.

## 4. Exact Decimals and Floating-Point Numbers

This is one of the most consequential decisions when storing money, exchange rates, taxes, fractional quantities, and measurements.

### 4.1. NUMERIC/DECIMAL

`NUMERIC(p,s)` or `DECIMAL(p,s)` represents decimal numbers with explicit precision and scale:
- `p`: total significant digits stored.
- `s`: digits after the decimal point.

Example:

```sql
CREATE TABLE invoices (
    invoice_id BIGINT PRIMARY KEY,
    subtotal NUMERIC(18, 2) NOT NULL,
    tax_rate NUMERIC(7, 5) NOT NULL,
    exchange_rate NUMERIC(18, 8)
);
```

`NUMERIC(18,2)` allows up to 18 total digits, with 2 digits after the decimal point. Exact range also depends on sign and how the DBMS defines precision.

### 4.2. REAL and DOUBLE PRECISION

Binary floating-point numbers store approximate values. Many decimal fractions have no finite binary representation.

Example:

```js
0.1 + 0.2 === 0.3
// false in JavaScript
```

This is not a JavaScript-specific quirk. It comes from IEEE-754 binary floating-point representation.

`REAL` and `DOUBLE PRECISION` suit:
- Scientific calculations.
- Measurements where approximation error is acceptable.
- Simulations.
- Approximate numerical algorithms.

They are generally unsuitable for storing money that requires exact reconciliation down to the smallest unit.

### 4.3. Money should not use float/double

Example to avoid:

```sql
CREATE TABLE payments (
    amount DOUBLE PRECISION NOT NULL
);
```

A usually more appropriate choice:

```sql
CREATE TABLE payments (
    amount NUMERIC(18, 2) NOT NULL CHECK (amount >= 0),
    currency_code CHAR(3) NOT NULL
);
```

Digit counts and scale must match the currency, tax regulations, and rounding rules. Not all currencies use two decimal places; some units have zero fractional digits or follow different rules.

### 4.4. Application types for decimals

| Language | Candidate types | Notes |
|---|---|---|
| Java | `BigDecimal` | Do not construct from `double` when exact decimals matter; prefer strings or exact constructors |
| C#/.NET | `decimal` | Finite range and scale; distinct from `double` |
| Python | `decimal.Decimal` | Use explicit context/rounding; do not construct from `float` if preserving exact decimal input |
| JavaScript | Decimal library or string | `Number` is binary floating point; never use for exact currency |

### 4.5. Java BigDecimal

Example:

```java
BigDecimal amount = new BigDecimal("19.99");
BigDecimal tax = amount.multiply(new BigDecimal("0.08"));
```

Avoid:

```java
BigDecimal amount = new BigDecimal(19.99);
```

Because the `double` literal is already an approximation before being passed into `BigDecimal`. Use decimal strings or appropriate APIs to preserve exact intended decimal values.

## 5. Precision, Scale, and Rounding

Precision and scale are part of the data contract. Applications must know what the database does when an input has more digits than the target column.

Example:

```sql
CREATE TABLE product_prices (
    price NUMERIC(10, 2) NOT NULL
);
```

If the application sends `12.3456`, the DBMS may round it to scale 2 according to `NUMERIC` rules; other DBMSs or types may raise an error or behave differently. Verify your exact product and version.

### 5.1. Define where rounding occurs

A pipeline might round in:
- The UI.
- The backend.
- A decimal library.
- The driver.
- The DBMS.
- An external payment gateway.

If multiple layers round independently, results can diverge. For instance, rounding before tax calculation versus after tax calculation can produce different final totals.

A business contract should specify:
- Input scale.
- Intermediate scale.
- Output scale.
- Rounding mode (half-up, half-even, floor, ceiling, ...).
- Timing of rounding.
- Handling of values exceeding precision.

### 5.2. Rounding example in PostgreSQL

```sql
SELECT
    round(12.345::NUMERIC, 2) AS rounded_value,
    trunc(12.345::NUMERIC, 2) AS truncated_value;
```

`round` and `trunc` serve different purposes. Never use `trunc` when business logic requires rounding; never assume every language's default rounding rule matches PostgreSQL.

### 5.3. Scale does not imply unit

`NUMERIC(18,2)` does not inherently know whether the unit is VND, USD, or EUR. Store currency codes or measurement units explicitly, and define scale per business rules. Never infer currency from a column named `amount`.

### 5.4. Avoid double rounding

Rounding each invoice line to two decimals and summing them can yield a different total than summing exact intermediate amounts and rounding once at the total. Business contracts must specify line-level vs. total-level rounding.

## 6. Booleans, Strings, and Binary Data

### 6.1. BOOLEAN

PostgreSQL offers `BOOLEAN` with three logical states when a column is nullable:
- `TRUE`
- `FALSE`
- `NULL` (unknown / not provided)

Example:

```sql
CREATE TABLE user_preferences (
    user_id BIGINT PRIMARY KEY,
    email_notifications BOOLEAN NOT NULL DEFAULT TRUE
);
```

If business logic only has on/off, `NOT NULL` avoids an unexpected third state. If `NULL` carries specific meaning such as "not yet chosen," model and document it explicitly.

### 6.2. TEXT, VARCHAR, and CHAR

- `TEXT`: variable-length string with no syntax-imposed length limit in PostgreSQL.
- `VARCHAR(n)`: variable-length string up to `n` characters in PostgreSQL.
- `CHAR(n)`: fixed-length type with blank-padding semantics.

Pick limits based on domain rules—such as country codes, currency codes, emails, or display names. Avoid `CHAR(n)` just because you want a "fixed-length column" if space padding/trailing spaces create friction.

DBMSs can differ on character vs. byte length measurement, collation, and string comparison. Unicode may have multiple representations for the same visible character; evaluate text normalization when comparing identifiers.

### 6.3. Binary data

PostgreSQL uses `BYTEA`; SQL Server has `VARBINARY`; MySQL has `BLOB` types. Applications usually map these to byte arrays or buffers.

Use binary types for:
- Hashes.
- Signatures.
- Encrypted payloads.
- Small payloads that must be stored inline.

Large files are typically better stored in object storage with the database storing metadata/references, depending on transactional and security needs.

### 6.4. UUID

PostgreSQL has a native `UUID` type:

```sql
CREATE TABLE api_requests (
    request_id UUID PRIMARY KEY,
    received_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Applications can map this to `UUID` in Java, `Guid` in .NET, or an appropriate UUID library in other languages. Over JSON, UUIDs are typically serialized as standard canonical strings.

## 7. JSON and Structured Data Types

PostgreSQL provides `JSON` and `JSONB`:
- `JSON` stores the exact text representation and validates syntax.
- `JSONB` stores a parsed binary format suited for querying and indexing JSON.

Example:

```sql
CREATE TABLE event_log (
    event_id UUID PRIMARY KEY,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL
);
```

### 7.1. JSON does not replace the relational model

Use JSON for variable-structure data or integration payloads. Fields requiring:
- Strong constraints.
- Frequent joins.
- Controlled indexing and querying.
- Uniqueness.
- Foreign key relationships.

should generally be modeled as explicit relational columns.

### 7.2. JSON null vs. SQL NULL

These are two distinct concepts:
- SQL `NULL`: the entire column has no SQL value.
- JSON `null`: a JSON value inside a JSON document.

Example:

```sql
INSERT INTO event_log (event_id, event_type, payload, occurred_at)
VALUES
(
    '11111111-1111-4111-8111-111111111111',
    'Example',
    '{"note": null}'::JSONB,
    CURRENT_TIMESTAMP
);
```

Here, `payload` is not SQL `NULL`; it is a JSON object whose `note` key holds JSON `null`.

When querying JSON, distinguish a missing key, a key present with JSON `null`, and a column that is SQL `NULL`. JSON operators and functions have DBMS-specific semantics.

## 8. NULL, Missing, and Empty: Three Distinct Concepts

An API may receive an object:

```json
{
  "displayName": "",
  "phone": null
}
```

Meanings:
- `displayName` is present and is an empty string.
- `phone` is present and has value `null`.
- If the `address` key is absent, that field is omitted (missing).

These three states must not be silently conflated into one.

### 8.1. SQL NULL

`NULL` indicates a missing/unknown/not-applicable value under relational semantics. It is not:
- Number `0`.
- Empty string `""`.
- Boolean `false`.
- String `"NULL"`.
- The column's default value.

### 8.2. Missing fields in APIs

A key absent from a request typically means:
- The client did not supply the field.
- Leave the field unchanged during a `PATCH`.
- Apply a default per contract.
- The client is sending an older schema version.

It does not inherently mean writing SQL `NULL`.

### 8.3. Empty values

Empty values are still values:
- Empty string.
- Number `0`.
- Boolean `false`.
- Empty list.
- Empty object.

If business logic treats an empty string as "absent," normalize explicitly at validation/application boundaries or enforce via appropriate constraints. Never rely on unstated SQL author assumptions.

### 8.4. Example mapping table for PATCH

| JSON state | Typical API meaning | Candidate database behavior |
|---|---|---|
| Key omitted | No change requested | Keep existing value |
| Key is `null` | Clear/nullify per contract | Write SQL `NULL` if column is nullable |
| Key is `""` | Empty string | Write empty string if valid |
| Key has value | Update to that value | Write validated value |
| Key is `0` or `false` | Valid value | Must not be confused with missing |

In `INSERT` operations, omitting a column allows the DBMS to apply `DEFAULT`; passing an explicit `NULL` usually bypasses `DEFAULT`. In `UPDATE`/`PATCH`, an omitted key usually preserves the existing value.

## 9. SQL Three-Valued Logic

SQL uses three-valued logic in predicates: `TRUE`, `FALSE`, and `UNKNOWN`. Comparisons involving `NULL` usually evaluate to `UNKNOWN`.

Example:

```sql
SELECT NULL = NULL;
-- Result: NULL/UNKNOWN, not TRUE.

SELECT NULL <> 5;
-- Result: NULL/UNKNOWN.
```

### 9.1. Use IS NULL and IS NOT NULL

Wrong:

```sql
SELECT *
FROM customers
WHERE phone = NULL;
```

Right:

```sql
SELECT *
FROM customers
WHERE phone IS NULL;
```

Similarly, use `IS NOT NULL` to find rows with non-null values.

### 9.2. NOT and UNKNOWN

If an expression evaluates to `UNKNOWN`, `NOT UNKNOWN` remains `UNKNOWN`. A `WHERE` clause only keeps rows where the condition evaluates to `TRUE`; rows evaluating to `FALSE` or `UNKNOWN` are filtered out.

Therefore, the condition:

```sql
WHERE NOT (discount_rate > 0)
```

does not match rows where `discount_rate IS NULL`. If `NULL` rows should be included, write that condition explicitly.

### 9.3. NULL in IN and NOT IN

`IN`/`NOT IN` can produce `UNKNOWN` when the list or subquery contains `NULL`. In particular, `NOT IN (subquery)` can return zero rows unexpectedly if the subquery yields even one `NULL`.

Example:

```sql
SELECT 10 NOT IN (20, NULL);
```

This evaluates to `UNKNOWN`, not `TRUE`.

When checking for non-existence, `NOT EXISTS` avoids `NOT IN`'s `NULL` trap:

```sql
SELECT c.customer_id
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM blocked_customers AS b
    WHERE b.customer_id = c.customer_id
);
```

### 9.4. COUNT and aggregates

- `COUNT(*)` counts rows.
- `COUNT(column)` counts non-NULL values in that column.
- `SUM`, `AVG`, `MIN`, `MAX` ignore `NULL` values in the input set.
- If no non-NULL values match, many aggregates return `NULL`.

Example:

```sql
SELECT
    COUNT(*) AS row_count,
    COUNT(phone) AS known_phone_count
FROM customers;
```

To display `0` instead of `NULL` when no data matches, use `COALESCE` where semantically accurate:

```sql
SELECT COALESCE(SUM(total_amount), 0)
FROM sales_orders
WHERE status = 'PAID';
```

### 9.5. UNIQUE and NULL

Uniqueness semantics for `NULL` vary by DBMS and configuration. In PostgreSQL by default, unique indexes/constraints allow multiple `NULL`s because `NULL` is not considered equal to `NULL`. PostgreSQL 15+ supports `NULLS NOT DISTINCT` to treat `NULL`s as non-distinct in uniqueness checks.

Do not assume every DBMS treats nullable unique columns identically.

## 10. DEFAULT, NOT NULL, and CHECK

Three common mechanisms for expressing data rules.

### 10.1. DEFAULT does not replace NOT NULL

```sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    display_name TEXT NOT NULL,
    marketing_opt_in BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

- If `INSERT` omits `marketing_opt_in`, the DBMS applies `DEFAULT FALSE`.
- If `INSERT` explicitly passes `NULL`, the `NOT NULL` constraint rejects it.
- If a column is nullable and `INSERT` passes `NULL`, `DEFAULT` is normally not applied.

### 10.2. CHECK with NULL

In SQL, `CHECK` rejects expressions evaluating to `FALSE`; an expression evaluating to `UNKNOWN` due to `NULL` is considered not to violate the constraint. Thus:

```sql
CREATE TABLE products (
    price NUMERIC(12, 2) CHECK (price >= 0)
);
```

does not forbid `price` from being `NULL`. If price is mandatory, also declare `NOT NULL`.

```sql
CREATE TABLE products (
    price NUMERIC(12, 2) NOT NULL CHECK (price >= 0)
);
```

### 10.3. Do not abuse sentinel values

Do not replace `NULL` with:
- `0` for an unknown price.
- `1900-01-01` for an absent date.
- `-1` for a missing ID.
- `"N/A"` strings in date/numeric columns.

Sentinel values mix valid data with missing states, corrupting aggregates, filters, and constraints. When distinguishing "unknown," "not applicable," or "deleted," model it with `NULL`, explicit status columns, or related tables per business rules.

## 11. DATE, TIME, and TIMESTAMP

Dates and times are one of the easiest type groups to map incorrectly.

| Meaning | PostgreSQL type | Example |
|---|---|---|
| Calendar date | `DATE` | `2026-12-20` |
| Time of day | `TIME` | `09:30:00` |
| Date-time without timezone | `TIMESTAMP WITHOUT TIME ZONE` | `2026-12-20 09:30:00` |
| Global instant in time | `TIMESTAMP WITH TIME ZONE` / `TIMESTAMPTZ` | `2026-12-20T02:30:00Z` |

### 11.1. DATE is a calendar date, not an instant

Birth dates, holidays, estimated delivery dates, or contract effective dates are usually calendar dates. They do not inherently map to a single global instant.

Store birth dates as `DATE`:

```sql
CREATE TABLE people (
    person_id BIGINT PRIMARY KEY,
    birth_date DATE NOT NULL
);
```

Never convert a birth date to midnight UTC and shift it into a user's local timezone; doing so can shift the calendar date by a day.

### 11.2. TIME is time of day

`TIME` represents `09:30` without a date, such as daily store opening hours.

Recurring local schedules may require storing an IANA timezone name and recurrence rules alongside `TIME`. `TIME` alone cannot identify an instant without a date and timezone.

### 11.3. TIMESTAMP WITHOUT TIME ZONE

This represents a wall-clock date and time with no timezone attached. It fits cases where the meaning is genuinely "09:00 local calendar time" and the timezone is managed separately or conversion to an instant is unnecessary.

Avoid using this type for global events like completed payments, incoming server requests, or distributed logs when comparing instants across timezones is required.

### 11.4. TIMESTAMP WITH TIME ZONE (TIMESTAMPTZ)

In PostgreSQL, `TIMESTAMPTZ` stores an instant. When an input includes an offset/timezone, the DBMS converts it to an instant; when displayed, it formats it according to the session timezone. PostgreSQL does not store the original timezone name sent by the client.

For example, these two literals represent the same instant:

```sql
SELECT
    TIMESTAMPTZ '2026-12-15 08:00:00+07'
    =
    TIMESTAMPTZ '2026-12-15 01:00:00+00' AS same_instant;
```

The result is `TRUE`.

If you need to know which regional timezone a user selected—such as `Asia/Ho_Chi_Minh` or `America/New_York`—store that timezone string separately alongside the instant when business logic requires retaining the user's zone choice.

## 12. Timezones, UTC, and Daylight Saving Time (DST)

### 12.1. Offsets differ from regional timezones

An offset like `+07:00` is a difference from UTC at a given moment. A regional timezone like `Asia/Ho_Chi_Minh` is a set of geographic, historical, and political rules.

A region can change its offset over time. Therefore, never replace a regional timezone name with a fixed offset across scheduling workflows.

### 12.2. Store instants and display local times

For event timestamps:
1. Accept timestamps with offsets or convert using a known timezone.
2. Store the instant using an appropriate type like `TIMESTAMPTZ`.
3. On display, format the instant into the viewer's timezone.
4. Do not strip offsets before storing if the offset is required to identify the instant.

PostgreSQL example:

```sql
SET TIME ZONE 'UTC';

SELECT CURRENT_TIMESTAMP;

SET TIME ZONE 'Asia/Ho_Chi_Minh';

SELECT CURRENT_TIMESTAMP;
```

The exact same instant formats differently depending on the session timezone.

### 12.3. DST creates nonexistent or ambiguous local times

In some regions, clocks spring forward or fall back seasonally:
- When jumping to DST, a local wall-clock interval does not exist.
- When returning to standard time, a local wall-clock interval occurs twice.

For instance, an appointment at "01:30 on a DST transition day" can be ambiguous without an offset or disambiguation rule. Applications must define a policy:
- Reject nonexistent local times.
- Shift forward to the next valid time.
- Select the earlier or later offset for repeated times.
- Prompt the user to clarify explicitly.

### 12.4. One-time events vs. recurring schedules

Distinguish:
- **One-time event:** a meeting starting at a specific instant; store the instant.
- **Recurring local schedule:** a store opening at 09:00 daily in a region; store local time + regional timezone + recurrence rule.
- **Calendar date:** a holiday or birth date; store `DATE`.

If you store only UTC for a recurring local schedule, when DST shifts, the displayed local wall-clock time will drift away from business intent.

## 13. Mapping Dates and Times to Application Types

Date/time types across programming languages are not strictly equivalent.

| Language | Calendar date | Local date-time | Instant / offset-aware |
|---|---|---|---|
| Java | `LocalDate` | `LocalDateTime` | `Instant`, `OffsetDateTime`, `ZonedDateTime` |
| JavaScript | Date-only string or date library | No dedicated native type | `Date` represents epoch milliseconds; libraries support zones |
| Python | `datetime.date` | Naive `datetime.datetime` | Aware `datetime.datetime` with `tzinfo` |
| C#/.NET | `DateOnly` | `DateTime` with explicit `Kind`/semantics | `DateTimeOffset` |

### 13.1. Java

With modern JDBC, common mappings include:
- SQL `DATE` ↔ `LocalDate`.
- SQL `TIME` ↔ `LocalTime`.
- SQL timezone-naive `TIMESTAMP` ↔ `LocalDateTime`.
- PostgreSQL `TIMESTAMPTZ` ↔ `OffsetDateTime` per PgJDBC support.

`Instant` fits representing a UTC point in time in application logic; binding/reading through the driver must follow driver APIs and versions.

### 13.2. JavaScript

`Date` represents an instant in epoch milliseconds. It does not retain an original regional timezone and does not preserve microsecond or nanosecond precision.

For date-only values, avoid arbitrarily parsing/formatting into `Date` and rendering in local timezones. Keep ISO date strings `YYYY-MM-DD` or use a dedicated date-only library/type.

For microsecond timestamps, `Date` drops sub-millisecond digits. If full precision is needed, use timestamp strings, high-precision libraries, or split epoch/fractional structures per contract.

### 13.3. Python

Python distinguishes:
- `date`: calendar date.
- naive `datetime`: no timezone attached.
- aware `datetime`: carries timezone/offset info.

Never mix naive and aware datetimes in comparisons or serialization. PostgreSQL drivers have distinct mappings for `timestamp` and `timestamptz`; verify object tzinfo and driver configuration.

### 13.4. .NET

`DateOnly` represents a calendar date; `TimeOnly` represents a time of day. `DateTimeOffset` fits instants with offsets. `DateTime` has a `Kind` property, though `Unspecified` does not inherently declare whether it is UTC or local time.

Set strict conventions in your domain layer and check database provider mappings.

## 14. Date and Time Precision

Temporal precision can differ across databases, drivers, languages, and wire/serialization formats.

Examples:
- PostgreSQL `timestamp` supports microsecond precision.
- Java `Instant` has nanosecond precision.
- JavaScript `Date` has millisecond precision.
- Other drivers/DBMSs may have different precision or scale.

### 14.1. Precision loss example

Database stores:

```text
2026-12-15 08:30:45.123456+00
```

JavaScript `Date` may retain only:

```text
2026-12-15T08:30:45.123Z
```

The `.000456` seconds portion is lost during conversion to milliseconds. Writing that value back alters the stored database timestamp.

### 14.2. Choose precision based on domain needs

- Standard event logs may not need nanoseconds.
- Audited transactions needing ordering may require higher precision, though timestamps alone do not replace sequences/versions.
- Telemetry from hardware devices may require microseconds or nanoseconds.
- User-facing displays may show only seconds or minutes, yet source data should not be rounded if reconciliation requires full precision.

### 14.3. Timestamps do not guarantee strict ordering

Two events can share identical timestamps due to finite precision; server clocks can drift; distributed systems can receive events out of order. When strict deterministic ordering is needed, pair timestamps with sequences, event offsets, versions, or monotonically ordered IDs.

## 15. Parameter Binding and Type Conversion via Drivers

Never concatenate user values directly into SQL strings. Use prepared statements/parameterized queries so the driver transmits values with proper types.

### 15.1. JDBC

```java
String sql = "INSERT INTO invoices (invoice_id, amount, due_date) VALUES (?, ?, ?)";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setLong(1, invoiceId);
    ps.setBigDecimal(2, amount);
    ps.setObject(3, dueDate); // LocalDate
    ps.executeUpdate();
}
```

`setBigDecimal` preserves decimal types; `setObject` supports modern date/time types depending on the driver. Avoid converting `amount` to `double` before binding.

### 15.2. JavaScript with a PostgreSQL driver

```js
const result = await client.query(
  "INSERT INTO payments (payment_id, amount, paid_at) VALUES ($1, $2, $3) RETURNING payment_id",
  [paymentId, amountDecimalString, paidAtIso]
);
```

This example uses parameter placeholders `$1`, `$2`, `$3`. Verify and configure how the driver handles `BIGINT`, `NUMERIC`, `TIMESTAMPTZ`, and return types; never assume all values map losslessly to JavaScript `Number` or `Date`.

### 15.3. Python with DB-API

```python
cursor.execute(
    "INSERT INTO invoices (invoice_id, amount, due_date) VALUES (%s, %s, %s)",
    (invoice_id, amount_decimal, due_date)
)
```

Exact placeholders depend on the DB-API driver. Never replace `%s` with string concatenation; pass parameters separately in a tuple so the driver encodes values safely.

### 15.4. Parameters cannot replace arbitrary table/column names

Parameter binding is for values, not SQL identifiers. When dynamic columns or sort directions are needed, use an allowlist and DBMS/driver identifier quoting. Never concatenate raw column names from untrusted inputs.

## 16. ORMs and Entity Mapping

ORMs map SQL columns to object properties. They reduce boilerplate, yet they do not eliminate data type mismatches.

Inspect:
- Actual SQL column types in the schema.
- Property types on the entity.
- Nullable/reference types and optionals.
- Precision/scale.
- Custom converters/types.
- Timezone handling.
- Whether lazy/eager loading alters semantics.
- Whether ORM-generated schema migrations produce the intended SQL types.

### 16.1. Nullable properties

If a `phone` column is nullable, the entity must be able to represent the absence of a value. A non-nullable property may cause the ORM to:
- Assign a default value.
- Fail materialization.
- Convert `NULL` unexpectedly.
- Overwrite values on updates.

Never substitute `0`, `false`, or `""` for `NULL` when business logic distinguishes them.

### 16.2. Date-time converters

A converter may automatically shift local time to UTC or vice versa. If the database uses `TIMESTAMPTZ` and the driver already handles instants properly, an extra converter can apply the conversion twice.

Define clearly which layer owns:
- Receiving the timezone.
- Normalizing to an instant.
- SQL parameter binding.
- Reading results.
- Converting to display timezone.

No single converter rule applies universally to all timestamp types.

### 16.3. Schema migrations

When altering `INTEGER` to `BIGINT`, `NUMERIC(12,2)` to `NUMERIC(18,4)`, or `TIMESTAMP` to `TIMESTAMPTZ`, evaluate:
- Can existing data convert losslessly?
- Do ORM models and API contracts stay compatible?
- Are indexes, constraints, defaults, and views impacted?
- Are dual-read/dual-write or multi-step rollouts needed?
- Can older application versions still read the new column type?

## 17. Designing Schemas to Preserve Data Semantics

Example `orders` table:

```sql
CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    amount NUMERIC(18, 2) NOT NULL CHECK (amount >= 0),
    currency_code CHAR(3) NOT NULL,
    order_date DATE NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    customer_note TEXT,
    is_gift BOOLEAN NOT NULL DEFAULT FALSE
);
```

Explanation:
- `order_id`: 64-bit integer used as the ID.
- `amount`: exact decimal, not float.
- `currency_code`: currency unit stored explicitly.
- `order_date`: business date, not an instant.
- `created_at`: instant when the order was created.
- `customer_note`: nullable if a note may be absent.
- `is_gift`: required boolean, defaulting to `false`.

### 17.1. Never overload one column with two meanings

Avoid an `event_time` column that sometimes stores a calendar date and sometimes stores a timestamp, or a `price` column that sometimes stores currency and sometimes stores a percentage. Each column must have one consistent meaning and type.

### 17.2. Distinguish creation instant from business date

An order might be placed at 23:30 on Dec 15 in Vietnam while the store's accounting date is Dec 16 due to cutoff rules. Store `created_at` and `order_date` separately when they represent distinct concepts.

### 17.3. Nullability must carry clear semantics

A nullable column is not just a convenience for missing data. Clarify whether `NULL` means:
- Unknown?
- Not applicable?
- Not yet entered?
- Deleted?
- Not yet calculated?

If multiple distinct missing states matter, add a status/reason column or related table rather than overloading `NULL`.

## 18. Round-Trip and Boundary Value Testing

**Round-trip testing** verifies that a value flowing from the application into the database and back retains its exact semantics and precision per contract.

### 18.1. Numeric tests

- Min and max bounds of integer types.
- Values immediately below and above `2^53` in JavaScript.
- Decimals with many digits before and after the decimal point.
- Negative values if permitted by business rules.
- Values exceeding precision/scale.
- Rounding mode accuracy.
- Summing multiple lines accurately.

### 18.2. NULL and missing tests

- Omitted key.
- Explicit `null` key.
- Empty string.
- Number `0`.
- Boolean `false`.
- `INSERT` omitting column to verify `DEFAULT`.
- `INSERT` with explicit `NULL`.
- `UPDATE` preserving existing value when key is omitted.
- `UPDATE` clearing value when key is `null` per contract.

### 18.3. Date and time tests

- Month-end dates and leap years.
- Timestamps with `+07:00`, `+00:00`, `-05:00` offsets.
- Equivalent instants expressed with two different offsets.
- Calendar dates remaining unchanged across timezone shifts.
- Local times in DST regions.
- Ambiguous or nonexistent times during DST transitions.
- Microsecond precision across the driver.
- Reading and writing from machines with different OS timezones.

### 18.4. Multi-layer testing

Test end-to-end across:
1. API serializer/deserializer.
2. Validation/domain model.
3. Driver and prepared statements.
4. Actual DBMS.
5. ORM mappings if used.
6. JSON response after reading back.

Unit-testing conversion helpers in isolation is insufficient if the driver or DBMS applies different casts or rounding.

### 18.5. PostgreSQL verification example

```sql
CREATE TEMP TABLE mapping_test (
    exact_amount NUMERIC(18, 6),
    event_at TIMESTAMPTZ,
    local_date DATE,
    optional_note TEXT
);

INSERT INTO mapping_test
VALUES (
    123456789.123456,
    TIMESTAMPTZ '2026-12-15 08:30:45.123456+07',
    DATE '2026-12-20',
    NULL
);

SELECT
    exact_amount,
    event_at,
    local_date,
    optional_note IS NULL AS note_is_null
FROM mapping_test;
```

This test confirms the DBMS preserves values according to declared column types. Pair it with full end-to-end round-trip tests through your actual driver and application types.

## 19. Common Mistakes

**"INTEGER has the same size in every language."** False. `int` sizes and ranges vary by language; verify exact types like `int32`/`int64` against SQL ranges.

**"JavaScript Number can hold any BIGINT."** False. Integers above `Number.MAX_SAFE_INTEGER` lose precision. Use `BigInt` or strings with explicit driver settings.

**"Money can be stored in DOUBLE because errors are tiny."** Errors accumulate and break financial reconciliation. Use exact decimals and agreed rounding rules.

**"NUMERIC(18,2) knows it represents VND."** False. The type only defines digit counts; currency/unit must be stored or defined by another contract.

**"NULL equals an empty string."** False. SQL `NULL` represents missing/unknown semantics; an empty string is a text value.

**"Omitting a field in PATCH means deleting it."** Not necessarily. Missing usually means unchanged; `null` can mean clearing if defined by the contract.

**"DEFAULT replaces all NULLs."** False. `DEFAULT` normally applies when a column is omitted or `DEFAULT` is specified; explicit `NULL` remains `NULL` and can violate `NOT NULL`.

**"NULL = NULL evaluates to TRUE."** False. The comparison evaluates to `UNKNOWN`; use `IS NULL` or `IS NOT NULL`.

**"COUNT(column) and COUNT(*) are identical."** False. `COUNT(column)` skips `NULL`; `COUNT(*)` counts rows.

**"DATE is a timestamp at 00:00 UTC."** False. `DATE` is a calendar date with no time of day or timezone.

**"TIMESTAMP WITHOUT TIME ZONE knows the server's timezone."** False. It stores timezone-naive wall-clock date-times; conversion conventions belong to the application/contract.

**"TIMESTAMPTZ stores the original timezone."** In PostgreSQL, it stores an instant; output formats according to session timezone without retaining the input zone name.

**"Offset +07 and timezone Asia/Ho_Chi_Minh are the same concept."** False. An offset is a point-in-time difference; a regional timezone is a geographical/historical rule set.

**"More timestamp digits guarantee strict ordering."** False. Finite precision, clock skew, and concurrent events can still yield identical timestamps. Use sequences/versions for strict ordering.

**"Drivers just pass bytes without affecting types."** False. Drivers govern encoding/decoding and may coerce types, drop precision, or alter return types based on configuration.

**"ORMs handle all type differences automatically."** False. Nullability, decimals, timezones, and precision mappings still require deliberate design and testing.

**"Prepared statements are only for preventing SQL injection."** They also let drivers transmit typed parameters and separate data from SQL syntax; dynamic identifiers still require allowlists/quoting.

## 20. Data Type Selection and Mapping Process

When adding a new field, follow these steps:

1. **Define semantics:** is this a count, currency, ratio, calendar date, instant, local time, or text?
2. **Determine value range:** min/max, digits, scale, length, negative allowed or not.
3. **Determine absence semantics:** can the field be missing, `NULL`, empty, or always required?
4. **Choose SQL type:** select the type matching semantics and constraints protecting the domain.
5. **Choose application type:** ensure sufficient range/precision and accurate nullability representation.
6. **Verify the driver:** inspect return types, parameter binding, timezone handling, and precision.
7. **Define serialization:** how does JSON/API represent big integers, decimals, dates, and timestamps?
8. **Specify rounding/timezone rules:** pinpoint where normalization happens and conversion rules.
9. **Write round-trip tests:** cover boundaries, `NULL`, missing, offsets, and precision.
10. **Deploy compatible migrations:** account for older running app versions, backfills, constraints, and rollouts.
11. **Monitor production:** track cast errors, overflows, invalid datetimes, truncations, and data anomalies.

### 20.1. Example type decisions

| Field | Business question | Usually suitable choice |
|---|---|---|
| `birth_date` | Just a birth calendar date? | SQL `DATE` + `LocalDate`/`DateOnly` |
| `created_at` | Event timestamp? | `TIMESTAMPTZ` + `Instant`/aware `datetime` |
| `opening_time` | Local opening hour? | `TIME` + regional timezone stored separately |
| `amount` | Currency requiring reconciliation? | `NUMERIC` + `BigDecimal`/`Decimal` |
| `temperature` | Approximate sensor reading acceptable? | `REAL`/`DOUBLE` + `float`/`double` |
| `external_id` | ID might exceed `2^53`? | `BIGINT` with `BigInt`/string-safe mapping or `UUID` |
| `optional_note` | May be absent? | Nullable `TEXT` + explicit optional/null semantics |
| `payload` | Event-dependent structure? | `JSONB`/`JSON` with versioning/schema |

## 21. Pre-Release Mapping Checklist

- [ ] Business meaning of every column is clear.
- [ ] SQL types have sufficient value domains.
- [ ] Application types do not overflow or lose precision.
- [ ] Currency and exact ratios use decimals rather than floats where needed.
- [ ] Precision and scale are defined in one authoritative place.
- [ ] Rounding modes and timing are agreed upon.
- [ ] `NULL`, missing, empty, default, and zero are distinguished.
- [ ] `NOT NULL`, `DEFAULT`, and `CHECK` reflect business rules accurately.
- [ ] `DATE`, local datetime, and instant are never mixed up.
- [ ] Timezone/UTC and DST handling follow explicit contracts.
- [ ] Timestamp precision is preserved across the driver.
- [ ] `BIGINT` in JavaScript is not cast into precision-losing `Number`.
- [ ] Parameter binding is used for all input values.
- [ ] ORM converters do not double-convert timezones or decimals.
- [ ] JSON `null` is distinguished from SQL `NULL` and missing keys.
- [ ] Round-trip tests pass through the real driver and real DBMS.
- [ ] Migrations stay compatible with concurrently running app versions.
- [ ] Logs/metrics detect overflows, cast errors, and invalid dates.

## 22. Practice Exercises

### Exercise 1. Choosing integer types

A table stores cumulative view counts that can exceed 3 billion. Which PostgreSQL type should you consider?

*Answer:* `BIGINT`, because `INTEGER` maxes out around 2.147 billion on the positive side.

### Exercise 2. JavaScript and BIGINT

A database returns ID `9007199254740993`. Why should you avoid converting it to `Number` by default?

*Answer:* It exceeds `Number.MAX_SAFE_INTEGER`; JavaScript `Number` cannot represent every integer in the `BIGINT` range accurately. Use `BigInt` or strings per your driver/API contract.

### Exercise 3. Money and floating point

An invoice contains many line items of `0.1`. Why can `DOUBLE PRECISION` cause discrepancies when summing?

*Answer:* `0.1` has no finite binary representation; floating-point arithmetic is approximate. Use `NUMERIC`/`DECIMAL` and explicit rounding rules for money.

### Exercise 4. Precision and scale

Explain `NUMERIC(12, 2)`.

*Answer:* At most 12 total digits, with 2 digits after the decimal point; exact bounds also depend on sign and DBMS semantics.

### Exercise 5. Rounding vs. truncation

The value `12.349` needs 2 decimal places. Contrast `round` and `trunc`.

*Answer:* Rounding applies rounding rules to yield `12.35` in this example; `trunc` drops excess digits to yield `12.34`. Rounding rules must follow business logic.

### Exercise 6. Missing vs. NULL

A `PATCH` request omits the `phone` key. Should SQL `NULL` be written?

*Answer:* Not by default. Missing typically means unchanged; explicit `null` can mean clear/delete if the API contract defines it that way.

### Exercise 7. NULL comparison

Why does `WHERE phone = NULL` fail to find rows where `phone` is `NULL`?

*Answer:* Comparisons with `NULL` return `UNKNOWN`; use `WHERE phone IS NULL`.

### Exercise 8. COUNT

A table has 100 rows, 30 with `phone` set to `NULL`. What are `COUNT(*)` and `COUNT(phone)`?

*Answer:* `COUNT(*) = 100`; `COUNT(phone) = 70`.

### Exercise 9. DEFAULT

Column `marketing_opt_in BOOLEAN NOT NULL DEFAULT FALSE`. Contrast an `INSERT` omitting the column versus passing explicit `NULL`.

*Answer:* Omitting the column uses default `FALSE`; explicit `NULL` violates `NOT NULL`.

### Exercise 10. DATE vs. TIMESTAMPTZ

Which type should store a customer's birth date?

*Answer:* `DATE`, because a birth date is a calendar date, not a global instant.

### Exercise 11. Instant vs. local time

Completed payment timestamps must be compared across geographic regions. Which type should be used?

*Answer:* Store an instant using `TIMESTAMPTZ` or equivalent, normalize to UTC at application boundaries, and display in the user's timezone.

### Exercise 12. Original timezone

PostgreSQL inserts `2026-12-15 08:00+07` into `TIMESTAMPTZ`. Does it store the original timezone name?

*Answer:* No. It stores an instant; output depends on the session timezone. If the original zone is needed, store the zone name like `Asia/Ho_Chi_Minh` separately.

### Exercise 13. DST

A recurring meeting occurs at 01:30 daily in a DST-observing region. Why is storing only UTC insufficient to preserve the "01:30 local" intent?

*Answer:* The regional offset can shift seasonally; store local time, regional timezone, and recurrence rules to compute each day's instant.

### Exercise 14. Timestamp precision

PostgreSQL stores microsecond timestamps, but JavaScript `Date` only has milliseconds. What happens when reading and writing back?

*Answer:* Sub-millisecond microsecond digits are lost; use strings or high-precision types along with round-trip tests.

### Exercise 15. JSON null vs. SQL NULL

If `payload` contains `{"note": null}`, is the `payload` column SQL `NULL`?

*Answer:* No. It is a JSON object whose `note` key holds JSON `null`; the column itself contains a non-null JSON document.

### Exercise 16. Parameter binding

Why bind `amount` with `BigDecimal`/`Decimal` instead of concatenating into SQL strings?

*Answer:* The driver transmits typed values, prevents formatting/locale errors, and mitigates SQL injection; decimals preserve accuracy far better than floats.

### Exercise 17. ORM converters

The database stores instants in `TIMESTAMPTZ` and the driver returns aware types. An ORM converter assumes values are local and shifts them to UTC. What is the risk?

*Answer:* Double timezone conversion, shifting the instant incorrectly. Assign normalization responsibility to a single layer and test against the real provider.

### Exercise 18. Schema design

An order needs `amount`, `currency`, `order_date`, `created_at`, and `note`. Propose PostgreSQL types.

*Answer:* `amount NUMERIC(p,s) NOT NULL`, `currency_code CHAR(3) NOT NULL`, `order_date DATE NOT NULL`, `created_at TIMESTAMPTZ NOT NULL`, `note TEXT NULL`; select `p`/`s` and constraints per business rules.

### Exercise 19. Unique and NULL

Does a default PostgreSQL unique constraint on a nullable column allow multiple `NULL` rows?

*Answer:* Yes, under default semantics. PostgreSQL 15+ adds `NULLS NOT DISTINCT` if `NULL` values should be treated as non-distinct for uniqueness.

### Exercise 20. Round-trip tests

List at least five test cases needed for date/time and numeric mapping.

*Answer:* Multi-digit decimals, boundary integers, `BIGINT` above `2^53`, microsecond timestamps, identical instants with different offsets, date-only values across timezones, ambiguous/nonexistent DST times, `NULL`/missing/default cases, and JSON `null`.

## 23. Key Takeaways

- **Choose types by business semantics**, not just matching type names across languages and DBMSs.
- **SMALLINT/INTEGER/BIGINT** have distinct domains; guard against overflow and JavaScript 64-bit mapping issues.
- **NUMERIC/DECIMAL** suit exact decimal data; **REAL/DOUBLE** are approximations and usually unsuitable for financial reconciliation.
- **Precision, scale, and rounding** must align across application, driver, and DBMS; avoid unintended double rounding and truncation.
- **NULL differs from missing, empty, zero, and false**. SQL uses three-valued logic; always use `IS NULL`, never `= NULL`.
- **DEFAULT only applies when a column is omitted or DEFAULT is specified**; explicit `NULL` does not become default.
- **DATE is a calendar date; TIME is time of day; TIMESTAMP WITHOUT TIME ZONE is wall-clock date-time; TIMESTAMPTZ is an instant** under PostgreSQL semantics.
- **Regional timezones differ from fixed offsets**; store regional zone names separately when preserving local DST schedules.
- **Drivers and ORMs can drop precision or convert timezones**; test actual mappings rather than relying on property names.
- **Parameter binding** separates values from SQL syntax and passes typed data safely; dynamic identifiers require separate allowlists.
- **Round-trip tests** must exercise serializer, application types, driver, and DBMS across boundary values, `NULL`, timezones, and precision.

Sound data type mapping guarantees a value keeps its exact meaning from the API to the database and back to the application. Define ranges, absence semantics, timezones, and precision clearly before picking types, then test end-to-end with the exact driver and DBMS running in production.
