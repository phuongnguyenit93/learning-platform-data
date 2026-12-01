# Date/Time Predicates: Half-Open Intervals, Timezones, and Avoiding Column Transformations

Time-based queries appear in nearly every transactional system: fetching orders for a day, finding events for a month, reading logs within an hour window, or paginating by creation timestamp. These predicates can become performance bottlenecks if a query transforms every value of the datetime column, uses incorrect boundaries, or compares incompatible data types. Results can also be wrong when the application does not handle timezones and Daylight Saving Time properly.

In the **Predicates and Expressions** chapter of the **DATABASE_PERFORMANCE** module, this lesson covers writing temporal predicates with half-open intervals, converting local calendar boundaries into accurate points in time, keeping predicates index-friendly, and verifying execution plans. The module builds performance tuning practices grounded in workload measurement, execution plans, statistics, and data access mechanisms. Therefore, a good temporal predicate must simultaneously preserve business semantics, minimize the amount of data read, and work accurately with column precision and timezone rules.

## 1. Why Do Temporal Predicates Need Careful Design?

A datetime column is frequently used to filter by day, hour, month, or a business period. A table may hold millions or billions of rows while a query needs only a single day or a few minutes of data. If the predicate does not align with the index, the DBMS may have to read many pages only to discard most rows.

A temporal predicate must answer accurately:

- At what exact point in time does the interval start?
- Is the end boundary included in the results?
- Which timezone do the timestamps belong to?
- Does the column store an absolute instant or a calendar time without a timezone?
- Is the column's precision seconds, milliseconds, or microseconds?
- Do the application parameters share the same type and conversion rules as the column?
- Does the predicate allow the optimizer to locate a key range in the index?
- Can the query prune unrelated partitions?

Wrong boundaries can omit or duplicate records across consecutive queries. Wrong timezones can shift records into a different business day. Applying functions to a column can prevent the DBMS from effectively using a standard B-tree index. Consequently, performance and correctness must be evaluated together.

## 2. Using Half-Open Intervals [start, end)

A reliable way to express temporal queries is using a half-open interval:

\[
[start,\ end)
\]

This means matching values that satisfy:

- Greater than or equal to the start time.
- Strictly less than the end time.

In SQL:

~~~sql
WHERE created_at >= :start_time
  AND created_at <  :end_time
~~~

This formulation includes `start_time` and excludes `end_time`. When two intervals are adjacent, they can be stitched together without overlapping or missing boundaries:

- First interval: [2026-04-01 00:00, 2026-04-02 00:00)
- Second interval: [2026-04-02 00:00, 2026-04-03 00:00)

A record at exactly 00:00 on April 2 belongs to the second interval, not the first. Every point in time falls into exactly one interval.

### 2.1. Why Shouldn't You End at 23:59:59?

The following pattern is common yet unsafe:

~~~sql
WHERE created_at BETWEEN
      TIMESTAMP '2026-04-01 00:00:00'
  AND TIMESTAMP '2026-04-01 23:59:59'
~~~

BETWEEN is inclusive of both endpoints. This condition can miss records at 23:59:59.500 if the column stores milliseconds, or 23:59:59.999999 if the column stores microseconds. Even if you change the end timestamp to 23:59:59.999999, the query still depends on the precision and rounding behavior of the data type, driver, and DBMS.

Using the start of the next day with a strictly less-than operator avoids guessing the last representable value:

~~~sql
WHERE created_at >= TIMESTAMP '2026-04-01 00:00:00'
  AND created_at <  TIMESTAMP '2026-04-02 00:00:00'
~~~

This is a suitable pattern for contiguous day intervals, provided both bounds are constructed in the proper timezone and column data type.

### 2.2. Why Avoid BETWEEN for Adjacent Intervals?

BETWEEN is equivalent to greater-than-or-equal-to the lower bound and less-than-or-equal-to the upper bound. It fits cases where business rules genuinely require including both boundary values. For contiguous time periods, inclusive upper bounds can cause a boundary record to be counted twice.

When partitioning or querying data by day, hour, or month, half-open intervals are easier to stitch together, easier to paginate, and far less sensitive to timestamp precision.

## 3. Constructing Day Boundaries from the Business Timezone

A calendar day does not always equal an exact 24-hour duration. Days are interpreted according to a business timezone. For example, a daily revenue report in Vietnam typically spans from midnight in **Asia/Ho_Chi_Minh** to midnight the next day in that same timezone.

The workflow should be:

