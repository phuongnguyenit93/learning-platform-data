# Temporal Data, Numeric Precision, and Conversion Costs

Data modeling directly impacts result accuracy and query performance. A temporal column might store an absolute point in time, a local calendar time, or a business date. A numeric column might store an exact decimal value or an approximate floating-point number. When the application and database use incompatible data types, the DBMS may have to convert values, altering boundary results, increasing CPU cost, or preventing indexes from being utilized effectively.

In the **Data Modeling** chapter of the **DATABASE_PERFORMANCE** module, this lesson explains how to choose temporal and numeric data types, manage precision, control rounding, and understand conversion costs. The **DATABASE_PERFORMANCE** module teaches database performance optimization based on workload measurement, execution plans, statistics, and data access paths; topics include index design, SQL tuning, identifying transaction contention, I/O bottlenecks, memory, and post-tuning verification. Therefore, the data model must preserve business semantics, support index-searchable queries, and avoid unnecessary repeated conversions.

## 1. Data Types Are Part of the Data Contract

When declaring a column, its data type defines which values can be stored, how they are compared, how arithmetic works, precision, and how the DBMS represents the data. Applications also have corresponding types in their programming language and connection drivers.

A sound data contract must align the following elements:

- Business meaning of the value.
- Valid value domain and minimum/maximum bounds.
- Unit of measurement, such as seconds, milliseconds, meters, grams, or currency units.
- Precision and rounding rules.
- Time zone or time convention.
- Data types across database, application, messages, and APIs.
- Conversion rules during reads, writes, comparisons, and joins.

For example, an `amount` column might represent a monetary amount in the major currency unit with two decimal places, or store the amount in the smallest unit as an integer. Both can be valid if the convention is explicit. If an application sends a floating-point number into a decimal column without controlling conversion, the value may be rounded differently from expectations.

Similarly, `created_at` could be the absolute instant of an event or a local time entered by a user. If both meanings share the same column without a clear convention, date-based queries, sorting, and cross-service reconciliation can break.

## 2. Distinguishing Absolute Instants, Dates, and Local Times

Temporal values do not share the same semantics:

| Concept | Meaning | Example |
|---|---|---|
| Instant | A unique point on the timeline | Event recorded at a UTC point in time |
| Local date | Calendar date without time or time zone | Birth date `1995-08-12` |
| Local time | Wall-clock time without date or time zone | Store opens at `09:00` |
| Local date-time | Calendar date and time; does not determine an instant without a time zone | Appointment at `09:30` on `2026-05-12` at a location |
| Offset date-time | Date and time with the UTC offset at that moment | `2026-05-12T09:30+07:00` |
| Zoned date-time | Date and time bound to time zone region rules | `2026-05-12T09:30` in `Asia/Ho_Chi_Minh` |
| Duration | Elapsed time interval | 90 seconds |
| Period | Calendar interval | One month or three calendar days |

An Instant uniquely identifies a point in time. A local date-time such as `09:30` lacks enough information to identify an absolute point in time without knowing the time zone and regional rules. An offset such as `+07:00` identifies the offset at one point in time, but does not carry the full historical or future rules of a region.

Choose column types according to meaning:

- Event timestamps or record creation times: store an instant under a clear convention.
- Birth dates, invoice dates, or holidays: use `DATE` when time of day is not needed.
- Daily opening hours: use `TIME` when not tied to a specific date.
- Local appointments: store date-time and zone/offset per business requirements.
- Processing durations: use an appropriate duration type or a number with a clearly defined unit.

Do not store everything in text strings. Strings forfeit domain validation and make sorting, comparison, range arithmetic, and index usage dependent on formatting and conversion.

## 3. Storing Absolute Instants and UTC Conventions

A common pattern is storing event timestamps in UTC, then converting to the business time zone for display or computing reporting dates. This allows comparing events across regions and ordering them on a single timeline.

However, type names and time zone storage mechanics differ across DBMSs. For instance, PostgreSQL has `TIMESTAMP WITH TIME ZONE` and `TIMESTAMP WITHOUT TIME ZONE`; MySQL has `TIMESTAMP` and `DATETIME` with different behaviors; SQL Server has `datetime2` and `datetimeoffset`. Never infer semantics solely from the type name.

Before choosing a type, clarify:

