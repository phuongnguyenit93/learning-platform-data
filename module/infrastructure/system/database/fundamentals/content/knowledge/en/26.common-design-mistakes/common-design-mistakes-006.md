# Storing Numbers, Dates/Times, or Categorical Values Using Unsuitable Types

A sales system stores product prices as `FLOAT`, phone numbers as `BIGINT`, birth dates as `VARCHAR` strings, and order statuses as free-form text. Initially, the application works. After some time, however, order totals show small rounding errors, phone numbers lose leading zeros, date queries require string parsing, and status reports contain groups such as `paid`, `Paid`, `PAID`, and `payed`.

This is a common data design mistake: **choosing data types based on display appearance rather than the meaning and usage of the value**. Data types determine valid domains, precision, operations, comparison rules, storage, indexing, and consistency enforcement.

This lesson belongs to the **Common Design Mistakes** chapter of the **DATABASE_FUNDAMENTALS** module, connecting knowledge of tables, data types, keys, constraints, SQL, indexing, and DBMS operations. Technical examples use PostgreSQL; exact type names and behaviors may differ across DBMSs.

## 1. Learning Objectives

After this lesson, learners can:

1. Choose integers, exact decimals, or floating-point numbers according to data meaning.
2. Distinguish arithmetic numbers from identifiers, phone numbers, and postal codes.
3. Choose currency types, precision, and scale to avoid rounding errors or overflow.
4. Distinguish `DATE`, `TIME`, `TIMESTAMP`, and `TIMESTAMPTZ`.
5. Store points in time, time zones, and durations with accurate semantics.
6. Choose between `ENUM`, `CHECK`, and lookup tables with foreign keys.
7. Handle `NULL`, default values, and sentinel values consistently.
8. Identify implicit casts and expressions that can prevent queries from using indexes.
9. Plan migrations for columns with wrong data types without losing data.

## 2. Principles for Choosing Data Types

Before declaring a column, answer four questions:

- **Meaning:** does this value represent a quantity, measurement, money, point in time, duration, or categorical code?
- **Value domain:** what are the minimum/maximum values? Are negatives, fractional parts, or unknown values allowed?
- **Precision:** are exact decimal digits required, or is approximate precision acceptable?
- **Usage:** will it be added/subtracted, compared, sorted, range-filtered, joined, used in time arithmetic, or governed by business rules?

A value that looks numeric is not necessarily a number for computation. Phone numbers, postal codes, product codes, and account numbers are usually **identifier strings**: they are not added together and may contain leading zeros, plus signs, or separator characters.

### 2.1. Quick Type-Selection Map

| Meaning | Typically Suitable Type | Notes |
|---|---|---|
| Small quantities, row counts | `INTEGER` | Choose a sufficiently wide range |
| Counters or IDs that can grow very large | `BIGINT` | Check bounds and increment strategy |
| Decimal values requiring exactness | `NUMERIC(p,s)` / `DECIMAL(p,s)` | Pick precision and scale per business rules |
| Scientific measurements, approximate sensors | `REAL` / `DOUBLE PRECISION` | Floating-point approximation acceptable |
| Currency | `NUMERIC` or integer minor units | Store currency code and rounding rules |
| Calendar date | `DATE` | Does not carry a time of day |
| Instant on the timeline | `TIMESTAMPTZ` | Stores an instant; formatted per session time zone |
| Local time of day | `TIME` or `TIMETZ` depending on semantics | Does not replace an absolute point in time |
| Duration | `INTERVAL` or integer time units | Distinguish elapsed duration from calendar intervals |
| Fixed, rarely changing status | `ENUM` or `CHECK` | Suited for stable value sets |
| Admin-managed categories | Lookup table + foreign key | Can add description, sort order, active state |
| Phone numbers, postal codes | `VARCHAR` / `TEXT` | Do not perform arithmetic operations |

This is an initial guide, not a substitute for reading the limits and behavior of the DBMS in use.

### 2.2. Decision Flow