1. Take the calendar date requested by business logic.
2. Identify the business timezone.
3. Construct the start-of-day timestamp in that timezone.
4. Construct the start-of-next-day timestamp in that same timezone.
5. Convert both bounds into the temporal type matching the column and DBMS.
6. Query with greater-than-or-equal-to start and strictly less-than end.

Do not take the start instant and blindly add a fixed 24 hours to derive the next day across all timezones. In regions observing Daylight Saving Time (DST), a local day can be 23 or 25 hours long. Add one calendar day in the timezone and then convert each boundary to its corresponding instant.

### 3.1. Example in Java

~~~java
LocalDate businessDate = LocalDate.of(2026, 4, 1);
ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant startInstant = businessDate
    .atStartOfDay(businessZone)
    .toInstant();

Instant endInstant = businessDate
    .plusDays(1)
    .atStartOfDay(businessZone)
    .toInstant();

PreparedStatement statement = connection.prepareStatement("""
    SELECT order_id, created_at, total
    FROM orders
    WHERE created_at >= ?
      AND created_at < ?
    """);

statement.setTimestamp(1, Timestamp.from(startInstant));
statement.setTimestamp(2, Timestamp.from(endInstant));
~~~

This example illustrates the case where the column is defined by convention to store UTC instants and the driver maps Timestamp compatibly with that convention. JDBC drivers, column types, and session settings can affect conversion behavior. Verify the temporal contract between the application, driver, and DBMS; do not assume all TIMESTAMP columns share identical semantics.

With columns and drivers supporting offset or instant types, you can bind OffsetDateTime or the corresponding type per JDBC and platform documentation. What matters is computing both boundaries in the business timezone first, then binding strongly typed parameters.

### 3.2. Timezones in Stored Data

Distinguish between:

- **Instant:** an absolute point on the timeline.
- **Local date/time:** a calendar date or wall-clock time that cannot pinpoint an instant without a timezone.
- **Offset:** the difference from UTC at a specific instant, e.g., +07:00.
- **Time zone:** historical and future rules for a region, which can change with legislation and DST.

A timestamp without timezone information may simply be wall-clock time by application convention. If multiple services write data in different timezones into the same column without a clear convention, comparisons and reports will easily break.

Establish one consistent convention: store instants in UTC or store local time alongside the required zone/offset metadata. Whichever option you choose, document the rule clearly at application boundaries and query sites.

## 4. Avoiding Column Transformations in Filter Predicates

A query is often written to fetch one day's data by applying a function to every column value:

~~~sql
WHERE DATE(created_at) = :target_date
~~~

Or:

~~~sql
WHERE CAST(created_at AS DATE) = :target_date
~~~

The problem is that a standard B-tree index stores keys by created_at values, whereas the predicate compares the output of DATE(created_at) or CAST. The optimizer may not convert this expression into a search range on the underlying index. The DBMS may have to evaluate the function over many rows and then filter.

A range-based expression is usually much easier to optimize with an index:

~~~sql
WHERE created_at >= :day_start
  AND created_at <  :next_day_start
~~~

When the index is keyed on created_at, the DBMS can seek to the start position and scan up to just before the end bound. This is commonly referred to as a sargable predicate.

Not every function on a column is guaranteed to disable index usage across all DBMSs. Optimizers may rewrite certain expressions or use expression indexes, computed-column indexes, function-based indexes, or equivalent mechanisms. Still, range predicates remain the most portable, controllable choice when filtering contiguous time periods.

### 4.1. Functions on Parameters vs. Functions on Columns

Functions applied to precomputed parameters generally do not hinder searching on the column:

~~~sql
WHERE created_at >= :start_time
  AND created_at <  :end_time
~~~

The application can compute start_time and end_time before sending the SQL. Conversely, if SQL must compute DATE(created_at) for every row, the predicate can struggle to use the base index.

This does not mean you can never use functions in SQL. Determine whether the expression wraps an indexed column, whether the DBMS has a matching expression index, and what the actual execution plan reveals.

### 4.2. Querying by Month

Avoid constructing the end of the month by guessing day counts or attaching an end-of-day time. Compute the first day of the target month and the first day of the next month in the application or via DBMS-supported date arithmetic:

~~~sql
WHERE created_at >= :month_start
  AND created_at <  :next_month_start
~~~

For example, April starts at 2026-04-01 00:00 and ends before 2026-05-01 00:00 in the chosen business timezone. This naturally handles 28-, 29-, 30-, and 31-day months, provided boundaries are constructed cleanly on the calendar.