- Does the database store an instant or local wall-clock time?
- Does session time zone affect reads/writes?
- Which time zone does the driver use when sending and receiving values?
- Does the data need to preserve the original offset supplied by the user?
- Must the region name like `Asia/Ho_Chi_Minh` be stored to reconstruct local rules?

If both the instant and the original calendar region must be preserved, store the instant alongside a separate zone identifier. A bare offset may be insufficient to reconstruct DST rules or future legislative changes.

## 4. Calendar Days Are Not Always 24 Hours

A local calendar day in a region observing Daylight Saving Time (DST) can be 23 or 25 hours long. A wall-clock hour may not exist or may occur twice when clocks shift. Therefore, do not compute the next day by adding a fixed 24 hours to the starting instant if business logic requires local calendar day boundaries.

In Java, use the `java.time` library to construct boundaries:

~~~java
LocalDate businessDate = LocalDate.of(2026, 5, 12);
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant start = businessDate.atStartOfDay(zone).toInstant();
Instant end = businessDate.plusDays(1).atStartOfDay(zone).toInstant();
~~~

Then query with a half-open interval:

~~~sql
WHERE created_at >= :start_instant
  AND created_at <  :end_instant
~~~

This example assumes the column and JDBC driver agree on instant representation. Bind parameters using types supported by both the driver and database, and verify session time zone settings. For DST regions, adding one calendar day in `ZoneId` handles boundaries according to regional rules.

## 5. Precision of Temporal Types

Temporal types can support varying numbers of fractional digits. A DBMS may store seconds, milliseconds, microseconds, or another precision depending on type and configuration. Drivers or applications may also have different precision from the database.

Common failure scenarios:

- The application generates nanosecond timestamps while the column only stores microseconds.
- The driver rounds or truncates fractional seconds during parameter binding.
- Two systems record the same event with different precision.
- Timestamp-based pagination encounters multiple rows sharing the same rounded value.
- Comparing timestamps of different precisions at range boundaries.

Do not assume the database always rounds by the same rule. Check the documentation for the data type and driver, then test values with fractional parts just below, at, and just above the supported precision.

### 5.1. Half-Open Intervals Avoid Depending on the Last Representable Value

When querying by date or contiguous intervals, use:

~~~sql
WHERE occurred_at >= :start_time
  AND occurred_at <  :end_time
~~~

Avoid constructing an end-of-day timestamp like `23:59:59.999999`, because the column type might store a different precision. A half-open interval does not need to know the maximum representable sub-second value; it only needs the start boundary of the next interval.

This also prevents a record right on the boundary from being counted twice across adjacent intervals. The start boundary is inclusive; the end boundary is exclusive.

## 6. Numeric Precision: Exact vs. Approximate

Numeric types generally fall into two categories:

- **Exact decimals:** `DECIMAL` or `NUMERIC`, typically used for money, quantities requiring decimal accuracy, and calculations needing explicit rounding rules.
- **Approximate floating-point numbers:** `FLOAT`, `REAL`, or `DOUBLE PRECISION`, representing numbers in binary format with finite precision.

Decimal numbers like `0.1` usually have no exact finite binary representation. As a result, floating-point arithmetic can produce `0.30000000000000004` instead of `0.3`. This is not necessarily a DBMS bug; it is a property of approximate binary representation.

Example:

~~~sql
SELECT
    CAST(0.1 AS DOUBLE PRECISION)
  + CAST(0.2 AS DOUBLE PRECISION);
~~~

The result may be close to `0.3` without equaling `0.3` exactly. For financial data or rules requiring exact equality comparisons, use an appropriate decimal type and explicit scale rules.

Do not use `FLOAT` just because it looks smaller or faster. Likewise, do not give every column an excessively large `NUMERIC` precision when the workload does not require it; wide numeric types can increase storage and computation costs. Choose based on value domain, business precision, and measurement.

## 7. Choosing Precision and Scale for DECIMAL/NUMERIC

`DECIMAL(p, s)` or `NUMERIC(p, s)` typically specifies:

- `p`: total number of digits allowed.
- `s`: number of digits in the fractional part.
- Maximum integer-part digits is typically `p - s`.

For example, `NUMERIC(18, 2)` allows up to 16 integer digits and 2 fractional digits, subject to DBMS limits.

Do not pick precision arbitrarily. Determine:

- The largest value that can occur.
- How many decimal places must be retained.
- Whether currencies with different numbers of decimal places must be supported.
- How large intermediate results of multiplication or summation can grow.
- At which step rounding rules are applied.
- How the DBMS handles overflow and scale during `CAST`.