```mermaid
flowchart TD
    A["Identify meaning of the value"] --> B{"Used in arithmetic operations?"}
    B -->|"Yes"| C{"Needs exact decimal?"}
    C -->|"Yes"| D["NUMERIC / DECIMAL"]
    C -->|"No"| E["Appropriate INTEGER / BIGINT or FLOAT"]
    B -->|"No"| F{"Is it a date, time, or instant?"}
    F -->|"Yes"| G["DATE / TIME / TIMESTAMPTZ"]
    F -->|"No"| H{"Is it a controlled category set?"}
    H -->|"Yes"| I["CHECK / ENUM / Lookup + FK"]
    H -->|"No"| J["Appropriate TEXT / VARCHAR"]
```

The diagram helps pick the initial type category. Afterward, you still must determine the exact range, precision, time zone, constraints, and query patterns.

## 3. Choosing Appropriate Numeric Types

### 3.1. Integers and Overflow Risk

In PostgreSQL, common integer types are:

| Type | Size | Value Range |
|---|---:|---:|
| `SMALLINT` | 2 bytes | -32,768 to 32,767 |
| `INTEGER` / `INT` | 4 bytes | -2,147,483,648 to 2,147,483,647 |
| `BIGINT` | 8 bytes | -9,223,372,036,854,775,808 to 9,223,372,036,854,775,807 |

Choose the smallest type that still covers the expected range and growth rate. Do not pick `SMALLINT` just to save a few bytes if a counter can exceed its limit.

Flawed example:

```sql
CREATE TABLE page_views (
    view_count SMALLINT NOT NULL DEFAULT 0
);
```

If the counter exceeds 32,767, updates will fail with numeric overflow. For large cumulative view counts, `BIGINT` is usually more appropriate:

```sql
CREATE TABLE page_views (
    page_id BIGINT PRIMARY KEY,
    view_count BIGINT NOT NULL DEFAULT 0
        CHECK (view_count >= 0)
);
```

`CHECK` protects the value domain inside the DBMS, even when data is written from multiple applications. Also design safe counter increments under concurrent transactions.

### 3.2. Exact `NUMERIC` vs. Approximate `FLOAT`

The two groups of decimal numeric types serve different purposes:

- `NUMERIC` / `DECIMAL`: stores decimal numbers with defined precision; suitable when decimal digits are part of business rules.
- `REAL` / `DOUBLE PRECISION`: stores binary floating-point numbers; suitable for scientific calculations, measurements, and operations tolerating approximation errors.

For example, the decimal number 0.1 has no exact finite binary representation in floating point. Therefore, adding floating-point numbers can yield results like `0.30000000000000004` rather than exactly `0.3`.

```sql
SELECT
    0.1::double precision + 0.2::double precision AS approximate_sum,
    0.1::numeric + 0.2::numeric AS exact_decimal_sum;
```

The illustrative output shows that floating-point types can produce representation errors, whereas `NUMERIC` preserves exact decimal arithmetic within the chosen precision.

Do not use `DOUBLE PRECISION` for money, balances, or values where business rules require totals to match exactly down to the smallest unit.

### 3.3. Precision and Scale of `NUMERIC`

For `NUMERIC(p,s)`:

- `p` (precision) is the total number of digits permitted.
- `s` (scale) is the number of digits to the right of the decimal point.
- The maximum number of integer digits is `p - s`.

Example:

```sql
CREATE TABLE invoice_lines (
    quantity NUMERIC(12, 3) NOT NULL,
    unit_price NUMERIC(14, 2) NOT NULL,
    line_total NUMERIC(18, 2) NOT NULL
);
```

`NUMERIC(14,2)` holds up to 12 integer digits and 2 fractional digits. Values exceeding the integer range raise an error. Values with more decimal digits than scale may be rounded on assignment; therefore, define explicit business rounding rules rather than letting type casting decide silently.

An example constraint:

```sql
ALTER TABLE invoice_lines
ADD CONSTRAINT invoice_quantity_positive
CHECK (quantity > 0);
```