## 5. Data Types and Implicit Conversions

A predicate can lose index usability or yield wrong results if the two sides of a comparison have different data types and the DBMS must convert one side.

For example, the created_at column has a timestamp type, while the parameter is bound as a plain text string. The DBMS may convert the parameter, convert the column, or apply comparison rules according to its data types and type precedence order.

Prefer:

- Binding parameters with a type matching the column.
- Avoiding passing dates/times as locale-dependent strings.
- Not relying on default session date-parsing settings.
- Avoiding casting the column in the predicate when unnecessary.
- Checking the execution plan to see if casts or conversions cause overhead.
- Explicitly defining timestamp precision and offset/timezone.

For example, with JDBC, instead of concatenating date strings into SQL, use PreparedStatement and bind temporal values constructed from structured date/time types. This reduces formatting bugs, prevents SQL injection, and lets the driver transmit explicit type metadata.

Do not blindly cast every parameter to the column type without understanding the semantics. For example, converting a local timestamp to UTC requires knowing the source timezone. A type-valid cast using the wrong timezone still produces incorrect results.

## 6. Timestamp Precision and Query Boundaries

DBMSs and data types can store varying precisions: seconds, milliseconds, microseconds, or other granularities. Drivers can also round or truncate fractional seconds during parameter binding.

Half-open intervals avoid having to construct a final timestamp at the column's maximum precision. Instead of ending at 23:59:59.999999, use the start of the next day and `<`.

Check for these scenarios:

- The column stores milliseconds while the application sends microseconds.
- The driver rounds values whose precision exceeds the column's definition.
- The DBMS normalizes or truncates fractional parts.
- Parameters generated from application clocks have different precision than source data.
- Two consecutive query intervals share an end/start timestamp, but one uses `<=`, causing duplicate rows.

If using keyset pagination on time, relying solely on created_at may be insufficient when multiple rows share the exact same timestamp. Add a unique key as a tiebreaker for deterministic ordering, e.g.:

~~~sql
WHERE created_at < :last_created_at
   OR (created_at = :last_created_at AND order_id < :last_order_id)
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
~~~

The pagination predicate must match the sort direction and key types. With a multi-column index, an ordering of (created_at DESC, order_id DESC) can support this query pattern depending on the DBMS and execution plan.

## 7. Index Design for Temporal Predicates

A sargable temporal predicate is only one part of access design. You must examine the other predicates in the workload.

Example:

~~~sql
SELECT order_id, created_at, total
FROM orders
WHERE tenant_id = :tenant
  AND status = :status
  AND created_at >= :start_time
  AND created_at <  :end_time
ORDER BY created_at DESC;
~~~

A candidate B-tree index could be:

~~~sql
CREATE INDEX idx_orders_tenant_status_created
ON orders (tenant_id, status, created_at DESC);
~~~

Rationale:

- tenant_id and status have equality predicates.
- created_at has a range predicate.
- created_at also supports result ordering within the tenant/status prefix.
- The DBMS can read only the relevant key slice instead of scanning the entire table.

Column order should be driven by workload, selectivity, and other queries. If many queries filter only by tenant_id and a created_at range without status, an index on (tenant_id, created_at) may fit that group better. Do not add every column permutation; measure query frequency and read/write overhead.

### 7.1. Temporal Column First or Trailing?

If queries filter solely on a created_at range across the entire table, an index starting with created_at usually provides a direct search path. If queries filter by equality on tenant_id first and then time, an index on (tenant_id, created_at) typically aligns with the leading prefix.

If the temporal column sits behind an unfiltered column, the search range can be much wider or non-contiguous. Check leftmost-prefix rules, rows read, and which predicates actually become index conditions in the plan.

### 7.2. Covering Indexes

If a query only needs a few columns, you can consider INCLUDE columns or DBMS covering mechanisms to reduce table lookups. However, covering columns widen the index and increase write overhead. For large payload columns, do not include them just to save a few table lookups if the gain is negligible.

## 8. Temporal Predicates and Partition Pruning

Large tables are often partitioned by time—for example, monthly or daily. Queries with clear range predicates on the partition key can allow the DBMS to skip partitions outside the target range.

Example `events` table partitioned by created_at:

~~~sql
SELECT event_id, event_type
FROM events
WHERE created_at >= :start_time
  AND created_at <  :end_time;
~~~

If parameter boundaries are compatible with the partition key, the DBMS can access only the partitions intersecting that range. This is partition pruning.

If the predicate is written as:

~~~sql
WHERE DATE(created_at) = :target_date
~~~

pruning effectiveness may degrade or depend on whether the DBMS can infer boundaries from the expression. Direct predicates on the partition key are usually far easier to optimize.

Inspect the execution plan to verify how many partitions are accessed. Not all DBMSs prune identically; some support compile-time (static) pruning, while others also perform runtime pruning based on parameter values. Parameter types and expressions can influence the outcome.

## 9. Aggregating by Day While Still Filtering by Range

Sometimes an application needs to group data by day or month. In such cases, applying a time conversion in SELECT or GROUP BY makes sense, while WHERE should still restrict the read window using a range predicate first.

Example:

~~~sql
SELECT DATE(created_at) AS order_day, COUNT(*)
FROM orders
WHERE created_at >= :start_time
  AND created_at <  :end_time
GROUP BY DATE(created_at)
ORDER BY order_day;
~~~

Here, the WHERE clause bounds the rows read. The DATE function is used to group the results. The daily grouping must align with the business timezone. If created_at stores UTC instants while reporting uses Vietnam local time, grouping by DATE(created_at) in UTC may assign records to the wrong local day.

Some DBMSs support timezone conversion expressions in GROUP BY or data types with dedicated timezone semantics. Convert instants to the business timezone before extracting the calendar date, and verify that grouping does not interfere with index-friendly filtering.

## 10. Timezones and Daylight Saving Time (DST)

DST is a common source of bugs when calculating time intervals via fixed addition. In regions observing Daylight Saving Time, local clocks can skip forward an hour or repeat an hour. Consequently:

- A calendar day can be 23 or 25 hours long.
- A local wall-clock hour may not exist when clocks spring forward.
- A local wall-clock hour may occur twice when clocks fall back.
- A region's UTC offset can change over time due to legislation.

If business logic relies on local calendar days, use a timezone database library to calculate start-of-day and start-of-next-day. Never hardcode a fixed offset for all dates if a region observes DST or its rules can change.

Example using ZoneId in Java:

~~~java
LocalDate date = LocalDate.of(2026, 11, 1);
ZoneId zone = ZoneId.of("America/New_York");

Instant start = date.atStartOfDay(zone).toInstant();
Instant end = date.plusDays(1).atStartOfDay(zone).toInstant();
~~~

This example illustrates generating day boundaries for a zone. Whether a specific date observes DST depends on the year and zone. The date/time library handles zone rules rather than assuming every day is always 24 hours.

If the application needs to query a local time range that can be ambiguous or non-existent, business rules must define how to handle it: choosing the earlier/later offset, rejecting the input, or requiring the user to specify an offset. A unique instant cannot be derived from an ambiguous local date-time in those cases.

## 11. Distinguishing Event Time vs. Record Time

A table may store multiple timestamps:

- occurred_at: when the event actually happened.
- created_at: when the record was inserted into the system.
- received_at: when the system received the event.
- processed_at: when processing completed.
- business_date: business date on the local calendar.

Do not use them interchangeably. An event might occur on an offline device and be uploaded hours later. If reporting by occurrence time, filtering on created_at yields different results. If measuring processing SLA, compare received_at against processed_at.

When designing indexes, choose the right temporal column for the business question. An index on created_at does not automatically help queries filtering on occurred_at. If an important workload requires both time dimensions, measure and design for each query pattern.

## 12. End-to-End Example: Fetching Orders for a Local Day

Suppose a system stores created_at as UTC instants by convention. A user requests orders for 2026-04-01 in the Asia/Ho_Chi_Minh timezone.

### Step 1: Identify Date and Timezone

The input date is 2026-04-01. The business timezone is Asia/Ho_Chi_Minh. Do not take the UTC date directly, because the local date can differ from the UTC date.

### Step 2: Construct Both Boundaries

Compute local midnight of the chosen date and local midnight of the next date, then convert both to instants. For Vietnam, the current offset is UTC+07:00; the application should still use the zone name rather than hardcoding the offset if it must reflect zone rules over time.

### Step 3: Bind Typed Parameters

Do not concatenate date strings into SQL. Use a PreparedStatement and bind both instants in a way compatible with the column type and JDBC driver.

### Step 4: Write the Half-Open Predicate

~~~sql
SELECT order_id, created_at, total
FROM orders
WHERE tenant_id = :tenant_id
  AND created_at >= :start_instant
  AND created_at <  :end_instant
ORDER BY created_at DESC;
~~~

### Step 5: Verify Index and Execution Plan