For instance, `amount NUMERIC(18,2)` may suit a standard two-decimal currency, but not every currency uses two decimal places. In a multi-currency system, store the currency code and corresponding scale rules, or model amounts in the minor unit per currency.

## 8. Storing Money and Values Requiring Exactness

For money, avoid approximate floating-point types as the primary storage type when business rules require accuracy down to the smallest currency unit.

Two common approaches:

1. Use `DECIMAL`/`NUMERIC` with properly designed precision and scale.
2. Store an integer representing the currency's minor unit, such as cents, accompanied by the currency code.

The integer approach is suitable only when unit scales are cleanly managed. Some currencies do not use two decimal places; some business domains also have different scale rules for exchange rates, taxes, or unit prices compared to the final settlement amount.

In Java, use `BigDecimal` for exact decimal arithmetic and specify rounding modes explicitly:

~~~java
BigDecimal unitPrice = new BigDecimal("19.95");
BigDecimal quantity = new BigDecimal("3");

BigDecimal lineTotal = unitPrice.multiply(quantity);
BigDecimal tax = lineTotal
    .multiply(new BigDecimal("0.10"))
    .setScale(2, RoundingMode.HALF_UP);
~~~

Constructing `BigDecimal` from a decimal string avoids introducing `double`'s binary representation error into the initial value. Avoid `new BigDecimal(0.1)` when you want an exact decimal `0.1`.

Rounding rules must be aligned between the application and the database. If the database rounds per line while the application rounds only the grand total, results can diverge. Define whether rounding occurs at unit price, line item, invoice, or payment total level.

## 9. Overflow, Rounding, and Expression Result Types

Even when every input value falls within valid bounds, intermediate calculations can exceed data type limits. For example, multiplying large quantities by unit prices or summing millions of transactions can overflow the original precision.

When designing, examine:

- Result types of multiplication and division.
- How scale is preserved or inferred.
- Whether `SUM` uses a wider result type than the column type.
- Whether overflow raises an error, wraps around, or converts in a platform-specific way.
- Whether `ROUND` and `CAST` are applied before or after aggregation.
- How `NULL` values affect calculations.

Do not assume every DBMS infers precision/scale identically. Read your platform's documentation and verify result types with sample queries. For critical calculations, you can `CAST` to a suitable precision before computing or at aggregation time, provided no necessary information is lost.

Example:

~~~sql
SELECT SUM(CAST(quantity AS NUMERIC(18, 0))
         * CAST(unit_price AS NUMERIC(18, 4)))
FROM order_items;
~~~

This merely illustrates explicit type casting; actual precision must be derived from value domains and DBMS limits. Do not copy example precisions straight into production without calculating maximum bounds.

## 10. Data Type Conversion Costs

Type conversions can happen at multiple points:

- Reading data from the database into the driver.
- Binding parameters into a SQL statement.
- Comparing a column with a literal or parameter of a different type.
- Joining two tables whose join keys have different types.
- Performing arithmetic across different numeric types.
- Sorting or grouping by a converted expression.
- Converting time zones or formatting timestamps inside a query.

A single conversion is not necessarily a bottleneck. Converting one parameter once is usually trivial compared to converting millions of column values. What matters is whether conversion repeats per row or alters the data access path.

For instance, comparing an integer column to a text parameter can force the DBMS to convert one side according to type precedence rules. Depending on the DBMS, the conversion may be applied to the column, making it difficult for the predicate to use an index. Some DBMSs can convert the parameter to the column type and still perform an index seek. Never guess; read the execution plan and check for implicit conversions.

### 10.1. Conversion on the Column vs. on the Parameter

Suppose `customer_id` is `BIGINT`. Proper typed parameter binding:

~~~sql
WHERE customer_id = :customer_id
~~~

The application binds `:customer_id` as a `BIGINT` or compatible numeric type. If the application sends an arbitrary string format, the DBMS may have to parse or convert it.

If the query is written as:

~~~sql
WHERE CAST(customer_id AS VARCHAR(30)) = :customer_id_text
~~~

the DBMS may have to evaluate `CAST` across many rows, impairing the usability of a standard index on `customer_id`. If you receive string input, parse and validate the string into a `BIGINT` before binding whenever semantics permit.

There is an exception: if an expression index or indexed computed column matches that exact expression, the DBMS may use that index. However, that is a deliberate design choice requiring measurement and synchronized maintenance.