Precision and scale must derive from the real domain: quantities may require fractional units, unit prices may need more digits than line totals, and invoice totals can exceed individual line amounts.

### 3.4. Storing Currency

Two common approaches:

**Approach A — `NUMERIC` with explicit precision/scale rules**

```sql
CREATE TABLE payments (
    payment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    amount NUMERIC(19, 4) NOT NULL CHECK (amount >= 0),
    currency_code CHAR(3) NOT NULL
);
```

`NUMERIC` maintains exact decimal arithmetic within the selected range. Verify whether the scale suits all currencies and business rules; not every currency has the same minor-unit exponent.

**Approach B — Integer in minor units**

```sql
CREATE TABLE payments_minor_units (
    payment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    amount_minor BIGINT NOT NULL CHECK (amount_minor >= 0),
    currency_code CHAR(3) NOT NULL
);
```

For example, `12,345` minor units can represent `123.45` for a currency with 2 minor digits. Look up currency rules to know the minor-unit exponent; do not assume every currency divides into 100 minor units.

Do not add amounts in different currencies directly. Store the currency code, conversion rules, exchange rate, and effective timestamp if the domain requires currency conversion.

### 3.5. Not Every Digit String Is a Number for Calculation

Unsuitable:

```sql
CREATE TABLE contacts (
    phone_number BIGINT,
    postal_code INTEGER
);
```

For example, the phone number `0900123456` loses its leading `0` when stored as an integer. Postal codes can contain leading zeros or letters depending on the country.

More suitable:

```sql
CREATE TABLE contacts (
    phone_number VARCHAR(32),
    postal_code VARCHAR(16)
);
```

If international phone numbers need standardization, define a uniform storage format such as E.164 and validate at the application layer or with an appropriate constraint. Do not perform arithmetic or numeric sorting on string identifiers.

## 4. Storing Dates and Times with Accurate Semantics

Date/time bugs are often hard to spot because values may look valid while representing the wrong instant. Distinguish calendar dates, local wall-clock times, and instants on the timeline.

### 4.1. `DATE`

`DATE` stores a calendar date without time of day or time zone.

Suitable examples:

- Birth date.
- Invoice issue date.
- Leave date.
- Calendar-defined expiration date.

```sql
CREATE TABLE employees (
    employee_id BIGINT PRIMARY KEY,
    birth_date DATE
);
```

Do not store a birth date as a timestamp if time of day has no meaning. Adding a synthetic time like `00:00:00` can cause confusion during time zone conversions.

### 4.2. `TIMESTAMP WITHOUT TIME ZONE`

In PostgreSQL, `TIMESTAMP` defaults to `TIMESTAMP WITHOUT TIME ZONE`. It stores date and time components without time zone info and does not itself represent an absolute instant.

It can suit:

- Daily opening hours.
- Local time entered as part of a schedule not yet anchored to an instant.
- Business calendar timestamps when time zone is managed separately.

Avoid using this type for global events where knowing exactly when something happened is required unless paired with explicit time zone rules.

### 4.3. `TIMESTAMPTZ`

`TIMESTAMPTZ` is shorthand for `TIMESTAMP WITH TIME ZONE` in PostgreSQL. The DBMS normalizes the timestamp to an instant (stored internally in UTC) and formats it according to the session time zone.

Suitable for:

- Order creation time.
- Payment timestamp.
- Event logs.
- Time a request was received from another system.
- Actual start/end times of a job.