If the workload always filters by tenant_id followed by a created_at range, an index on (tenant_id, created_at) is a candidate to evaluate. Use EXPLAIN to check whether an appropriate range scan occurs, whether an extra sort is needed, and how many rows are read.

### Step 6: Verify Boundary Results

Create or locate records at exact start, immediately before end, and at exact end. Expected outcomes:

- The record at start is included.
- The record immediately before end is included if valid within the data type and precision.
- The record at exact end is excluded; it belongs to the next day.

### Step 7: Measure Under Representative Workload

Compare p50, p95, p99 latency, rows read, I/O, CPU, and execution plans across multiple tenants or dates with varying data volumes. Do not measure a single low-volume day and conclude the index fits every day.

## 13. Troubleshooting Workflow for Slow or Incorrect Temporal Predicates

When a temporal query is slow or returns incorrect data, follow this sequence:

1. **Verify semantics:** does the query ask for an instant, local date, or wall-clock time? What is the business timezone?
2. **Inspect column type:** timestamp with/without timezone, date, datetime, or DBMS-specific type?
3. **Check precision:** do the column and driver preserve milliseconds, microseconds, or another granularity?
4. **Check boundaries:** does it use >= start and < end, or can an endpoint be double-counted?
5. **Check conversions:** is a function or CAST applied to the column? Do parameters match the column type?
6. **Inspect the execution plan:** does the predicate become an index range condition or trigger partition pruning?
7. **Check row counts:** are estimated rows close to actual rows? Is the query range selective?
8. **Check the index:** does column order match equality predicates, range predicates, and ORDER BY?
9. **Check workload impact:** did CPU, I/O, lock waits, pages read, and latency percentiles change?
10. **Test thoroughly:** compare old and new predicates on representative data and confirm semantic equivalence.

When modifying predicates, test data around boundary timestamps, DST transition days, month starts/ends, and high-precision intervals. A fast query that drops records at the end of the day is not a valid optimization.

## 14. Common Mistakes

- **Using BETWEEN for adjacent date intervals.** Inclusive bounds can duplicate records at boundaries.
- **Using 23:59:59 as end-of-day.** This depends on timestamp precision and can drop fractional-second records.
- **Applying DATE or CAST to the column in WHERE.** Predicates may fail to leverage standard indexes.
- **Adding a fixed 24 hours to find the next day.** Local days in DST regions can be 23 or 25 hours long.
- **Using a fixed offset instead of a business timezone.** Regional rules can change over time.
- **Binding timestamps as strings.** Session formatting and locale settings can cause wrong or inconsistent conversions.
- **Ignoring column and driver precision.** Rounding or truncation can alter boundary results.
- **Grouping by UTC dates when business logic expects local dates.** Report outputs can shift by a day.
- **Index prefix mismatches.** Placing the datetime column in the wrong index position can widen the scan.
- **Testing speed without testing boundary data.** Performance must go hand in hand with correctness.

## 15. Temporal Predicate Design Checklist

- [ ] Identified whether the query requires an instant, calendar date, or local time.
- [ ] Identified the business timezone and the column's storage convention.
- [ ] Constructed boundaries using proper calendar arithmetic and timezone database.
- [ ] Used half-open intervals >= start and < end for contiguous ranges.
- [ ] Avoided end-of-day constants based on 23:59:59 or assumed precision.
- [ ] Avoided transforming the column in WHERE when a range predicate can be used.
- [ ] Bound parameters with compatible data types.
- [ ] Checked timestamp precision and driver rounding behavior.
- [ ] Verified range scan and partition pruning in the execution plan.
- [ ] Aligned index column order with equality predicates, range predicates, and ORDER BY.
- [ ] Tested DST transition days, month boundaries, and exact boundary timestamps.
- [ ] Confirmed no rows are dropped or duplicated.
- [ ] Re-measured latency, rows read, I/O, and percentiles under representative load.

## 16. Key Principles to Remember

Temporal predicates should express business intervals accurately while preserving efficient data access. Half-open intervals >= start and < end let you stitch consecutive periods together without overlapping or missing boundaries, while avoiding guessing the last representable timestamp precision.

Compute day boundaries in the business timezone, handle DST with a proper date/time library, bind strongly typed parameters, and avoid applying functions to columns in filter predicates whenever a direct range works. Then read the execution plan to verify range scans or partition pruning, measure row counts and I/O, and validate boundary values. A well-designed temporal predicate returns the right data while helping the DBMS read only the data it truly needs.