### 10.2. Implicit Conversion in JOINs

Two tables with semantically identical join keys of different types can trigger conversions during joins:

~~~sql
SELECT ...
FROM orders AS o
JOIN customers AS c
  ON o.customer_id = c.customer_code;
~~~

If `o.customer_id` is `BIGINT` while `c.customer_code` is `VARCHAR`, the DBMS may have to convert one side. This can raise CPU usage, alter comparison semantics with invalid strings, or obstruct index lookups.

A sound model uses identical data types, collation rules, and value domains for linked keys. If immediate schema changes are impossible, define explicit conversion rules, check for invalid data, and inspect execution plans.

## 11. Sargability and Indexes

A sargable predicate is a condition that can be translated into an efficient search range or index access condition. Data types and conversions directly impact sargability.

For example, if `created_at` has a B-tree index, this predicate is usually favorable:

~~~sql
WHERE created_at >= :start_time
  AND created_at <  :end_time
~~~

The following predicate may struggle to use the base index:

~~~sql
WHERE CAST(created_at AS DATE) = :target_date
~~~

Similarly, for numbers:

~~~sql
WHERE amount >= :minimum_amount
~~~

is generally much easier to satisfy with an index than wrapping the column in a conversion expression:

~~~sql
WHERE CAST(amount AS VARCHAR(40)) = :amount_text
~~~

Certain expressions can be supported by expression indexes, indexed computed columns, or function-based indexes. Still, if the workload routinely queries using a canonical type, storing the data in the right type from the start is usually simpler.

Do not merely check whether an index name appears in `EXPLAIN`. Examine which predicates serve as search keys versus residual filters, rows scanned, and rows returned.

## 12. Data Types in JOIN, UNION, and Comparisons

Operations combining datasets require compatible types:

- `JOIN` keys with matching types and comparison rules.
- `UNION`/`UNION ALL` must resolve a common result type for each column.
- `CASE` with multiple branches needs compatible result types.
- `COALESCE` can trigger type-coercion rules across arguments.
- Comparing integers with decimals or floats requires understanding precision and type precedence.
- String comparisons must account for collation and normalization.

For example, a `UNION` between a `timestamp` column and a date string may cause the DBMS to coerce types according to internal rules or raise an error. Apply explicit `CAST`s at boundaries when needed rather than letting result types depend on branch order or session settings.

If `UNION ALL` combines millions of rows, type conversion may run over huge row volumes. Standardizing types across sources or staging tables can reduce repeated work, though normalization and storage costs must be weighed.

## 13. Normalization, Units of Measure, and Value Encoding

Data types are only part of the picture; units and conventions must also be explicit. A `duration` column might store milliseconds without its name indicating so. A `distance` column might mean meters in one service and kilometers in another. A monetary value might be interpreted as major units or minor units.

Conventions should be reflected through:

- Unit suffixes in column names where helpful, e.g., `duration_ms` or `amount_minor`.
- Data types matched to the value domain.
- Currency codes, unit codes, or corresponding metadata.
- Scale and rounding rules documented in the data contract.
- Time zone rules for temporal columns.
- Constraints verifying values stay within valid domains.

Avoid encoding numbers as locale-formatted strings with thousand separators or localized decimal commas. For instance, `"1.234,50"` is a display format, not a stable numeric storage format. Store numbers in numeric types and format them in the presentation layer.

## 14. Storage, Index, and Memory Costs

Wider data types can increase row sizes, index sizes, data pages, and network bytes transferred. This impacts caches, I/O, backups, and replication. However, the physical storage layout of each type depends on the DBMS, precision, scale, encoding, and row structure.

An integer may be more compact than a high-precision decimal, yet if constant conversion is required or its range is insufficient, that choice can introduce bugs or application overhead. High timestamp precision may require extra bytes on some platforms, though not every database increases size in the same way.

When selecting a type, consider:

- Value domain to support.
- Precision/scale genuinely needed.
- Column count and row count of the table.
- Whether the column participates in indexes or join keys.
- Index entry size and row width.
- Read/write frequency and transfer volume.
- Conversion cost between database and application.

Measure table and index sizes before and after changing types. On large tables, altering a type may trigger table rewrites, index rebuilds, locks, or heavy I/O depending on the DBMS. Consult migration documentation and test on representative datasets.

## 15. Choosing Types in Java and JDBC

Java applications should use semantically matching types rather than forcing everything into `String`, `long`, or `double`.