```sql
CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

PostgreSQL does not preserve the original input time zone name inside a `TIMESTAMPTZ` column. If you need to know which time zone the user chose, store the IANA zone name, e.g., `Asia/Ho_Chi_Minh`, in a separate column.

### 4.4. `TIME` and `TIMETZ`

`TIME` represents time of day without a specific date, e.g., opening at `08:30`.

`TIME WITH TIME ZONE` (`TIMETZ` in PostgreSQL) holds an offset yet lacks a date to fully interpret seasonal time zone rules in many regions. Therefore, avoid using `TIMETZ` in place of a scheduled appointment or absolute instant.

For appointments, you typically need date + local time + time zone name, then convert to an instant when execution is required.

### 4.5. Storing Future Appointments

Suppose a user books an appointment for 09:00 on June 15 local time. Storing only `TIMESTAMP` without a time zone leaves ambiguity about which time zone 09:00 belongs to if servers move or the user travels.

A model can store:

```sql
CREATE TABLE appointments (
    appointment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    local_start TIMESTAMP NOT NULL,
    time_zone_name TEXT NOT NULL,
    starts_at TIMESTAMPTZ
);
```

The application uses `local_start` together with `time_zone_name` to compute the `starts_at` instant. This also helps handle future time zone rule changes per product policy. Define behavior when a local time falls into a non-existent or ambiguous DST transition gap in regions with daylight saving time.

### 4.6. Storing Duration vs. Storing Point in Time

An instant answers "when"; a duration answers "how long".

- Instant: `TIMESTAMPTZ`.
- Calendar date: `DATE`.
- Time of day: `TIME`.
- Duration: `INTERVAL` or an integer such as milliseconds/seconds depending on the data contract.

`INTERVAL` in PostgreSQL can store month, day, and time components. A calendar month does not have a fixed number of seconds; therefore, if exact physical elapsed duration is needed, store it in fixed units such as milliseconds or microseconds and define bounds.

## 5. Avoiding Time Zone and Date/Time Comparison Bugs

### 5.1. Do Not Store Instants as Free-Form Strings

Unsuitable:

```sql
CREATE TABLE audit_events (
    occurred_at VARCHAR(40)
);
```

Strings can mix formats: `2026-03-04 09:00`, `04/03/2026 09:00`, `2026-03-04T02:00:00Z`. Lexicographic comparison does not always match chronological order; invalid values can also slip in.

Suitable:

```sql
CREATE TABLE audit_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    occurred_at TIMESTAMPTZ NOT NULL
);
```

APIs can accept/emit dates and times in ISO 8601, while the storage layer should still use genuine temporal types rather than arbitrary text.

### 5.2. Use Half-Open Time Intervals

To retrieve events within a local day, determine the start of that day and the start of the next day in the business time zone, convert both to instants, and filter:

```sql
SELECT event_id, occurred_at
FROM audit_events
WHERE occurred_at >= $1
  AND occurred_at < $2;
```

The interval `[start, end)` avoids guessing an "end of day" value like `23:59:59.999999` and works cleanly across timestamps with varying sub-second precision.

### 5.3. Avoid Wrapping Columns in Functions When Standard Indexes Are Needed

Query:

```sql
SELECT *
FROM audit_events
WHERE occurred_at::date = DATE '2026-06-15';
```

Casting the column can prevent a standard B-tree index on `occurred_at` from being used directly as desired. Usually, compute the start/end day bounds in the application or query and use a range predicate:

```sql
SELECT *
FROM audit_events
WHERE occurred_at >= TIMESTAMPTZ '2026-06-15 00:00:00+07'
  AND occurred_at <  TIMESTAMPTZ '2026-06-16 00:00:00+07';
```

If a workload truly requires a date expression in a fixed time zone, consider an appropriate expression index; ensure time zone semantics and expression immutability satisfy PostgreSQL's requirements.

### 5.4. Do Not Rely on Ambiguous Date Formats

The string `03/04/2026` can be read as April 3 or March 4 depending on convention. Use ISO 8601 in APIs and interchange data, e.g., `2026-04-03`, with an offset or `Z` when representing instants.

Never convert timestamps into locale-formatted display strings and then reuse those strings as stored data.

## 6. Storing Categorical Values Consistently

Values such as order status, account type, shipping method, or priority level normally belong to a governed value set. Storing them as free-form text easily produces spelling variants, casing mismatches, and inconsistent labels.

### 6.1. `CHECK` Constraints

For small, stable sets with minimal metadata:

```sql
CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    status TEXT NOT NULL
        CHECK (status IN ('pending', 'paid', 'shipped', 'cancelled'))
);
```

`CHECK` guarantees only allowed values can be written. When the list changes, a migration is needed to update the constraint in coordination with application deployment.

### 6.2. `ENUM`

PostgreSQL supports user-defined enum types:

```sql
CREATE TYPE order_status AS ENUM (
    'pending',
    'paid',
    'shipped',
    'cancelled'
);

CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    status order_status NOT NULL DEFAULT 'pending'
);
```

Advantages:

- Valid values are defined in the schema.
- Compact storage without repeating long strings in every row the way text does.
- Strongly typed queries and comparisons.

Trade-offs:

- Adding values requires migrations.
- Removing or renaming old values is not as straightforward as updating text data.
- Enum ordering carries comparison semantics; avoid relying on that ordering if the domain defines none.
- Enums are not a place for descriptions, translations, display order, or dynamic metadata.

### 6.3. Lookup Tables and Foreign Keys

If categories can be changed by administrators or need descriptions, sort order, active flags, and translations, use a separate table:

```sql
CREATE TABLE order_statuses (
    status_code VARCHAR(24) PRIMARY KEY,
    display_name TEXT NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    sort_order INTEGER NOT NULL
);

CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    status_code VARCHAR(24) NOT NULL
        REFERENCES order_statuses(status_code)
);
```

The foreign key ensures `status_code` exists in the catalog. To retire a status, set `is_active = FALSE` instead of deleting a referenced row.

### 6.4. Choosing Between `CHECK`, `ENUM`, and Lookup Tables

| Storage Option | Suitable When | Trade-offs |
|---|---|---|
| Unconstrained `TEXT` | Rarely suitable for controlled value sets | Prone to typos and variants |
| `TEXT` + `CHECK` | Small, stable set needing simple migrations | Allowed list resides in schema |
| `ENUM` | Stable value set with strong typing semantics | Value changes require migration management |
| Lookup table + FK | Categories with metadata or business-driven changes | Extra `JOIN` and reference data management |

Do not reuse a single enum for every status across the entire system. Payment status, shipping status, and account status are distinct domains, even if they share words like `active` or `pending`.

### 6.5. Statuses and State Transitions

Value-set constraints only validate whether a status belongs to the catalog. They do not automatically enforce valid business transitions.

For example, an order might allow:

- `pending` → `paid`.
- `pending` → `cancelled`.
- `paid` → `shipped`.
- `shipped` → cannot revert to `pending`.

Transition rules must be enforced inside a transaction or controlled business layer; conditional `UPDATE`s, triggers, or transition tables can be used depending on requirements.

## 7. `NULL`, Default Values, and Sentinels

### 7.1. `NULL` Is Not Zero or an Empty String

`NULL` represents an unknown or absent value according to the column's semantics. It differs from:

- `0`: an actual numeric value of zero.
- Empty string: a zero-length string.
- `FALSE`: a boolean false value.
- A conventional date like `1900-01-01`: a specific calendar date.

SQL uses three-valued logic: `TRUE`, `FALSE`, and `UNKNOWN`. Thus, writing `column = NULL` fails to match `NULL`; you must use `IS NULL` or `IS NOT NULL`.

```sql
SELECT *
FROM employees
WHERE terminated_at IS NULL;
```

### 7.2. Avoid Fake Sentinels

Do not use `-1` to mean "unknown quantity", `0` to mean "no date yet", or `1900-01-01` to mean "unknown date" if those values could collide with valid data.

Sentinels can distort:

- `AVG`, `SUM`, `MIN`, `MAX`.
- Comparisons and range filters.
- Statistics and reports.
- Domain constraints.
- Application and integration logic.

Use `NULL` when the meaning is genuinely absent/unknown, or use an explicit status column when distinguishing multiple reasons such as `unknown`, `not_applicable`, or `not_collected`.

### 7.3. `NOT NULL` and `DEFAULT`

`NOT NULL` ensures a column must hold a value. `DEFAULT` supplies a value when an `INSERT` omits that column; it does not automatically replace explicit `NULL` values passed in.

```sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    quantity INTEGER NOT NULL DEFAULT 0
        CHECK (quantity >= 0)
);
```

Use `DEFAULT` only when the default carries clear business meaning. Do not assign `0`, `CURRENT_TIMESTAMP`, or a default category merely to hide missing application data.

## 8. Data Types and Query Performance

Choosing the right types helps the DBMS compare, store, and plan queries more efficiently.

### 8.1. Avoid Implicit Casts on the Column Side

Suppose `customer_id` is `BIGINT`, yet the application sends a string or the query casts the column to text:

```sql
SELECT *
FROM customers
WHERE customer_id::text = '12345';
```

A standard B-tree index on `customer_id` is not necessarily usable for the expression `customer_id::text`. Pass parameters with the matching type:

```sql
SELECT *
FROM customers
WHERE customer_id = $1;
```

Drivers should bind parameters to the column's corresponding type. Never cast a column to text just to compare against string input when the input can be parsed and validated first.

### 8.2. Do Not Store Dates/Times as Text and Parse in Every Query

If `created_at` is stored as text, every query must parse strings and may encounter malformed values. String comparison also fails to guarantee chronological order if formats are unstandardized.

Store proper date/time types from the start to leverage native comparisons, range scans, and DBMS indexes.

### 8.3. Type Width Affects Storage and Indexes

Overly wide types or long index keys inflate heap/index size, reduce cache efficiency, and increase I/O. Overly narrow types cause overflows or force early migrations.

Choose types based on real value domains and projected growth rather than shaving a few bytes at the expense of business limits.

### 8.4. Inspect Query Plans

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT event_id, occurred_at
FROM audit_events
WHERE occurred_at >= TIMESTAMPTZ '2026-06-15 00:00:00+07'
  AND occurred_at <  TIMESTAMPTZ '2026-06-16 00:00:00+07';
```