| Meaning | Usually Appropriate Java Type | Notes |
|---|---|---|
| Calendar date | `LocalDate` | Contains no time or time zone |
| Local time | `LocalTime` | Does not identify an instant |
| Local date-time | `LocalDateTime` | Requires zone/offset to identify an instant |
| Absolute point in time | `Instant` | Suitable for representing points on a timeline |
| Date-time with offset | `OffsetDateTime` | Carries the offset at that point in time |
| Time zone | `ZoneId` | Contains region ID and time zone database rules |
| Money or exact decimal | `BigDecimal` | Choose scale and rounding explicitly |
| Bounded integer | `long` or `BigInteger` | Check overflow and units |
| Approximate number | `double` | Use only when approximation error is acceptable |

When binding via JDBC, prefer methods and types matching the column—such as `setBigDecimal` for `NUMERIC`/`DECIMAL`, `setLong` for `BIGINT`, and driver-supported temporal types. Exact mappings depend on JDBC driver version and DBMS.

Avoid taking a `LocalDateTime` and arbitrarily attaching UTC if the value is actually a local time in another region. Convert through the proper `ZoneId`. Likewise, never convert `BigDecimal` to `double` just to pass a parameter when decimal exactness is required.

## 16. Migrations When Changing Data Types

Changing a data type on a large table must be treated as an operational change, not a single-line DDL edit.

Steps to consider:

1. Identify old type, new type, and value domain.
2. Verify whether existing data can be converted cleanly.
3. Define rounding, truncation, time zone, and `NULL` handling rules.
4. Check dependent constraints, indexes, foreign keys, views, stored procedures, and applications.
5. Estimate the new size and conversion duration.
6. Check whether `ALTER` rewrites the table, rebuilds indexes, or blocks access.
7. Test on a data copy close to production scale.
8. Choose a migration strategy: direct alter, new column with backfill, or controlled dual-write.
9. Reconcile row counts, sums, min/max, and boundary values after conversion.
10. Deploy application and schema changes in backward-compatible order.
11. Monitor query plans, conversion errors, CPU, and I/O.
12. Maintain a rollback or data-recovery plan.

For large tables, adding a new column, backfilling in batches, and cutting over reads/writes can reduce long lock durations, at the expense of added complexity and keeping two columns in sync. Do not apply mechanically; check online DDL capabilities and limits of your DBMS.

## 17. Verifying Correctness and Performance

After standardizing data types or changing precision, verify both data accuracy and execution plans.

### 17.1. Data Verification

- Row counts before/after.
- `NULL` values and default values.
- Min/max and values near bounds.
- Values with fractional digits at scale boundaries.
- Timestamps at start/end of day and around DST transitions.
- Records sharing identical timestamps.
- Join keys and matching row counts across tables.
- Total monetary sums or quantities before/after.
- Out-of-range or unparseable values.

For decimals, write tests covering exact-scale values, excess-precision inputs, negative values, maximum values, and division results. Confirm that the business contract's rounding rules are genuinely enforced.

For temporal values, test UTC instants, local times, varied offsets, DST transition days, leap days, and low/high precision boundaries. Do not test only ordinary timestamps.

### 17.2. Plan and Workload Verification

Use `EXPLAIN` or equivalent tools to inspect:

- Whether implicit conversions occur on columns.
- Whether predicates still perform index seeks/range scans.
- Whether `JOIN`s switch to different algorithms or join orders.
- Whether estimated rows diverge noticeably from actuals.
- Whether sorts, hashes, and spills change.
- Whether partition pruning still operates.
- How pages read, CPU, and elapsed time change.

Measure before and after with identical parameters and representative datasets. Track p50, p95, p99, throughput, and error rates. A change may accelerate one query while degrading other queries sharing the same column or index.

## 18. End-to-End Example: Normalizing Timestamp and Amount Columns

Suppose an `orders` table currently has:

~~~sql
CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    created_at_text VARCHAR(40),
    amount_text VARCHAR(40)
);
~~~

Temporal and monetary data are stored as strings. The application must parse them, and queries are often written as:

~~~sql
SELECT order_id, amount_text
FROM orders
WHERE CAST(created_at_text AS TIMESTAMP) >= :start_time
  AND CAST(created_at_text AS TIMESTAMP) < :end_time;
~~~

This condition can force the database to convert every value, depending on format, locale, and optimizer capabilities. An index on `created_at_text` is not automatically equivalent to an index on the converted timestamp.