Check scan types, estimated rows, actual rows, buffers, and execution time. `EXPLAIN ANALYZE` executes the query; use caution with write statements and production data.

## 9. Examples of Flawed Designs and Fixes

| Flawed Design | Problem | Better Design |
|---|---|---|
| Money stored as `FLOAT` | Decimal representation errors | `NUMERIC` or integer minor units |
| Counter stored as `SMALLINT` | Overflows when exceeding range | `INTEGER` or `BIGINT` |
| Phone number stored as `BIGINT` | Drops leading zeros, cannot store `+` | `VARCHAR` |
| Postal code stored as `INTEGER` | Drops leading zeros or lacks letters | `VARCHAR` |
| Birth date stored as `TIMESTAMPTZ` | Attaches unnecessary instant | `DATE` |
| Payment time stored as `TIMESTAMP` without time zone | Ambiguous across environments/time zones | `TIMESTAMPTZ` |
| Opening hours stored as `TIMESTAMPTZ` | Not a specific timeline instant | `TIME` or time-zone-aware schedule model |
| Event time stored as `VARCHAR` | Hard to validate and compare chronologically | `TIMESTAMPTZ` |
| Status stored as free-form text | Typos and casing variants | `CHECK`, `ENUM`, or lookup table |
| Unknown date stored as `1900-01-01` | Sentinel treated as a real date | `NULL` or explicit status |

## 10. Comprehensive Schema Example

The following schema illustrates choosing types by data meaning in a sales system:

```sql
CREATE TABLE products (
    product_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sku VARCHAR(40) NOT NULL UNIQUE,
    product_name TEXT NOT NULL,
    unit_price NUMERIC(19, 4) NOT NULL CHECK (unit_price >= 0),
    currency_code CHAR(3) NOT NULL,
    stock_quantity BIGINT NOT NULL DEFAULT 0
        CHECK (stock_quantity >= 0),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE order_statuses (
    status_code VARCHAR(24) PRIMARY KEY,
    display_name TEXT NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status_code VARCHAR(24) NOT NULL
        REFERENCES order_statuses(status_code),
    order_total NUMERIC(19, 4) NOT NULL CHECK (order_total >= 0),
    currency_code CHAR(3) NOT NULL,
    placed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    promised_delivery_date DATE
);
```