A target schema might be:

~~~sql
CREATE TABLE orders_new (
    order_id BIGINT PRIMARY KEY,
    created_at TIMESTAMP,
    amount NUMERIC(18, 2)
);
~~~

The `TIMESTAMP` type in this example is illustrative. If `created_at` represents an instant, select the time-zone-aware type and convention appropriate for your DBMS. If `amount` spans multiple currencies, also store the currency code and apply scale rules per business logic.

Conversion process:

1. Analyze legacy string formats and identify the source time zone.
2. Check for malformed strings, `NULL`s, and out-of-range values.
3. Convert to temporal and `NUMERIC` types following agreed rules.
4. Reconcile row counts and monetary sums by group.
5. Create an index on the new temporal column if required by the workload.
6. Write queries using matching typed parameters and half-open intervals.
7. Compare execution plans, rows read, CPU, I/O, and latency percentiles.
8. Cut the application over to the new columns once data is verified.

Query after normalization:

~~~sql
SELECT order_id, amount
FROM orders_new
WHERE created_at >= :start_time
  AND created_at < :end_time;
~~~

If a B-tree index exists on `created_at`, direct predicates can enable a range scan. However, if most of the table falls within the queried interval, the optimizer may still choose a sequential scan. Let actual plans and metrics decide effectiveness.

## 19. Common Mistakes

- **Storing timestamps as strings.** Comparisons and sorting depend on formatting, locale, and conversions.
- **Confusing LocalDateTime with Instant.** Local wall-clock time does not uniquely define an absolute instant.
- **Assuming every TIMESTAMP stores UTC.** Semantics depend on the DBMS, column type, and session.
- **Adding a fixed 24 hours for the next day.** Calendar days in DST regions can be 23 or 25 hours long.
- **Using FLOAT for money needing exactness.** Binary approximation errors affect comparisons and sums.
- **Choosing precision/scale too small.** Values may be rounded or overflow.
- **Choosing overly large precision without reason.** Increases storage and computation overhead.
- **Allowing implicit conversion in JOINs.** Semantically matching keys of different types can raise CPU usage or hinder index usage.
- **Casting columns in WHERE clauses.** Can prevent predicates from utilizing base indexes.
- **Converting strings using locale-dependent formats.** Identical strings can be parsed differently across environments.
- **Testing only typical values.** Bugs frequently emerge at precision boundaries, overflow limits, `NULL`s, and DST transitions.
- **Measuring only one query.** Type changes can impact the entire workload sharing that column.

## 20. Temporal and Numeric Modeling Checklist

- [ ] Meaning of every temporal column is clear: instant, local date, local time, or duration.
- [ ] Time zone and session conventions are defined.
- [ ] Day boundaries are constructed according to business calendar and time zone.
- [ ] Timestamp precision aligns with data sources and drivers.
- [ ] Contiguous time ranges use half-open boundaries where appropriate.
- [ ] Money and exact decimals use `DECIMAL`/`NUMERIC` or minor-unit integers with explicit conventions.
- [ ] Precision, scale, and value bounds account for intermediate results.
- [ ] Rounding rules and overflow behavior are agreed upon.
- [ ] `JOIN` key columns use compatible types and comparison rules.
- [ ] Parameters are bound with matching types; no reliance on locale strings.
- [ ] No unwanted implicit conversions occur on indexed columns.
- [ ] Plans still utilize index range scans or partition pruning where appropriate.
- [ ] Migrations are tested on representative data with a recovery plan.
- [ ] Boundary values, DST, `NULL`, precision, and overflow cases have been tested.
- [ ] p50/p95/p99, CPU, I/O, rows read, and impact on related workloads have been measured.

## 21. Key Principles to Remember

Data types must accurately reflect business semantics and value domains. Absolute instants, local dates, wall-clock times, and durations must be kept distinct; exact decimals and approximate floating-point numbers must be chosen according to calculation requirements. Precision, scale, time zones, and rounding rules must align across database, application, and drivers.

Type conversion is sometimes necessary, but repeated conversion across millions of rows or implicit conversion inside filters and `JOIN`s can inflate CPU and obstruct index usage. Normalize types at data boundaries, bind parameters with exact types, keep predicates sargable, and inspect execution plans. Every modeling change must be validated through boundary testing, correctness checks, storage inspection, and performance measurement on a representative workload.