Intentional choices:

- `BIGINT` for keys and counters that can grow large.
- `VARCHAR` for SKU because it is a code, not an arithmetic number.
- `NUMERIC` for monetary values according to defined precision/scale.
- `DATE` for promised delivery date if business logic only cares about calendar dates.
- `TIMESTAMPTZ` for order placement time.
- Lookup table and foreign key for statuses that may carry metadata.
- `CHECK` and `NOT NULL` to protect data domains inside the DBMS.

A production schema will still need currency policies, scale, rounding rules, customer relationships, order lines, status transitions, and workload-driven indexes.

## 11. Migrating Columns with Wrong Types

Changing column types directly can lose data or hold table locks for long periods. Before changing:

1. Inventory existing formats and values.
2. Find unparseable, out-of-range, or precision-losing values.
3. Define conversion rules and error-handling for bad data.
4. Estimate table size, lock duration, WAL volume, and replication lag.
5. Test the migration on a representative copy of data.
6. Prepare backups and rollback/forward-fix plans.
7. Verify results by comparing row counts, sums, min/max, and edge cases.

### 11.1. Inspect Data Before Changing Types

If a column currently stores monetary amounts as text:

```sql
SELECT payment_id, amount_text
FROM legacy_payments
WHERE amount_text !~ '^[0-9]+([.][0-9]+)?$'
LIMIT 100;
```

This checks only a simple positive decimal format. If data allows negative signs, thousands separators, or other locales, adjust the regex to match source formats.

### 11.2. Create a New Column and Backfill

For large tables, roll out in stages:

1. Add the new column with the target type, initially nullable.
2. Backfill in batches, converting values and logging failed rows.
3. Sync new writes to both old and new columns during transition if the app is live.
4. Compare results between both columns.
5. Switch application reads to the new column.
6. Apply `NOT NULL`, `CHECK`, and indexes once data meets requirements.
7. Stop writing the old column and drop it in a separate migration once confirmed safe.

Do not blindly apply `CAST` across the entire table if bad values exist. You can use `NULLIF`, `CASE`, or staging workflows to classify data, while preserving unconvertible cases for intentional remediation.

### 11.3. Post-Migration Verification

- Do row counts match before and after?
- Did min/max values shift unexpectedly?
- Do monetary totals and quantity totals match according to rounding rules?
- Were timestamps shifted by time zone conversions?
- Were any categorical values dropped or renamed?
- Were indexes and constraints created and used by the planner where appropriate?
- Do applications, reports, ETL jobs, and APIs read the new type accurately?

## 12. Data Type Selection Checklist

Before finalizing a schema, verify:

- [ ] Is the value an arithmetic number or merely an identifier code?
- [ ] Are minimum/maximum bounds and growth rates defined?
- [ ] Is exact decimal arithmetic needed or is floating-point approximation acceptable?
- [ ] Are precision/scale sufficient for both inputs and computed outputs?
- [ ] Does currency storage include currency codes and rounding rules?
- [ ] Is the value a calendar date, local time, instant, or duration?
- [ ] Are time zones stored or converted under clear rules?
- [ ] Do categorical values have an allowed set and change process?
- [ ] Do `NULL`, `NOT NULL`, `DEFAULT`, and sentinels carry unambiguous semantics?
- [ ] Do application parameter types match column types?
- [ ] Do predicates avoid unnecessary casts/functions on indexed columns?
- [ ] Have boundary data, migrations, and queries been tested?

## 13. Applied Exercises

### Exercise 1. Monetary Values

An application stores product prices in `DOUBLE PRECISION`. When summing multiple invoice lines, the total shows a tiny discrepancy.

1. Why can this discrepancy appear?
2. Propose a data type and currency storage approach.
3. Which rules must be specified when calculating tax and rounding?

### Exercise 2. Identifiers

A system stores phone numbers and postal codes as integers. Several values lose leading zeros.

Explain why these are not arithmetic data and propose appropriate storage types.

### Exercise 3. Dates and Times

A system stores payment timestamps as `TIMESTAMP WITHOUT TIME ZONE`. The server runs in one time zone while users view data in another.

What is the risk? When should `TIMESTAMPTZ` be used, and when must the time zone name also be stored?

### Exercise 4. Status Categories

A `status VARCHAR(30)` column contains `paid`, `Paid`, `payed`, `pending`, and `complete`.

Propose how to standardize the data and compare `CHECK`, `ENUM`, and lookup tables.

### Exercise 5. `NULL` and Sentinels

A `delivery_date` column uses `1900-01-01` to represent "no delivery date yet".

Why does this break reporting? Propose a model distinguishing unknown dates from not-applicable cases.

### Exercise 6. Data Types and Indexes

A `customer_id BIGINT` column has a B-tree index. Queries always run `WHERE customer_id::text = $1`.

Explain why the existing index may not be used effectively and rewrite the predicate appropriately.

<details>
<summary>Answer Hints</summary>

**Exercise 1.** Floating point uses approximate binary representation, so certain decimal fractions cannot be represented exactly. Use `NUMERIC(p,s)` with suitable precision/scale or integer minor units plus currency code. Define each currency's scale, tax calculation method, rounding order, per-line vs. invoice-total rounding, and exchange-rate handling.

**Exercise 2.** Phone numbers and postal codes are identifiers, not for addition/subtraction. They may contain leading zeros, plus signs, or letters. Use `VARCHAR`/`TEXT`, normalize formatting, and validate per country or system rules.

**Exercise 3.** A timestamp without time zone does not specify an absolute instant; interpreting it in another time zone can shift hours or cause ambiguity. Use `TIMESTAMPTZ` for payment instants. If preserving the user's selected zone or scheduling future local appointments, also store the IANA time zone name and local date/time components per policy.

**Exercise 4.** Standardize variants into canonical codes such as `paid`, `pending`, and `completed` after confirming the meaning of each value. `CHECK` suits small, stable sets; `ENUM` provides strong typing yet value changes need migrations; lookup tables fit categories with metadata or admin-driven changes.

**Exercise 5.** Fake dates can be treated as real delivery dates in `MIN`/`MAX`, range filters, and reports. Use `NULL` for unknown dates when semantically valid; if distinguishing not-applicable from unknown is required, add a dedicated status or reason-code column.

**Exercise 6.** Casting the column to text turns the predicate into an expression on the column, which does not directly match the B-tree index on `customer_id`. Parse input into `BIGINT` in the application/driver and use `WHERE customer_id = $1`; inspect the plan with `EXPLAIN (ANALYZE, BUFFERS)`.

</details>

## 14. Summary

- Choose types by meaning, domain, precision, and query usage; never solely because a value looks like a number or date.
- Use integers for counts and well-bounded numeric IDs; use `NUMERIC` for decimals requiring exactness; use floating point for approximate measurements.
- Money requires defined precision/scale, currency code, and rounding rules; never use `FLOAT` for balances requiring exactness.
- Phone numbers and postal codes are identifier strings and should normally be stored as `VARCHAR`.
- Use `DATE` for calendar dates, `TIME` for time of day, `TIMESTAMPTZ` for instants, and `INTERVAL`/fixed units for durations.
- Store time zones semantically: `TIMESTAMPTZ` holds instants, while time zone names require a separate column when needed by business logic.
- Use `CHECK`, `ENUM`, or lookup tables to restrict categorical values; pick based on stability and metadata needs.
- Distinguish `NULL` from `0`, empty strings, and sentinels; use `NOT NULL`/`DEFAULT` per business rules.
- Avoid unnecessary column casts in predicates; pass matching parameter types so the planner can use appropriate indexes.
- When fixing schema types, audit, backfill, reconcile, and test data before dropping old columns.

A well-designed schema helps the DBMS reject invalid data right at the storage boundary. Before creating a column, clearly determine **what this value actually represents and which operations must remain accurate**; that answer dictates the right data type.
