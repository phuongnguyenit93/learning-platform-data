# Querying Overlapping Time Intervals and Validity Ranges in SQL

> **Module:** Database SQL  
> **Chapter:** Query Patterns  
> **Lesson:** Querying Overlapping Time Intervals and Validity Ranges

In many systems, data not only records **when an event happened** but also **during which time interval a status, price, access permission, or booking is valid**. For example: a meeting room is booked from 10:00 to 12:00, a contract is effective from January 1 until before July 1, a product price applies from one date until a new price sheet takes effect, or which department an employee belonged to on a reporting date.

Seemingly simple questions like “do two intervals overlap?” often break at **equal boundaries**, **inclusive vs. exclusive endpoints**, **`NULL` representing infinity**, **`DATE`/`TIMESTAMP` types**, **time zones**, and **overlapping validity records**. This lesson walks through reusable SQL patterns while clarifying differences across database engines.

---

## 1. Learning Objectives

After this lesson, you will be able to:

- Represent a time interval by **start time** and **end time**, distinguishing open vs. closed bounds.
- Write SQL predicates that detect **overlapping intervals** using exact inequalities.
- Distinguish **overlapping**, **touching**, **point containment**, **interval containment**, **before/after**, and **empty intervals**.
- Use the **half-open `[start, end)`** convention to avoid double-counting or false conflicts at boundaries.
- Handle **`valid_from`/`valid_to`**, open-ended current intervals without an expiration date, and `NULL` values.
- Write **as-of** validity queries: finding the exact price, status, or attribute version effective at an event's timestamp.
- Detect **overlapping validity intervals** for the same entity; understand why syntactically valid SQL can still produce duplicate rows.
- Compute the **intersection of two intervals**, overlap duration, gaps between intervals, and merged adjacent/overlapping intervals.
- Evaluate **concurrent booking** scenarios and recognize why a pre-`INSERT` `SELECT` check alone does not prevent race conditions.
- Recognize differences across PostgreSQL range types, SQL Server system-versioned temporal tables, Oracle, MySQL, and SQLite.
- Design test suites covering equal boundaries, empty intervals, `NULL`, DST, invalid data, and large row volumes.

## 2. Understanding a Time Interval Properly

A time interval is described by two endpoints:

~~~text
start_time ---------------------- end_time
~~~

However, two endpoints alone are not enough. You must specify **whether each endpoint belongs to the interval**.

In mathematics, we write:

| Notation | Meaning | Example for 10:00 to 12:00 |
|---|---|---|
| **[a, b]** | Closed: includes both endpoints | Both 10:00 and 12:00 belong to the interval |
| **[a, b)** | Half-open: includes start, excludes end | 10:00 belongs; 12:00 does not |
| **(a, b]** | Half-open: excludes start, includes end | 10:00 does not belong; 12:00 does |
| **(a, b)** | Open: excludes both endpoints | Neither 10:00 nor 12:00 belongs |

In most scheduling, validity, and versioning applications, the cleanest choice is the **half-open interval `[start, end)`**.

### 2.1. Why Is `[start, end)` Usually the Best Default?

Suppose a meeting room has two back-to-back bookings:

~~~text
Booking A: [10:00, 12:00)
Booking B: [12:00, 14:00)
~~~

The two bookings **touch at 12:00** yet **do not overlap**, because Booking A is no longer in effect at 12:00. Therefore, the room can be used back-to-back with zero double-booked minutes.

If represented as **[10:00, 12:00]** and **[12:00, 14:00]**, both include the exact instant 12:00; mathematically, they intersect at a point. That is usually undesirable for booking systems.

With half-open intervals, length is also natural:

\[
\operatorname{duration}([s,e))=e-s
\]

and two adjacent intervals combine into one without double-counting:

\[
[10,12)\cup[12,14)=[10,14)
\]

### 2.2. Conventions Must Be Consistent

No single rule fits every domain. A contract may state “through the end of December 31”, while database columns store exact timestamps. Sometimes legal rules require including the exact closing instant. Model that explicitly when needed.

**Core principle:** a SQL predicate cannot be correct if the author has not decided which endpoint is inclusive and which is exclusive.

## 3. Sample Data: Room Booking Schedule

Suppose we have a table **`lich_dat_phong`**:

~~~sql
CREATE TABLE lich_dat_phong (
    ma_lich INTEGER PRIMARY KEY,
    ma_phong VARCHAR(20) NOT NULL,
    bat_dau TIMESTAMP NOT NULL,
    ket_thuc TIMESTAMP NOT NULL,
    trang_thai VARCHAR(20) NOT NULL,
    CONSTRAINT ck_khoang_duong
        CHECK (bat_dau < ket_thuc)
);
~~~

The example uses `TIMESTAMP` for readability. In real multi-timezone systems, choose a type storing **absolute instants** appropriate to your DBMS rather than assuming every `TIMESTAMP` carries time zone information.

Hypothetical data, each interval following **`[bat_dau, ket_thuc)`**:

| ma_lich | ma_phong | bat_dau | ket_thuc | trang_thai |
|---:|---|---|---|---|
| 101 | A | 2026-04-10 10:00 | 2026-04-10 12:00 | CONFIRMED |
| 102 | A | 2026-04-10 12:00 | 2026-04-10 14:00 | CONFIRMED |
| 103 | A | 2026-04-10 15:00 | 2026-04-10 17:00 | CONFIRMED |
| 104 | A | 2026-04-11 09:00 | 2026-04-11 11:00 | CANCELLED |
| 201 | B | 2026-04-10 11:00 | 2026-04-10 13:00 | CONFIRMED |
| 202 | B | 2026-04-10 14:00 | 2026-04-10 16:00 | CONFIRMED |

Across all booking examples, only **`CONFIRMED`** records hold the room. **`CANCELLED`** records may remain for audit/history lookup without causing conflicts.

A typical question:

> Is room A available from **11:30 to 12:30** on 2026-04-10?

The requested interval **[11:30, 12:30)** overlaps both booking 101 **[10:00,12:00)** and booking 102 **[12:00,14:00)**. That is **two conflicts**, not one.

## 4. The Most Important Formula: Overlapping Half-Open Intervals

Given two valid intervals:

~~~text
A = [a_start, a_end)
B = [b_start, b_end)
~~~

with:

~~~text
a_start < a_end
b_start < b_end
~~~

The necessary and sufficient condition for a **non-empty intersection** is:

\[
a_{\text{start}} < b_{\text{end}}
\quad\land\quad
b_{\text{start}} < a_{\text{end}}
\]

In SQL:

~~~sql
a.bat_dau < b.ket_thuc
AND b.bat_dau < a.ket_thuc
~~~

When checking a new interval **[new_start, new_end)** against stored rows:

~~~sql
bat_dau < :new_end
AND :new_start < ket_thuc
~~~

The strict **`<`** is decisive. If two intervals only **touch** at one point, the overlap condition must evaluate to `FALSE`.

### 4.1. Why Does This Formula Work?

Two intervals **do not overlap** when they sit disjointly:

~~~text
A ends before or right when B begins:
a_end <= b_start

OR

B ends before or right when A begins:
b_end <= a_start
~~~

That is:

\[
\text{no overlap}
=
(a_{\text{end}}\le b_{\text{start}})
\lor
(b_{\text{end}}\le a_{\text{start}})
\]

Negating via De Morgan's law, assuming finite valid start/end values:

\[
\text{overlap}
=
(a_{\text{end}}>b_{\text{start}})
\land
(b_{\text{end}}>a_{\text{start}})
\]

Equivalently:

~~~sql
a.bat_dau < b.ket_thuc
AND b.bat_dau < a.ket_thuc
~~~

### 4.2. Diagram of Cases

~~~text
A = [10:00----------12:00)

B1 =      [11:00-----------13:00)   OVERLAP
B2 =                   [12:00---14:00)  TOUCHING, NO OVERLAP
B3 = [08:00--10:00)                    TOUCHING, NO OVERLAP
B4 = [08:00----------------15:00)       B CONTAINS A, OVERLAP
B5 =         [10:30--11:00)            B INSIDE A, OVERLAP
B6 =                           [13:00--14:00) NO OVERLAP
~~~

Just two inequalities cover every form of overlap: partial overlap, containment, enclosure, and exact match. There is no need to enumerate cases with multiple `OR` branches.

## 5. SQL Query to Find Overlapping Bookings

For room A and the new interval `[11:30, 12:30)`:

~~~sql
SELECT
    ma_lich,
    ma_phong,
    bat_dau,
    ket_thuc
FROM lich_dat_phong
WHERE ma_phong = 'A'
  AND trang_thai = 'CONFIRMED'
  AND bat_dau < ?
  AND ? < ket_thuc
ORDER BY bat_dau, ma_lich;
~~~

Bind parameters in order:

1. **`new_end = 2026-04-10 12:30`**.
2. **`new_start = 2026-04-10 11:30`**.

Result:

| ma_lich | bat_dau | ket_thuc |
|---:|---|---|
| 101 | 10:00 | 12:00 |
| 102 | 12:00 | 14:00 |

If your DBMS/driver supports named parameters, the intent reads even more clearly:

~~~sql
WHERE ma_phong = :room_id
  AND trang_thai = 'CONFIRMED'
  AND bat_dau < :new_end
  AND :new_start < ket_thuc
~~~

**`:...` is merely a parameter placeholder syntax of a tool/driver or framework**, not universal SQL syntax across all DBMSs. Standard JDBC typically uses **`?`**.

### 5.1. Availability Check Query

If you only need to know **whether any conflict exists**, use `EXISTS`:

~~~sql
SELECT CASE
    WHEN EXISTS (
        SELECT 1
        FROM lich_dat_phong l
        WHERE l.ma_phong = ?
          AND l.trang_thai = 'CONFIRMED'
          AND l.bat_dau < ?
          AND ? < l.ket_thuc
    )
    THEN 'CO_XUNG_DOT'
    ELSE 'TRONG'
END AS tinh_trang;
~~~

Parameters are room, `new_end`, and `new_start`. `EXISTS` does not have to count every conflicting booking just to detect that at least one exists.

**However, checking availability with `SELECT` does not by itself prevent two concurrent transactions from double-booking.** The concurrency section analyzes this in detail.

## 6. Overlap Boundary Test Matrix

Hold interval A as **`[10:00,12:00)`**. All B intervals are valid unless noted otherwise:

| Interval B | Overlap Result | Reason |
|---|---|---|
| `[09:00,10:00)` | No | Ends right as A starts |
| `[09:00,10:01)` | Yes | Shares one minute |
| `[10:00,11:00)` | Yes | B starts right at A's start |
| `[11:00,12:00)` | Yes | B lies inside A |
| `[11:30,12:30)` | Yes | Partial overlap |
| `[12:00,13:00)` | No | Touches A's end |
| `[12:01,13:00)` | No | B starts after A |
| `[09:00,13:00)` | Yes | B contains A |
| `[10:00,12:00)` | Yes | Identical intervals |
| `[11:00,11:00)` | Invalid under positive-length policy | Start = end |
| `[13:00,12:00)` | Invalid | Start > end |

In production test suites, include **exact boundary**, **immediately before boundary**, **immediately after boundary**, **identical intervals**, and **disjoint intervals**. “Immediately before” may be a microsecond or nanosecond depending on data type precision; do not hardcode “minus one millisecond” across engines with differing resolution.

## 7. Why BETWEEN Is Usually Unsuitable for Overlap Checks

A frequently seen predicate:

~~~sql
WHERE :new_start BETWEEN bat_dau AND ket_thuc
~~~

This asks “does the **start point** of the new interval fall inside the old interval?”, not whether the two intervals overlap in general.

For example:

~~~text
Old booking: [10:00,12:00)
New booking: [09:00,13:00)
~~~

The new booking **completely encloses** the old booking, so they definitely overlap. Yet `new_start = 09:00` does not lie inside the old booking, causing the query above to miss the conflict.

Another attempt:

~~~sql
WHERE bat_dau BETWEEN :new_start AND :new_end
~~~

likewise fails when the old booking encloses the new booking.

### 7.1. BETWEEN Typically Includes Both Endpoints

Under standard semantics:

~~~sql
x BETWEEN a AND b
~~~

is equivalent to:

~~~sql
x >= a AND x <= b
~~~

This easily causes boundary bugs with the **`[start,end)`** convention. For instance, `12:00` is outside `[10:00,12:00)` yet `BETWEEN 10:00 AND 12:00` evaluates to `TRUE`.

To test whether a point **`t`** lies in a half-open interval, use:

~~~sql
bat_dau <= :t
AND :t < ket_thuc
~~~

To test whether **two intervals overlap**, use:

~~~sql
a.bat_dau < b.ket_thuc
AND b.bat_dau < a.ket_thuc
~~~

**`BETWEEN` is not inherently wrong**; it fits discrete values and closed intervals inclusive of both bounds. The bug is applying a point-containment test to an interval-overlap problem, or forgetting that the upper bound is inclusive.

## 8. Overlapping, Touching, and Preceding Relations

Given `A = [a_start,a_end)` and `B = [b_start,b_end)`, assuming positive-length intervals:

| Relation | Condition |
|---|---|
| Truly overlaps | `a_start < b_end AND b_start < a_end` |
| A precedes or touches B | `a_end <= b_start` |
| A strictly precedes B with a gap | `a_end < b_start` |
| A touches B on the left | `a_end = b_start` |
| B touches A on the left | `b_end = a_start` |
| A equals B | `a_start = b_start AND a_end = b_end` |
| A completely contains B | `a_start <= b_start AND b_end <= a_end` |
| A lies completely inside B | `b_start <= a_start AND a_end <= b_end` |
| A contains instant `t` | `a_start <= t AND t < a_end` |

A query finding bookings **immediately adjacent** to a given booking can use:

~~~sql
WHERE a.ket_thuc = b.bat_dau
   OR b.ket_thuc = a.bat_dau
~~~

This matches **touching boundaries**, not overlaps. Never substitute it for the overlap predicate when detecting booking conflicts.

### 8.1. Overlapping Without Full Containment

If you need “two intervals partially overlap, with neither fully containing the other”, combine the overlap predicate with negations of the containment conditions. Also verify what “partial overlap” means in your report: some systems treat **identical intervals** as overlap, while others exclude exact matches.

### 8.2. Equal Start Times

Two intervals `[10:00,12:00)` and `[10:00,11:00)` **overlap** because both contain all instants from 10:00 up to before 11:00. The **`<`** in the overlap formula does not exclude all equal endpoints; it only excludes **one interval ending right as the other begins**.

## 9. Validating Intervals Before Comparing

The overlap formula in Section 4 assumes:

~~~text
start_time < end_time
~~~

If empty intervals **`[t,t)`** are permitted, the formula requires care. For empty `A = [11:00,11:00)` and `B = [10:00,12:00)`:

~~~text
a_start < b_end  -> TRUE
b_start < a_end  -> TRUE
~~~

Both inequalities evaluate to `TRUE` even though interval A **contains zero points**. Thus, the simple formula equals non-empty overlap only when **both intervals are valid and non-empty**.

### 9.1. Common Policy: Forbid Empty Intervals

For bookings, prices, and contracts with positive duration, declare:

~~~sql
CHECK (bat_dau < ket_thuc)
~~~

and enforce **`NOT NULL`** on both columns. When validating a new booking request, also check:

~~~text
new_start < new_end
~~~

before searching for conflicts.

### 9.2. If Business Rules Allow Empty Intervals

Define what an empty interval means: should an instantaneous event be modeled as a **single timestamp** instead of `start = end`?

If you must store `[t,t)` as a zero-duration interval, guard the overlap check with:

~~~sql
a.bat_dau < a.ket_thuc
AND b.bat_dau < b.ket_thuc
AND a.bat_dau < b.ket_thuc
AND b.bat_dau < a.ket_thuc
~~~

Do not conflate an **event at instant `t`** with an **empty interval**. They have different data rules.

### 9.3. CHECK Constraints and NULL

In many DBMSs, `CHECK` does not reject an expression that evaluates to `UNKNOWN` the way it rejects `FALSE`. If `bat_dau` or `ket_thuc` is `NULL`, `bat_dau < ket_thuc` evaluates to `UNKNOWN`, failing to guarantee both values exist.

Hence, if intervals must be finite and non-empty, combine:

~~~sql
bat_dau TIMESTAMP NOT NULL,
ket_thuc TIMESTAMP NOT NULL,
CHECK (bat_dau < ket_thuc)
~~~

If `NULL` in `ket_thuc` represents infinity, use a different constraint as shown next.

## 10. Validity Intervals: `valid_from` and `valid_to`

In pricing, access control, tax rates, or attribute history tables, we commonly use:

~~~text
valid_from
valid_to
~~~

Recommended convention:

~~~text
[valid_from, valid_to)
~~~

A record applies at timestamp **`:as_of`** when:

~~~sql
valid_from <= :as_of
AND :as_of < valid_to
~~~

Example price history for product P01:

| ma_phien_ban | ma_san_pham | gia | valid_from | valid_to |
|---:|---|---:|---|---|
| 1 | P01 | 100000 | 2026-01-01 | 2026-02-01 |
| 2 | P01 | 120000 | 2026-02-01 | 2026-03-15 |
| 3 | P01 | 110000 | 2026-03-15 | NULL |

When `NULL` in `valid_to` means **no expiration date yet**, the price versions span:

~~~text
[2026-01-01, 2026-02-01)
[2026-02-01, 2026-03-15)
[2026-03-15, +infinity)
~~~

At **`2026-02-01 00:00`**, version 1 expires and version 2 takes effect. This convention prevents two prices from applying at the exact boundary instant.

### 10.1. As-Of Query

~~~sql
SELECT
    ma_san_pham,
    gia
FROM lich_su_gia
WHERE ma_san_pham = 'P01'
  AND valid_from <= :as_of
  AND (
      valid_to > :as_of
      OR valid_to IS NULL
  );
~~~

If `:as_of = 2026-02-01`, the expected result is **price 120000**.

If `:as_of = 2026-04-01`, the result is **price 110000** from the current open-ended record.

### 10.2. Use Boundary Operators Consistently

If you write:

~~~sql
valid_from <= :as_of
AND :as_of <= valid_to
~~~

against half-open interval data, on the boundary `2026-02-01` two price versions match simultaneously. Joining against an order placed at that boundary produces **two price rows**, potentially inflating totals or picking the wrong price.

**Strict `<` on the upper bound is a business rule, not an optional detail.**

## 11. NULL in End Dates: Infinity or Missing Data?

A **`valid_to NULL`** column has at least two possible interpretations:

1. **Infinite future:** no expiration date has been set for the record.
2. **Unknown value:** the source hasn't provided an end date yet; it's uncertain whether the interval is still active.

These two meanings are completely different. SQL does not automatically treat `NULL` as infinity.

### 11.1. When NULL Means +infinity

Point-in-time validity lookup:

~~~sql
valid_from <= :t
AND (valid_to IS NULL OR :t < valid_to)
~~~

Two intervals may both be open-ended:

~~~sql
a.bat_dau < b.ket_thuc
AND b.bat_dau < a.ket_thuc
~~~

would yield `UNKNOWN` if either `b.ket_thuc` or `a.ket_thuc` is `NULL`. Extend the logic:

~~~sql
(a.ket_thuc IS NULL OR b.bat_dau < a.ket_thuc)
AND
(b.ket_thuc IS NULL OR a.bat_dau < b.ket_thuc)
~~~

This is the overlap predicate for two **`[start,end)`** intervals where **`end NULL` means `+infinity`**, assuming **`start` values are `NOT NULL`** and any non-NULL `end` satisfies **`end > start`**. Adapt table/column names to your schema.

### 11.2. Conflict Formula Against a Finite New Interval

If existing rows allow `ket_thuc NULL = infinity`, while the new interval `[new_start,new_end)` is finite and non-empty:

~~~sql
existing.bat_dau < :new_end
AND
(
    existing.ket_thuc IS NULL
    OR :new_start < existing.ket_thuc
)
~~~

If the new interval itself can also be open-ended, add the guard on `:new_end`:

~~~sql
(:new_end IS NULL OR existing.bat_dau < :new_end)
AND
(existing.ket_thuc IS NULL OR :new_start < existing.ket_thuc)
~~~

Notice the symmetry: each side checks whether **one interval's start** precedes **the other interval's end**.

### 11.3. When NULL Means Unknown Data

Never treat `NULL` as infinity automatically. A record missing `valid_to` may need a status like **`DANG_CHO_BO_SUNG`**, exclusion from validity reports, or a data quality flag.

In schema design, add **`is_open_ended`**, **`status`**, or explicit rules to avoid overloading `NULL` with two incompatible meanings.

### 11.4. Far-Future Sentinel Dates

Some systems store **`9999-12-31`** instead of `NULL`. That permits direct inequality comparisons, yet introduces problems:

- Maximum representable dates vary across types and DBMSs.
- That date is not truly **`+infinity`**.
- Date arithmetic expressions can overflow.
- Reports may display the dummy date as if it were a real business date.

If using a sentinel, document it as a technical marker and handle it uniformly across the entire stack. PostgreSQL provides range types and dedicated `infinity` literals; avoid inventing sentinels when a cleaner representation exists.

## 12. Open Lower Bounds: Valid from Infinite Past

Some systems allow:

~~~text
valid_from NULL => valid from -infinity
valid_to NULL   => valid until +infinity
~~~

Under that dual-NULL convention, a record applies at `:t` when:

~~~sql
(valid_from IS NULL OR valid_from <= :t)
AND
(valid_to IS NULL OR :t < valid_to)
~~~

Two such intervals overlap if:

~~~sql
(a.valid_to IS NULL
    OR b.valid_from IS NULL
    OR b.valid_from < a.valid_to)
AND
(b.valid_to IS NULL
    OR a.valid_from IS NULL
    OR a.valid_from < b.valid_to)
~~~

This assumes each interval is valid and non-empty under the infinite-bounds convention; separately guard cases where both bounds are `NULL` or finite bounds are inverted.

**Do not allow `NULL` in `valid_from` unless the design permits it.** Most SCD Type 2 tables require a non-NULL `valid_from` and allow `NULL` only on `valid_to`.

## 13. Checking Whether One Interval Completely Contains Another

Sometimes you need not just partial overlap, but whether a smaller interval is **fully contained** inside a larger one.

For finite `A = [a_start,a_end)` and `B = [b_start,b_end)`:

~~~sql
a_start <= b_start
AND
b_end <= a_end
~~~

`TRUE` means **A contains B**.

Policy example: a meeting must fit within a work shift:

~~~sql
ca.bat_dau <= hop.bat_dau
AND
hop.ket_thuc <= ca.ket_thuc
~~~

Using **`<=`** allows the two intervals to **start at the same time** or **end at the same time**. That does not contradict the exclusive upper bound: `[10:00,12:00)` still completely contains `[10:00,12:00)`.

If `end NULL` means infinity, containment logic must handle infinity explicitly rather than comparing directly with `NULL`.

## 14. Interval Intersection and Overlap Duration

When two finite intervals overlap, their intersection is:

\[
[\max(a_{\text{start}},b_{\text{start}}),
  \min(a_{\text{end}},b_{\text{end}}))
\]

Example:

~~~text
A = [10:00, 13:00)
B = [11:30, 15:00)

Intersection = [11:30, 13:00)
Overlap duration = 1 hour 30 minutes
~~~

### 14.1. SQL to Compute Intersection Bounds

In DBMSs supporting **`GREATEST`/`LEAST`** on date/time types:

~~~sql
SELECT
    GREATEST(a.bat_dau, b.bat_dau) AS giao_tu,
    LEAST(a.ket_thuc, b.ket_thuc) AS giao_den
FROM lich_a a
JOIN lich_b b
    ON a.bat_dau < b.ket_thuc
   AND b.bat_dau < a.ket_thuc;
~~~

Here, every joined row is **an overlapping pair**. Compute duration only when the intersection truly exists and bounds are valid.

**Portability:** PostgreSQL, MySQL, and many Oracle versions have `GREATEST`/`LEAST`; SQL Server added `GREATEST`/`LEAST` in newer versions—do not assume older SQL Server versions support them. Verify `NULL` behavior and exact data types.

### 14.2. Using CASE for Broad Compatibility

~~~sql
CASE
    WHEN a.bat_dau >= b.bat_dau THEN a.bat_dau
    ELSE b.bat_dau
END AS giao_tu,

CASE
    WHEN a.ket_thuc <= b.ket_thuc THEN a.ket_thuc
    ELSE b.ket_thuc
END AS giao_den
~~~

This assumes **all four endpoints are `NOT NULL`**. If `end NULL` means `+infinity`, handle it explicitly: if one end is infinite, the intersection takes the finite end; if both are infinite, the intersection is also infinite.

### 14.3. Computing Overlap Duration

Formula:

\[
\operatorname{duration} =
\max\left(0,\min(a_e,b_e)-\max(a_s,b_s)\right)
\]

Timestamp subtraction differs widely across engines:

- **PostgreSQL:** subtracting two `timestamp`/`timestamptz` values yields an `interval`, convertible to seconds via `EXTRACT(EPOCH FROM ...)`.
- **SQL Server:** `DATEDIFF` or `DATEDIFF_BIG` with a unit; remember `DATEDIFF` counts boundary crossings and can differ from exact duration if the unit is too coarse.
- **MySQL:** `TIMESTAMPDIFF` with an appropriate unit; verify time zones and types.
- **Oracle:** `DATE - DATE` yields days; `TIMESTAMP - TIMESTAMP` yields an interval, depending on type.
- **SQLite:** date/time functions such as `julianday` or `unixepoch` depending on storage format; mind precision.

Never use **`DATEDIFF(day, ...)`** to compute exact fractional working days for hour/minute intervals, as it counts midnight crossings rather than hours divided by 24.

## 15. Filtering Intervals That Intersect a Reporting Period

Suppose you want bookings with any portion falling on **2026-04-10**.

Reporting day convention:

~~~text
[2026-04-10 00:00, 2026-04-11 00:00)
~~~

Query:

~~~sql
SELECT ma_lich, ma_phong, bat_dau, ket_thuc
FROM lich_dat_phong
WHERE trang_thai = 'CONFIRMED'
  AND bat_dau < :report_end
  AND :report_start < ket_thuc;
~~~

With `report_start` = midnight 04/10 and `report_end` = midnight 04/11, the query finds every booking intersecting that day, including bookings that started on 04/09 and continued into 04/10.

### 15.1. Mistake: Filtering Only by Start Time

~~~sql
WHERE bat_dau >= :report_start
  AND bat_dau < :report_end
~~~

finds only bookings that **started** on the reporting day. It misses a booking starting the previous evening and ending the next morning.

Two distinct requirements:

- **Bookings starting on that day:** filter `bat_dau`.
- **Bookings active for any duration on that day:** use the overlap predicate.

### 15.2. Billing by Overlapping Duration

If a contract bills hourly and a booking spans multiple days, attributing the entire charge to the start date can be wrong. Instead:

1. Find all bookings overlapping the reporting period.
2. Compute **`giao_tu, giao_den`**.
3. Compute actual duration inside the period.
4. Multiply by unit rate (and apply rounding rules).

Do not merely count intersecting rows or split amounts evenly without checking actual overlap.

## 16. DATE vs. TIMESTAMP: Is the End Date Inclusive?

A contract UI might state:

~~~text
Effective from 2026-01-01 through the end of 2026-03-31.
~~~

If stored in `DATE` columns inclusive of both dates:

~~~text
start_date = 2026-01-01
end_date_inclusive = 2026-03-31
~~~

the condition that date `D` falls within the contract is:

~~~sql
start_date <= D
AND D <= end_date_inclusive
~~~

For `TIMESTAMP` instants, however, “end of March 31” should not be stored as `23:59:59.999` because sub-second precision varies by DBMS.

### 16.1. Converting an Inclusive End Date to an Exclusive Upper Bound

If the business domain is **calendar dates**, store:

~~~text
valid_from = 2026-01-01
valid_to_exclusive = 2026-04-01
~~~

and test:

~~~sql
valid_from <= :date
AND :date < valid_to_exclusive
~~~

This avoids adding “the smallest fraction of time” to the end of the day.

### 16.2. Do Not Blindly Add One Day to Every TIMESTAMP

If a contract ends at **`2026-03-31 15:30`** at a specific hour, adding one day produces `2026-04-01 15:30`, misrepresenting “until 15:30”. Converting **inclusive date → exclusive next-day date** applies only when the source genuinely represents **whole calendar days**.

### 16.3. Maximum Dates

If `end_date_inclusive` equals the maximum date supported by the DBMS, adding one day overflows. For unbounded upper limits, prefer **`NULL` by explicit policy**, range types, or DBMS-native `infinity` values.

## 17. Local Time Intervals, UTC, and DST

With time-of-day data, the challenge goes beyond SQL syntax. Distinguish:

- **Local date/time:** wall-clock date and time in a given time zone.
- **Instant:** an exact point on the universal timeline, expressible in UTC.
- **Time zone:** historical/transition rules mapping between local date/time and instants.

### 17.1. A Local Hour May Not Exist or May Occur Twice

In time zones observing **Daylight Saving Time (DST)**:

- A calendar day can be **23 or 25 hours** long, not always 24.
- A local wall-clock time can **fail to exist** when clocks spring forward.
- A local wall-clock time can **occur twice** when clocks fall back.

Therefore, taking local date `D` and adding **24 absolute hours** does not always equal “from midnight on `D` to midnight on `D+1` in local time”.

### 17.2. Safe Pattern for Local-Day Period Queries

1. Identify the report's **business time zone**.
2. Construct the start of day `D` in that time zone.
3. Construct the start of day `D+1` in **that same time zone**.
4. Convert both boundaries to instant/UTC types matching the stored columns.
5. Use the half-open interval **`[start_instant, end_instant)`**.

Never hardcode a calendar day as 86,400 seconds.

### 17.3. TIMESTAMP Does Not Mean the Same Thing in Every DBMS

- **PostgreSQL `TIMESTAMP WITHOUT TIME ZONE`** has no time zone; **`TIMESTAMPTZ`** represents instants converted to session time zone on display.
- **SQL Server `DATETIME2`** carries no offset; **`DATETIMEOFFSET`** carries an offset.
- **MySQL `TIMESTAMP`** converts using session time zone, whereas **`DATETIME`** stores wall-clock values differently.
- **Oracle `DATE`**, **`TIMESTAMP`**, **`TIMESTAMP WITH TIME ZONE`**, and **`TIMESTAMP WITH LOCAL TIME ZONE`** each have distinct semantics.
- **SQLite** stores date/time as `TEXT`/`REAL`/`INTEGER`; application conventions govern comparison semantics.

Consequently, columns named **`start_time`/`end_time`** in two different DBMSs do not automatically behave the same. When integrating systems, verify the exact stored meaning and conversions.

## 18. As-Of Join: Matching Events to the Effective Version

This pattern is vital in data warehouses, historical analytics, and pricing engines.

Suppose:

~~~text
don_hang(
    ma_don,
    ma_san_pham,
    thoi_diem_dat,
    so_luong
)

lich_su_gia(
    ma_phien_ban,
    ma_san_pham,
    gia,
    valid_from,
    valid_to
)
~~~

Requirement:

> For each order, find the **product price effective at the exact time the order was placed**, not the current price.

Query:

~~~sql
SELECT
    d.ma_don,
    d.ma_san_pham,
    d.thoi_diem_dat,
    d.so_luong,
    g.ma_phien_ban,
    g.gia
FROM don_hang d
LEFT JOIN lich_su_gia g
    ON g.ma_san_pham = d.ma_san_pham
   AND g.valid_from <= d.thoi_diem_dat
   AND (
       d.thoi_diem_dat < g.valid_to
       OR g.valid_to IS NULL
   );
~~~

Both timestamp predicates sit **inside `ON`** so `LEFT JOIN` preserves orders lacking a matching price version, letting you spot **price-history gaps**.

### 18.1. Why Is Using Current Price Wrong?

An order placed on Jan 15 may belong to price **100000**, even if today's price is **110000**. Joining on product ID against the current price table retroactively rewrites historical revenue.

### 18.2. Why Can LEFT JOIN Return Multiple Rows for One Order?

If a product has two overlapping price versions:

~~~text
Price A: [2026-01-01, 2026-03-01)
Price B: [2026-02-01, 2026-04-01)
~~~

an order on Feb 15 matches **both prices**, producing **two rows for one order**. SQL is faithfully reflecting the data, which violates “at most one effective price at any instant”.

Do not hide the defect with `DISTINCT` or `MIN(gia)` if business rules require a single price. Detect and fix the **overlapping validity intervals**.

### 18.3. WHERE After LEFT JOIN Can Drop Orders

Wrong if intending to preserve all orders:

~~~sql
FROM don_hang d
LEFT JOIN lich_su_gia g
    ON g.ma_san_pham = d.ma_san_pham
WHERE g.valid_from <= d.thoi_diem_dat
  AND d.thoi_diem_dat < g.valid_to
~~~

Unmatched orders have `NULL` in `g.*`, so `WHERE` filters them out. To keep orders missing a price for auditing, keep validity predicates inside **`ON`** as shown above.

## 19. SCD Type 2: Validity Intervals for Attribute Versions

In data warehouses, **Slowly Changing Dimension Type 2 (SCD2)** tracks multiple historical versions of an entity:

~~~text
ma_phien_ban (surrogate key)
ma_khach      (business key)
hang_khach
valid_from
valid_to
is_current    (design-dependent)
~~~

Example:

| ma_phien_ban | ma_khach | hang_khach | valid_from | valid_to |
|---:|---|---|---|---|
| 501 | K1 | SILVER | 2026-01-01 | 2026-04-01 |
| 502 | K1 | GOLD | 2026-04-01 | NULL |
| 601 | K2 | BRONZE | 2026-02-01 | NULL |

### 19.1. Point-in-Time Lookup

~~~sql
SELECT
    ma_khach,
    hang_khach
FROM dim_khach_hang
WHERE ma_khach = 'K1'
  AND valid_from <= :as_of
  AND (valid_to IS NULL OR :as_of < valid_to);
~~~

At `2026-03-01` it returns `SILVER`; at `2026-04-01` it returns `GOLD`.

### 19.2. Current Version

If `valid_to NULL` means infinity:

~~~sql
SELECT *
FROM dim_khach_hang
WHERE valid_to IS NULL;
~~~

However, if the table also maintains `is_current`, ensure **`is_current`** and **`valid_to`** remain consistent. Never allow two `is_current=TRUE` rows for the same business key when only one current version is valid.

### 19.3. Updating SCD2

When customer K1 moves from `SILVER` → `GOLD` at time `T`:

1. Close the old record: **`valid_to = T`**.
2. Insert the new record: **`valid_from = T, valid_to = NULL`**.
3. Execute within an atomic transaction.
4. Ensure no unintended gaps or overlaps.

The old interval **`[from,T)`** and new interval **`[T,∞)`** touch without overlapping. **As-of `T`** reports pick only the new record.

**Note on backdated changes:** if an attribute change takes effect at a past date, you may need to split an existing historical interval rather than merely closing the current row as of system ingestion time.

## 20. Detecting Two Overlapping Validity Intervals

Given:

~~~text
lich_su_gia(
    ma_phien_ban PRIMARY KEY,
    ma_san_pham,
    valid_from NOT NULL,
    valid_to NULLABLE,
    gia
)
~~~

Find pairs of versions for the **same product** whose intervals overlap, with `valid_to NULL = +infinity`.

~~~sql
SELECT
    a.ma_san_pham,
    a.ma_phien_ban AS ban_a,
    b.ma_phien_ban AS ban_b,
    a.valid_from AS tu_a,
    a.valid_to AS den_a,
    b.valid_from AS tu_b,
    b.valid_to AS den_b
FROM lich_su_gia a
JOIN lich_su_gia b
    ON a.ma_san_pham = b.ma_san_pham
   AND a.ma_phien_ban < b.ma_phien_ban
   AND (
       a.valid_to IS NULL
       OR b.valid_from < a.valid_to
   )
   AND (
       b.valid_to IS NULL
       OR a.valid_from < b.valid_to
   )
ORDER BY a.ma_san_pham, ban_a, ban_b;
~~~

Explanation:

- **`a.ma_san_pham = b.ma_san_pham`**: compare only versions of the same product.
- **`a.ma_phien_ban < b.ma_phien_ban`**: avoid self-matches and avoid returning both `(a,b)` and `(b,a)`.
- Remaining conditions: overlap predicate for two intervals where `NULL` end means infinity.

`ma_phien_ban < ...` assumes comparable **unique IDs**. If the primary key is a UUID or another type, choose an ordering/comparison supported by your DBMS.

### 20.1. Counting Overlapping Pairs

~~~sql
WITH cap_trung AS (
    SELECT a.ma_san_pham
    FROM lich_su_gia a
    JOIN lich_su_gia b
      ON a.ma_san_pham = b.ma_san_pham
     AND a.ma_phien_ban < b.ma_phien_ban
     AND (a.valid_to IS NULL OR b.valid_from < a.valid_to)
     AND (b.valid_to IS NULL OR a.valid_from < b.valid_to)
)
SELECT
    ma_san_pham,
    COUNT(*) AS so_cap_trung
FROM cap_trung
GROUP BY ma_san_pham;
~~~

**`COUNT(*)` counts conflicting pairs**, not necessarily the number of faulty versions. Three mutually overlapping versions produce three pairs; choose the right metric for your audit report.

### 20.2. Finding Conflicting Records with EXISTS

~~~sql
SELECT a.*
FROM lich_su_gia a
WHERE EXISTS (
    SELECT 1
    FROM lich_su_gia b
    WHERE b.ma_san_pham = a.ma_san_pham
      AND b.ma_phien_ban <> a.ma_phien_ban
      AND (a.valid_to IS NULL OR b.valid_from < a.valid_to)
      AND (b.valid_to IS NULL OR a.valid_from < b.valid_to)
);
~~~

This returns **each record A at most once**, even if it overlaps multiple B versions—ideal for generating an investigation queue.

## 21. Finding Missing Validity Intervals (Gaps)

A valid history might look like:

~~~text
P01: [01/01,01/02)
     [01/02,15/03)
     [15/03,+∞)
~~~

The intervals connect continuously with no gaps.

By contrast:

~~~text
P02: [01/01,01/02)
     [10/02,01/03)
~~~

has a gap **`[01/02,10/02)`**.

### 21.1. Detecting Gaps with LEAD

When intervals for **each product are already known not to overlap**, sort by `valid_from` and inspect the next start date:

~~~sql
WITH co_ky_tiep_theo AS (
    SELECT
        ma_san_pham,
        valid_from,
        valid_to,
        LEAD(valid_from) OVER (
            PARTITION BY ma_san_pham
            ORDER BY valid_from, ma_phien_ban
        ) AS next_from
    FROM lich_su_gia
)
SELECT
    ma_san_pham,
    valid_to AS gap_from,
    next_from AS gap_to
FROM co_ky_tiep_theo
WHERE valid_to IS NOT NULL
  AND next_from IS NOT NULL
  AND valid_to < next_from;
~~~

For P02, this reports **`gap_from = 01/02`** and **`gap_to = 10/02`**.

### 21.2. Limitations of Simple LEAD

If data contains **nested** or **overlapping** intervals, comparing the current row's `valid_to` against `next_from` ignores the “furthest coverage end” across earlier rows. Example:

~~~text
A = [01/01,01/12)
B = [01/02,01/03)
C = [01/04,01/05)
~~~

B ends on 01/03 before C begins on 01/04, so `LEAD` falsely reports a gap `[01/03,01/04)`, even though A continuously covers that entire span.

When data may overlap or nest, use a **running maximum of `end`** or **merge intervals** first before searching for gaps. Never treat simple `LEAD` as a complete audit on dirty data.

## 22. Merging Overlapping Intervals: Interval Islands

An advanced pattern merges overlapping or touching intervals into contiguous spans.

Example:

~~~text
[10:00,12:00)
[11:00,13:00)
[13:00,14:00)
[16:00,17:00)
~~~

If **touching counts as contiguous**, the merged spans are:

~~~text
[10:00,14:00)
[16:00,17:00)
~~~

### 22.1. Why Not Look Only at the Immediately Preceding Row's End?

Given:

~~~text
A [10:00,20:00)
B [11:00,12:00)
C [13:00,14:00)
~~~

B and C do not overlap each other, yet both lie inside A. Using only **`LAG(end)`**, row C sees B's end (12:00) and falsely starts a new group even though A, B, and C form one continuous block.

You need the **maximum `end` across all preceding rows**.

### 22.2. Merging Intervals with Window Functions

Suppose table **`khoang_phu`** has:

~~~text
ma_doi_tuong, ma_khoang, bat_dau, ket_thuc
~~~

and every interval is finite with positive duration. A window-function query:

~~~sql
WITH sap_xep AS (
    SELECT
        k.*,
        MAX(ket_thuc) OVER (
            PARTITION BY ma_doi_tuong
            ORDER BY bat_dau, ket_thuc, ma_khoang
            ROWS BETWEEN UNBOUNDED PRECEDING
                     AND 1 PRECEDING
        ) AS end_lon_nhat_truoc
    FROM khoang_phu k
),
danh_dau AS (
    SELECT
        *,
        CASE
            WHEN end_lon_nhat_truoc IS NULL THEN 1
            WHEN bat_dau > end_lon_nhat_truoc THEN 1
            ELSE 0
        END AS bat_dau_dao_moi
    FROM sap_xep
),
gan_nhom AS (
    SELECT
        *,
        SUM(bat_dau_dao_moi) OVER (
            PARTITION BY ma_doi_tuong
            ORDER BY bat_dau, ket_thuc, ma_khoang
            ROWS BETWEEN UNBOUNDED PRECEDING
                     AND CURRENT ROW
        ) AS ma_dao
    FROM danh_dau
)
SELECT
    ma_doi_tuong,
    ma_dao,
    MIN(bat_dau) AS tu,
    MAX(ket_thuc) AS den
FROM gan_nhom
GROUP BY ma_doi_tuong, ma_dao
ORDER BY ma_doi_tuong, tu;
~~~

Explanation:

1. **`sap_xep`** finds the **maximum end before the current row** in `start` order.
2. **`danh_dau`** marks a new island when **`bat_dau > end_lon_nhat_truoc`**: the row starts past all prior coverage, indicating a gap.
3. **`gan_nhom`** takes the running sum of start flags to assign group IDs.
4. The final `SELECT` collapses each island using `MIN(start)` and `MAX(end)`.

With **`bat_dau > end_lon_nhat_truoc`**, two **touching** intervals merge into one contiguous span. If you want to merge only **strictly overlapping** intervals and keep touching intervals separate, consider **`bat_dau >= end_lon_nhat_truoc`**; that alters the output semantics.

**Applicability:** designed for engines supporting this window frame syntax and intervals with **`end NOT NULL`**. If `end NULL` means infinity, handle `NULL` specially so `MAX` ignoring `NULL` doesn't lose infinity. Merging also requires a tie-breaker key and valid `start`/`end` data.

## 23. Finding Free Time Within a Booking Window

Suppose room A is open from **09:00 to 18:00**, with bookings:

~~~text
[10:00,12:00)
[12:00,14:00)
[15:00,17:00)
~~~

Merging touching intervals gives busy spans:

~~~text
[10:00,14:00)
[15:00,17:00)
~~~

Within the open window **`[09:00,18:00)`**, the free slots are:

~~~text
[09:00,10:00)
[14:00,15:00)
[17:00,18:00)
~~~

### 23.1. General Workflow

1. Filter **`CONFIRMED`** bookings overlapping the open-hours window.
2. **Clip** each booking to `[open_start,open_end)` so out-of-window times are excluded.
3. Merge overlapping/touching bookings into disjoint busy islands.
4. Sort busy islands by `start`.
5. Emit free gaps between **`open_start → first island`**, **`prev island end → next island start`**, and **`last island end → open_end`**.
6. Keep only gaps where **`start < end`**.

### 23.2. Never Derive Free Time from Unmerged Bookings

If two bookings overlap, using `LAG(end)` directly can report a false free slot inside a longer booking. Therefore, to compute **accurate free time**, perform the interval union (merge) first.

### 23.3. Query to Find All Bookings Intersecting the Window

Reusable first step:

~~~sql
SELECT ma_lich, bat_dau, ket_thuc
FROM lich_dat_phong
WHERE ma_phong = :room
  AND trang_thai = 'CONFIRMED'
  AND bat_dau < :open_end
  AND :open_start < ket_thuc;
~~~

Clipping and merging depend on DBMS capabilities. An application can run the final steps in SQL or in the service layer after receiving sorted, consistent intervals—just avoid semantic drift between layers.

## 24. Counting Overlapping Bookings and Utilization

To count how many bookings overlap a period:

~~~sql
SELECT
    ma_phong,
    COUNT(*) AS so_lich_co_giao
FROM lich_dat_phong
WHERE trang_thai = 'CONFIRMED'
  AND bat_dau < :period_end
  AND :period_start < ket_thuc
GROUP BY ma_phong;
~~~

This counts **overlapping booking records**, not occupied room hours.

### 24.1. Summing Overlap Durations Can Double-Count

If bookings in the same room **overlap**, summing each booking's intersection duration **double-counts** simultaneously occupied time.

Example:

~~~text
Booking 1: [10:00,12:00) = 2 hours
Booking 2: [11:00,13:00) = 2 hours
~~~

Individual booking durations sum to 4 hours, yet the union of occupied time `[10:00,13:00)` is only **3 hours**.

To measure room utilization by **actual occupied time**, **merge the period-clipped intervals** first, then sum the lengths of the disjoint islands.

Conversely, if the business metric is **total billed booking hours** (each booking billed independently), 4 hours may be right. Confirm the metric definition before writing `SUM`.

## 25. Overlap Predicates in a Two-Table JOIN

Suppose you have **`ca_lam`** (shifts) and **`su_kien`** (events) and want events touching shifts.

~~~sql
SELECT
    c.ma_ca,
    e.ma_su_kien,
    c.bat_dau AS ca_tu,
    c.ket_thuc AS ca_den,
    e.bat_dau AS su_kien_tu,
    e.ket_thuc AS su_kien_den
FROM ca_lam c
JOIN su_kien e
    ON c.ma_nhan_vien = e.ma_nhan_vien
   AND c.bat_dau < e.ket_thuc
   AND e.bat_dau < c.ket_thuc;
~~~

The overlap condition sits in **`ON`** because it defines valid shift–event pairs.

### 25.1. One Event Can Overlap Multiple Shifts

An event from 11:00 to 15:00 can intersect both a morning shift and an afternoon shift. The `JOIN` returns **two rows for that event** if both overlap—that is not a SQL bug. When summing hours per employee, check whether shifts themselves can overlap.

### 25.2. LEFT JOIN Preserves Events Without a Shift

~~~sql
SELECT
    e.ma_su_kien,
    c.ma_ca
FROM su_kien e
LEFT JOIN ca_lam c
    ON c.ma_nhan_vien = e.ma_nhan_vien
   AND c.bat_dau < e.ket_thuc
   AND e.bat_dau < c.ket_thuc;
~~~

To find events **overlapping no shift**, add:

~~~sql
WHERE c.ma_ca IS NULL
~~~

assuming **`c.ma_ca` is a `NOT NULL` key of real shifts**. Never test an arbitrarily nullable column, or you might misclassify real shifts.

## 26. Anti-Join: Finding Intervals That Overlap No Existing Interval

For “proposed bookings that do not overlap any `CONFIRMED` booking for the same room”, use **`NOT EXISTS`**:

~~~sql
SELECT d.*
FROM de_xuat_lich d
WHERE NOT EXISTS (
    SELECT 1
    FROM lich_dat_phong l
    WHERE l.ma_phong = d.ma_phong
      AND l.trang_thai = 'CONFIRMED'
      AND l.bat_dau < d.ket_thuc
      AND d.bat_dau < l.ket_thuc
);
~~~

Each proposed row is retained only if **zero existing bookings overlap it**. `NOT EXISTS` never multiplies proposed rows regardless of how many bookings the room has.

### 26.1. Validate Proposed Intervals

If `de_xuat_lich` contains `start >= end`, `NOT EXISTS` can yield misleading matches. Validate intervals before checking:

~~~sql
WHERE d.bat_dau IS NOT NULL
  AND d.ket_thuc IS NOT NULL
  AND d.bat_dau < d.ket_thuc
  AND NOT EXISTS (...)
~~~

In real SQL, replace **`(...)`** with the full subquery. This illustrates input validation and is not meant to run verbatim with `(...)`.

## 27. PostgreSQL: Range Types and Temporal Operators

PostgreSQL offers native **range** types that store an interval as a single value:

- **`daterange`**: range of `DATE`.
- **`tsrange`**: range of `TIMESTAMP WITHOUT TIME ZONE`.
- **`tstzrange`**: range of `TIMESTAMP WITH TIME ZONE`.
- Other range types for integers/numerics, plus multirange types in supported versions.

An interval:

~~~sql
tstzrange(
    '2026-04-10 10:00+07'::timestamptz,
    '2026-04-10 12:00+07'::timestamptz,
    '[)'
)
~~~

is constructed with an **inclusive** lower bound and **exclusive** upper bound.

### 27.1. Checking Overlap with `&&`

Suppose a table stores:

~~~sql
CREATE TABLE lich_dat_phong_pg (
    ma_lich BIGINT PRIMARY KEY,
    ma_phong TEXT NOT NULL,
    khoang_gio TSTZRANGE NOT NULL
);
~~~

Overlap query:

~~~sql
SELECT ma_lich, ma_phong
FROM lich_dat_phong_pg
WHERE ma_phong = 'A'
  AND khoang_gio && tstzrange(
      '2026-04-10 11:30+07'::timestamptz,
      '2026-04-10 12:30+07'::timestamptz,
      '[)'
  );
~~~

The **`&&`** operator tests whether two ranges overlap according to each range's boundary semantics.

### 27.2. Useful Range Operators

| Operator | Meaning |
|---|---|
| **`&&`** | Two ranges overlap |
| **`@>`** | Left range contains right element or range |
| **`<@`** | Left element/range is contained in right range |
| **`-\|-`** | Two ranges are adjacent |
| **`<<`** | Left range is strictly before right range |
| **`>>`** | Left range is strictly after right range |

Exact operator applicability depends on range type and argument order. For empty, infinite, or mixed-bound ranges, PostgreSQL applies range-type rules rather than raw start/end column heuristics.

### 27.3. Unbounded and Empty Ranges

PostgreSQL ranges can represent unbounded ends without sentinel timestamps. Conceptual example:

~~~sql
tstzrange(
    '2026-03-15 00:00+07'::timestamptz,
    NULL,
    '[)'
)
~~~

has a **finite lower bound** and **no upper bound**.

Functions like **`lower()`**, **`upper()`**, **`isempty()`**, **`lower_inf()`**, and **`upper_inf()`** inspect range properties. Distinguish an **unbounded range** from a timestamp element containing PostgreSQL's `infinity` literal: they carry distinct boundary and inclusivity semantics.

### 27.4. `daterange` and Discrete Date Continuity

PostgreSQL **`daterange`** operates over a discrete date domain with automatic canonicalization. For applications storing inclusive start dates and exclusive end dates, `[)` is the natural choice.

Do not transfer `daterange` canonicalization assumptions directly to `tsrange`: timestamps are a continuous/different-resolution domain.

## 28. PostgreSQL: Preventing Double Bookings with Exclusion Constraints

A conflict-checking `SELECT` may be logically sound yet **cannot prevent race conditions** between two concurrent transactions.

PostgreSQL supports **exclusion constraints** paired with range overlap to enforce:

> No two rows for the same room may have overlapping time intervals.

Conceptual example on `khoang_gio TSTZRANGE`:

~~~sql
CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE TABLE dat_phong_khong_trung (
    ma_lich BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ma_phong TEXT NOT NULL,
    khoang_gio TSTZRANGE NOT NULL,
    CONSTRAINT ck_khong_rong CHECK (NOT isempty(khoang_gio)),
    CONSTRAINT khong_dat_trung
        EXCLUDE USING gist (
            ma_phong WITH =,
            khoang_gio WITH &&
        )
);
~~~

Explanation:

- **`ma_phong WITH =`**: checks same room.
- **`khoang_gio WITH &&`**: checks overlapping intervals.
- An exclusion constraint prevents two concurrent rows from satisfying all conditions simultaneously, blocking overlaps at the database level.
- **`btree_gist`** provides GiST support for equality on standard scalar types like `TEXT`.

**Note:** this example omits a status column. If only **`CONFIRMED`** bookings hold the room, scope the constraint **only to confirmed rows** (via a partial exclusion constraint where supported by PostgreSQL) or separate active reservations from cancelled history. Also check extension permissions, data types, transaction states, and update/delete paths.

### 28.1. GiST Indexes for Overlap Queries

PostgreSQL can use GiST indexes on ranges, for example:

~~~sql
CREATE INDEX idx_dat_phong_khoang_gio
ON lich_dat_phong_pg
USING gist (khoang_gio);
~~~

For queries filtering both room and range, consider a multi-column GiST index or an appropriate composite design. Benchmark with `EXPLAIN` on realistic data rather than assuming GiST always beats B-tree.

### 28.2. Anti-Overlap Constraints Depend on Business Rules

If **touching intervals are allowed**, `[)` with `&&` fits directly. If touching must also be forbidden (e.g., mandatory room-cleaning buffer), adjust the model—extend the reserved range by the buffer duration or apply different relational rules rather than blindly toggling bracket symbols.

## 29. SQL Server: Custom Validity Intervals and System-Versioned Temporal Tables

In SQL Server, the **`valid_from`/`valid_to`** pattern uses standard T-SQL:

~~~sql
SELECT *
FROM lich_su_gia
WHERE ma_san_pham = @ma
  AND valid_from <= @as_of
  AND (@as_of < valid_to OR valid_to IS NULL);
~~~

This is application-defined **business valid time**.

SQL Server also provides **system-versioned temporal tables**, tracking row history by database-managed **system time**. Common query syntax:

~~~sql
SELECT *
FROM dbo.BangLichSu
FOR SYSTEM_TIME AS OF @as_of;
~~~

However, **system time differs from business valid time**:

- **System time:** when the database recorded or maintained a row version.
- **Business valid time:** when the price, contract, or status **actually took effect in the business domain**.

A price entered today yet effective since last month illustrates why these two timelines diverge. Never substitute **`FOR SYSTEM_TIME AS OF`** for `valid_from`/`valid_to` queries when the two concepts do not coincide.

### 29.1. Precision and Data Types

SQL Server has `DATETIME`, `DATETIME2`, and `DATETIMEOFFSET` with different precision and semantics. For half-open intervals, align **parameter** and **column** types (usually `DATETIME2` or `DATETIMEOFFSET`) rather than relying on implicit casts.

### 29.2. Non-Overlap Enforcement

SQL Server does not have a direct equivalent to PostgreSQL's exclusion constraint across two time columns. You typically combine **transactions, range locks, indexes, isolation levels, and check logic**, or use a discrete-slot/unique-constraint model.

Never treat **`SELECT` check followed by `INSERT`** under default isolation as sufficient against concurrent double-booking. The concurrency section explains why.

## 30. Oracle Database: Business Validity and History

In Oracle, custom validity intervals still use the standard predicate:

~~~sql
SELECT *
FROM lich_su_gia
WHERE ma_san_pham = :ma
  AND valid_from <= :as_of
  AND (:as_of < valid_to OR valid_to IS NULL);
~~~

Oracle also offers **temporal validity** via period/valid-time declarations in supported versions and **Flashback Query** for system-time historical inspection. These are distinct concepts:

- Temporal validity models declared **business intervals**.
- Flashback Query / Flashback Version Query inspects database history by system time within retention limits.
- Application validity periods often differ from row `INSERT`/`UPDATE` timestamps.

Check exact syntax such as **`PERIOD FOR`**, **`AS OF PERIOD FOR`**, or **`VERSIONS BETWEEN`** against your Oracle version and supported data types.

### 30.1. Note on Oracle DATE

Oracle **`DATE`** includes hours, minutes, and seconds, unlike engines where `DATE` stores only calendar dates. When using Oracle `DATE` for `start`/`end` with:

~~~sql
valid_from <= :t
AND :t < valid_to
~~~

verify whether the column stores midnight `00:00` or time-of-day values. A “DATE” type name does not guarantee date-only granularity.

## 31. MySQL and SQLite: Using Two Explicit Time Columns

MySQL and SQLite represent intervals with `start`/`end` columns and the inequality predicate from Section 4.

### 31.1. MySQL

~~~sql
SELECT
    ma_lich,
    ma_phong
FROM lich_dat_phong
WHERE ma_phong = ?
  AND trang_thai = 'CONFIRMED'
  AND bat_dau < ?
  AND ? < ket_thuc;
~~~

For SCD/as-of lookups, add `OR valid_to IS NULL` when `NULL` denotes `+infinity`.

MySQL distinguishes **`DATETIME`** and **`TIMESTAMP`** regarding session time zone conversion; verify column types and driver parameter binding. Never wrap `start`/`end` columns in `DATE()` inside overlap predicates when timestamp precision is required, as that changes semantics and hinders index usage.

### 31.2. SQLite

SQLite lacks a dedicated native `TIMESTAMP` type. Timestamps are stored as **ISO-8601 `TEXT`**, **epoch `INTEGER`**, or **Julian day `REAL`** by convention.

For example, with consistently formatted, fixed-width UTC ISO-8601 `TEXT`:

~~~sql
SELECT *
FROM lich_dat_phong
WHERE ma_phong = ?
  AND bat_dau < ?
  AND ? < ket_thuc;
~~~

String comparison matches chronological order only if **every** value uses the exact same normalized ISO format and time zone. Never compare mixed-format strings, varying offsets, or unpadded digits lexicographically.

### 31.3. Designing Your Own Concurrency Protection

In DBMSs lacking range/exclusion constraints, implement proper transactions and write-serialization strategies rather than assuming a valid predicate prevents races. Isolation levels and range locking vary; a recipe from PostgreSQL cannot be copied verbatim to SQLite or MySQL.

## 32. Concurrent Bookings: The Race Condition Problem

Suppose two users book **the same room A** for **`[11:00,12:00)`** simultaneously.

An unsafe workflow:

~~~text
Transaction T1: SELECT conflicts -> none
Transaction T2: SELECT conflicts -> none
Transaction T1: INSERT booking A
Transaction T2: INSERT booking B
Both COMMIT
~~~

Without proper constraints or locking, both bookings succeed despite overlapping. The overlap SQL predicate is completely right, yet **does not protect concurrent writes**.

### 32.1. Protection Strategies

Depending on the DBMS:

1. **Database constraint:** e.g., PostgreSQL exclusion constraint on room + range.
2. **Locking a parent/coordinator resource:** lock the room row, or a dedicated lock row per room, before checking and inserting inside a transaction.
3. **Serializable isolation** or supported range locking, paired with retry logic on serialization/deadlock failures.
4. **Discrete fixed slots with `UNIQUE`** when the domain genuinely divides rooms into fixed slots; never force slots if arbitrary intervals are allowed.
5. **A booking service serialized per room** when architecture permits, backed by durable storage guarantees.

Each option trades off throughput, deadlock risk, room cardinality, interval lengths, and scalability.

### 32.2. Why Adding FOR UPDATE on Conflicting Rows Is Not Enough

When **no conflicting booking exists yet**, the conflict `SELECT` returns **0 rows**—meaning **there are no rows to lock**. Both transactions see an empty set. To block conflicts, lock a **parent/coordinator resource** or use database-enforced constraints or serializable isolation.

### 32.3. Updates Must Also Be Protected

`INSERT` is not the only way overlaps occur. An existing booking might be rescheduled from `[14:00,15:00)` to `[11:00,12:00)`, or transitioned from `CANCELLED` to `CONFIRMED`. Protection must cover **status `UPDATE`s**, **`start`/`end` `UPDATE`s**, room reassignments, and all other write paths.

## 33. Indexes and Overlap Query Performance

The predicate:

~~~sql
WHERE ma_phong = ?
  AND bat_dau < ?
  AND ? < ket_thuc
~~~

may run over huge tables. A baseline step is indexing room and timestamps:

~~~sql
CREATE INDEX idx_lich_phong_bat_dau
ON lich_dat_phong (ma_phong, bat_dau);
~~~

or another index aligned with your query/DBMS:

~~~sql
CREATE INDEX idx_lich_phong_ket_thuc
ON lich_dat_phong (ma_phong, ket_thuc);
~~~

### 33.1. B-Trees Do Not Fully Optimize Two-Sided Inequalities

A multi-column B-tree index narrows down room and one bound, yet **cannot eliminate all false positives** when both `start` and `end` carry inequality conditions. The optimizer chooses a strategy based on data distribution.

### 33.2. Avoid Functions on Columns Unnecessarily

Do not write:

~~~sql
WHERE DATE(bat_dau) = :ngay
~~~

to find bookings intersecting a day: it misses bookings that started the prior day and applies a function to the column, inhibiting index usage.

Use date bounds instead:

~~~sql
WHERE bat_dau < :ngay_hom_sau
  AND :ngay_bat_dau < ket_thuc
~~~

which captures day-overlap semantics accurately while leaving `bat_dau` untransformed.

### 33.3. Time Partitioning

For tables with hundreds of millions of rows, you can partition by time, room, or tenant. However, intervals can **cross partition boundaries**; if partitioned by `start_time` and you query only the partition containing `:query_start`, you can miss long-running intervals that started much earlier and are still active.

Partitioning is a data-organization strategy, not a replacement for the overlap predicate.

### 33.4. Inspect Execution Plans

- PostgreSQL: `EXPLAIN`/`EXPLAIN ANALYZE`, checking GiST/B-tree.
- SQL Server: execution plan, evaluating seeks/scans and cardinality.
- MySQL: `EXPLAIN` and index usage statistics.
- Oracle: `DBMS_XPLAN`/execution plan.
- SQLite: `EXPLAIN QUERY PLAN`.

Never swap `<` for `BETWEEN` or another operator just to make a plan “look faster” if it breaks business correctness.

## 34. Validity Intervals and Multi-Tenant Data

Suppose two different companies both use product code `P01`. The history key must include **`tenant_id + ma_san_pham`**.

Wrong:

~~~sql
SELECT d.ma_don, g.gia
FROM don_hang d
JOIN lich_su_gia g
    ON g.ma_san_pham = d.ma_san_pham
   AND g.valid_from <= d.thoi_diem_dat
   AND (g.valid_to IS NULL OR d.thoi_diem_dat < g.valid_to);
~~~

If both tenants use `P01` with different prices, tenant A's order matches tenant B's price, causing bad data and tenant-isolation breaches.

Correct key join:

~~~sql
ON g.tenant_id = d.tenant_id
AND g.ma_san_pham = d.ma_san_pham
AND g.valid_from <= d.thoi_diem_dat
AND (g.valid_to IS NULL OR d.thoi_diem_dat < g.valid_to)
~~~

Likewise, when detecting overlapping intervals for the same entity, compare across the **complete business key**: tenant, product, currency, sales channel, or whatever attributes define the validity scope. Never omit a key dimension just because test data lacks collisions.

## 35. Two Time Axes: Business Time and System Time

In auditable systems, a record can carry **two distinct intervals**:

1. **Business/valid time:** when the business fact was effective.
2. **System/transaction time:** when the database knew or recorded that fact.

Example:

~~~text
Mar 10: system learns customer K1 is GOLD starting Mar 01.
Mar 20: discovered K1 was actually GOLD starting Feb 15.
~~~

For date Mar 12, “what did the system believe at that time?” and “what do we now know was effective on Mar 12?” yield different answers.

### 35.1. Illustrative Bitemporal Model

~~~text
ma_khach
trang_thai
valid_from
valid_to
system_from
system_to
~~~

To look up the status effective at business time **`:v`** as known by the system at time **`:s`**, filter on **both axes**:

~~~sql
WHERE valid_from <= :v
  AND (:v < valid_to OR valid_to IS NULL)
  AND system_from <= :s
  AND (:s < system_to OR system_to IS NULL)
~~~

This assumes both axes are half-open, `NULL` upper bounds mean infinity, and no invalid overlaps exist. In practice, DBMS-managed system time varies; for SQL Server system-versioned temporal tables, use the system syntax.

### 35.2. Do Not Conflate the Two Meanings

A request like “get the record on Mar 01” is underspecified. Ask:

- “Effective in the business domain on Mar 01?”
- Or “stored/known by the database as of Mar 01?”
- Or “both”?

That is why **`created_at`/`updated_at`** cannot directly substitute for **`valid_from`/`valid_to`**.

## 36. Designing Integrity for Validity Intervals

A sound price-history table needs more than `CHECK(start < end)`. If each product can have **at most one price at any instant**, also ensure:

- Version key is unique.
- Business key includes all scoping attributes.
- `valid_from` is `NOT NULL` (if required by convention).
- `valid_to` is `NULL` or `> valid_from`.
- Zero overlap between two versions sharing the same business key.
- Active-version count matches policy.
- If continuity is required, zero gaps.
- If backdated updates occur, split/close prior intervals consistently.

### 36.1. Basic Constraint

~~~sql
CREATE TABLE lich_su_gia (
    ma_phien_ban INTEGER PRIMARY KEY,
    ma_san_pham VARCHAR(30) NOT NULL,
    gia DECIMAL(12, 2) NOT NULL,
    valid_from TIMESTAMP NOT NULL,
    valid_to TIMESTAMP,
    CONSTRAINT ck_gia_valid_interval
        CHECK (valid_to IS NULL OR valid_from < valid_to)
);
~~~

This prevents inverted or empty intervals on **each individual row**, but does not prevent two rows for the same product from overlapping.

### 36.2. UNIQUE Does Not Replace Non-Overlap

A `UNIQUE` constraint on `(ma_san_pham, valid_from)` blocks two versions starting on the exact same date, yet **does not block**:

~~~text
[01/01,01/03)
[01/02,01/04)
~~~

because their `valid_from` values differ. Blocking overlaps requires an exclusion constraint, locking/transactional guards, or a redesigned model.

### 36.3. Current Record

When using `is_current` or `valid_to NULL`, prevent **two records for the same product from both being “current”**. A filtered/partial unique index can block duplicate “current” flags in engines that support it, though having only one current row still does not guarantee historical intervals don't overlap. Protect the entire non-overlap invariant.

## 37. Querying Current and Upcoming Records

Assuming `valid_to NULL = infinity`:

~~~sql
SELECT *
FROM lich_su_gia
WHERE valid_to IS NULL;
~~~

To find versions **effective right now**, `valid_to IS NULL` alone is not enough. A record with a future `valid_from` and `valid_to NULL` is not effective yet.

Exact condition:

~~~sql
valid_from <= :now
AND (valid_to IS NULL OR :now < valid_to)
~~~

Pass **`:now`** as a single consistent timestamp parameter across the query. Avoid calling application wall-clock time repeatedly across queries when a consistent logical snapshot is needed.

### 37.1. Finding Upcoming Versions Effective in the Future

~~~sql
SELECT *
FROM lich_su_gia
WHERE valid_from > :now
ORDER BY valid_from;
~~~

### 37.2. Finding Versions Expiring Within a Period

If the requirement is “ending within `[period_start,period_end)`”:

~~~sql
WHERE valid_to IS NOT NULL
  AND valid_to >= :period_start
  AND valid_to < :period_end
~~~

This filters **expiration timestamps falling inside the period**, distinct from **validity intervals overlapping the period**. Keep the two requirements separate.

## 38. Billing Problem: Prorating Rates Across Usage Intervals

Suppose a customer uses a service during **`[usage_start, usage_end)`**, while the unit rate changes mid-usage:

~~~text
Price A: [01/01,01/15)  100/hour
Price B: [01/15,02/01)  120/hour

Usage:   [01/14,01/16)
~~~

You cannot join a single price at `usage_start` and bill the entire session at Price A if business rules require rate changes to apply in real time.

Instead:

1. `JOIN` the usage span with **every overlapping price interval**.
2. Compute each pair's intersection.
3. Compute duration for each segment.
4. Multiply by the segment's unit rate.
5. Sum the segments, ensuring price history has no overlaps or gaps that double-bill or under-bill.

Conceptual SQL pattern:

~~~sql
SELECT
    u.ma_luot,
    g.ma_phien_ban,
    CASE WHEN u.bat_dau >= g.valid_from
         THEN u.bat_dau ELSE g.valid_from END AS doan_tu,
    CASE
         WHEN g.valid_to IS NULL THEN u.ket_thuc
         WHEN u.ket_thuc <= g.valid_to THEN u.ket_thuc
         ELSE g.valid_to
    END AS doan_den,
    g.don_gia
FROM su_dung u
JOIN lich_su_gia g
    ON g.ma_dich_vu = u.ma_dich_vu
   AND (g.valid_to IS NULL OR u.bat_dau < g.valid_to)
   AND g.valid_from < u.ket_thuc;
~~~

Here one usage record produces **two rows**, each carrying a distinct rate segment. That is the right output when usage crosses a rate change.

Never multiply the **full usage duration** by each rate row; always multiply by the **duration of that specific intersection segment**.

## 39. SQL in Java/JDBC: Parameterized Booking Queries

Example conflict check:

~~~java
String sql = """
    SELECT ma_lich, bat_dau, ket_thuc
    FROM lich_dat_phong
    WHERE ma_phong = ?
      AND trang_thai = 'CONFIRMED'
      AND bat_dau < ?
      AND ? < ket_thuc
    ORDER BY bat_dau, ma_lich
    """;

java.time.LocalDateTime newStart =
    java.time.LocalDateTime.of(2026, 4, 10, 11, 30);
java.time.LocalDateTime newEnd =
    java.time.LocalDateTime.of(2026, 4, 10, 12, 30);

if (!newStart.isBefore(newEnd)) {
    throw new IllegalArgumentException(
        "Booking interval must have positive duration"
    );
}

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, "A");
    ps.setObject(2, newEnd);
    ps.setObject(3, newStart);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            System.out.println(
                "Conflicts with booking " + rs.getInt("ma_lich")
            );
        }
    }
}
~~~

This illustrates a **JDBC check** when `TIMESTAMP` columns omit time zones under the chosen model. `setObject(LocalDateTime)` behavior depends on the driver and SQL column type, so use compatible bind types and test against your actual DBMS.

### 39.1. When Absolute Instants Are Needed

In multi-timezone apps, models often use **`Instant`**, **`OffsetDateTime`**, and UTC. Binding these depends on the JDBC driver and target column; never assume a **`LocalDateTime`** uniquely identifies an instant.

### 39.2. Conflict Checks Alone Are Not Safe for Writes

The code above only runs `SELECT`. If followed by `INSERT`, the app needs a **transaction and anti-overlap strategy** as in Sections 28 and 32. Never treat “zero rows returned” as proof the slot remains free at `COMMIT` under concurrency.

### 39.3. Never Concatenate User Timestamps Directly into SQL

Use `PreparedStatement` to prevent SQL injection and pass proper date/time types. Validate inputs:

- Valid `room` ID.
- Properly typed `start`/`end`.
- `start < end`.
- Explicit time zone/offset.
- Policy maximum duration.
- Which booking statuses count as holding the room.

## 40. Common Mistakes and Fixes

| Mistake | Why It Is Wrong | Fix |
|---|---|---|
| Using `BETWEEN` to test two intervals for overlap | Tests only one point; misses enclosing intervals | Use `startA < endB AND startB < endA` |
| Using `<=` for `[start,end)` overlap | Treats touching boundaries as conflicts | Use `<` |
| Leaving closed/open bounds unspecified | Equal endpoints produce inconsistent results | Document `[)` or exact domain rule |
| Skipping `start < end` validation | Empty/inverted intervals yield wrong results | `NOT NULL + CHECK` and input validation |
| Assuming `NULL` end automatically means infinity | Comparing against `NULL` yields `UNKNOWN` | Add `OR end IS NULL` per policy |
| Using `NULL` for both infinity and missing data | Ambiguous reporting | Separate status/meaning |
| Representing day end as `23:59:59.999` | Precision differs by DBMS | Use next-day exclusive bound for whole `DATE`s |
| Adding 24 hours to local dates | DST makes days 23 or 25 hours | Compute next midnight in business time zone |
| Filtering only `start` inside period | Drops intervals starting before and crossing into period | Use overlap predicate |
| Joining past orders to current price | Corrupts historical metrics | As-of join by order timestamp |
| Putting as-of filter in `WHERE` after `LEFT JOIN` | Drops orders missing a matching price | Put condition inside `ON` |
| Joining against overlapping price rows | Multiplies orders and revenue | Enforce/audit non-overlap |
| Using `UNIQUE(start)` to prevent overlaps | Allows overlaps with different start times | Exclusion constraint / proper transactions |
| `SELECT` empty then `INSERT` | Race condition | Constraints / locking / serializable isolation |
| `FOR UPDATE` on an empty conflict set | Zero rows exist to lock | Lock coordinator resource/range or use constraint |
| `SUM`ming durations of overlapping intervals | Double-counts overlapping spans | Merge intervals before `SUM`ming |
| Using `LEAD(end)` to find gaps in nested intervals | Emits false gaps | Running max / interval islands |
| `GREATEST`/`LEAST` with `NULL` end | Function/DBMS-dependent and can return `NULL` | Handle open-ended bounds explicitly |
| Joining without `tenant`/`product`/`currency` | Matches wrong validity scope | Include full business key |
| Confusing system time and valid time | Returns history from the wrong timeline | Choose explicit time axis |
| Comparing `TIMESTAMP`s across time zones | Shifts instants and boundaries | Normalize instants/time zones |
| Wrapping column in `DATE()` for overlap queries | Wrong semantics and hurts index use | Use two range bounds of matching type |
| Expecting a B-tree to make all overlaps instant | Dual inequalities limit B-tree selectivity | Inspect plans; use GiST/range if appropriate |
| Thinking 1 interval matching N rows is a SQL bug | Each overlapping pair returns a row | Verify grain and business rules |
| Using `COUNT(*)` of overlap pairs as faulty entity count | One entity can have multiple conflict pairs | Distinguish pairs vs. entities via `EXISTS`/ID |
| Guarding `INSERT` but not `UPDATE` on status/times | Edits can introduce overlaps later | Guard all write paths |
| Comparing inconsistently formatted timestamp strings | Lexicographic order != chronological order | Use native date/time types or normalized ISO |

## 41. Practice Exercises with Answers

### Exercise 1 — Basic Overlap

Given `A = [10:00,12:00)` and `B = [11:00,13:00)`. Do they overlap? What is the intersection?

<details>
<summary>Suggested Answer</summary>

**Yes, they overlap**, because `10:00 < 13:00` and `11:00 < 12:00`. The intersection is **`[11:00,12:00)`**, 1 hour long.

</details>

### Exercise 2 — Touching Boundaries

`A = [10:00,12:00)`, `B = [12:00,14:00)`. Is there a booking conflict?

<details>
<summary>Suggested Answer</summary>

**No** under the half-open convention. A ends at 12:00 and B starts at 12:00. The condition **`b_start < a_end`** evaluates **`12:00 < 12:00`**, which is `FALSE`.

</details>

### Exercise 3 — Detecting Overlap in SQL

Write a `WHERE` clause finding bookings overlapping a new finite valid interval `[new_start,new_end)`.

<details>
<summary>Suggested Answer</summary>

~~~sql
WHERE bat_dau < :new_end
  AND :new_start < ket_thuc
~~~

Add room ID and status filters as required by the business.

</details>

### Exercise 4 — Why Does BETWEEN Fail?

`A = [10:00,12:00)`, `B = [09:00,13:00)`. If you only check `b_start BETWEEN a_start AND a_end`, what is the result? Is it right?

<details>
<summary>Suggested Answer</summary>

09:00 is not between 10:00 and 12:00, so the predicate evaluates to `FALSE`, **even though B completely contains A**. This shows why `BETWEEN` on a start point is not a general overlap check.

</details>

### Exercise 5 — Empty Intervals

If empty `A=[11:00,11:00)` is permitted, does `a_start < b_end AND b_start < a_end` always reflect non-empty intersection with B?

<details>
<summary>Suggested Answer</summary>

**No.** A is empty, yet both inequalities can be `TRUE` if B spans 11:00. Normally disallow empty intervals via **`start < end`** or guard them explicitly.

</details>

### Exercise 6 — Point Inside an Interval

For `[start,end)`, write the condition finding the price effective at `t`.

<details>
<summary>Suggested Answer</summary>

~~~sql
valid_from <= :t
AND :t < valid_to
~~~

When `valid_to NULL` means infinity, add **`OR valid_to IS NULL`**.

</details>

### Exercise 7 — Inclusive End Date

A contract runs **from Jan 1 through the end of Mar 31, 2026**. If stored half-open in `DATE` columns, what should `valid_to` be?

<details>
<summary>Suggested Answer</summary>

**`2026-04-01`**, because **`[2026-01-01,2026-04-01)`** contains every calendar date from Jan 1 through Mar 31.

</details>

### Exercise 8 — NULL Upper Bound

Given `valid_from = 2026-03-15` and `valid_to = NULL`, with `NULL` meaning `+infinity`. Is the record effective on `2026-04-01`?

<details>
<summary>Suggested Answer</summary>

**Yes**, since `start <= t`. Condition:

~~~sql
valid_from <= :t
AND (valid_to IS NULL OR :t < valid_to)
~~~

</details>

### Exercise 9 — Touching Intervals in Price History

Do `[01/01,01/02)` and `[01/02,01/03)` overlap? Which version applies on `01/02`?

<details>
<summary>Suggested Answer</summary>

**No overlap**; they only touch at `01/02`. Date `01/02` belongs to the **second version**, not the first.

</details>

### Exercise 10 — As-Of Join

An order is placed at `2026-02-01 00:00`. Price table has `[01/01,01/02)` at `100000` and `[01/02,01/03)` at `120000`. Which price matches?

<details>
<summary>Suggested Answer</summary>

**120000**, because that instant is the inclusive start bound of the second version and the exclusive upper bound of the first version.

</details>

### Exercise 11 — LEFT JOIN and WHERE

Why can putting `valid_from <= d.thoi_diem_dat` and `d.thoi_diem_dat < valid_to` in `WHERE` cause orders without a matching price to disappear?

<details>
<summary>Suggested Answer</summary>

Because on unmatched `LEFT JOIN` rows, `g.*` columns are `NULL` and the `WHERE` predicate becomes `UNKNOWN`. `WHERE` retains only `TRUE`. Place validity conditions in **`ON`** when preserving orders to flag missing price history.

</details>

### Exercise 12 — Detecting Overlapping Intervals

Write the `JOIN` condition comparing two price versions of the same product, returning each pair once, assuming finite `end`s.

<details>
<summary>Suggested Answer</summary>

~~~sql
ON a.ma_san_pham = b.ma_san_pham
AND a.ma_phien_ban < b.ma_phien_ban
AND a.valid_from < b.valid_to
AND b.valid_from < a.valid_to
~~~

If `end` can be `NULL = infinity`, replace the two overlap inequalities with the `IS NULL` expressions.

</details>

### Exercise 13 — Two Open-Ended Versions

Two rows for the same product both have `valid_to NULL`. Does that necessarily violate “one price effective at a time”?

<details>
<summary>Suggested Answer</summary>

If both `valid_from` values are in the past, **yes**: both extend to `+infinity` and overlap. Even if one `valid_from` is in the future, they still overlap from that later start onward. History must be closed/split so only one price applies at any instant.

</details>

### Exercise 14 — Intersection of Two Intervals

`A=[10:00,13:00)`, `B=[11:30,15:00)`. Find both bounds of their intersection.

<details>
<summary>Suggested Answer</summary>

**`max(10:00,11:30)=11:30`** and **`min(13:00,15:00)=13:00`**, so the intersection is **`[11:30,13:00)`**.

</details>

### Exercise 15 — Daily Report

Does booking `[2026-04-09 23:00, 2026-04-10 01:00)` intersect `04/10`? Why is filtering `bat_dau` inside `04/10` wrong?

<details>
<summary>Suggested Answer</summary>

**Yes**, because the booking is active from `00:00` until before `01:00` on `04/10`. `bat_dau` falls on `04/09`, so filtering only `start` inside `04/10` misses it.

</details>

### Exercise 16 — Duration SUM Trap

Two bookings `[10:00,12:00)` and `[11:00,13:00)` exist. What is the sum of individual booking durations vs. actual occupied room time?

<details>
<summary>Suggested Answer</summary>

Individual durations sum to **4 hours**; the union of occupied time `[10:00,13:00)` is only **3 hours**. When measuring actual room utilization, merge intervals before summing.

</details>

### Exercise 17 — Gap

Do `[01/01,01/02)` and `[10/02,01/03)` have a gap? What is the gap interval?

<details>
<summary>Suggested Answer</summary>

**Yes**, the gap is **`[01/02,10/02)`**.

</details>

### Exercise 18 — LEAD and Nested Intervals

`A=[10:00,20:00)`, `B=[11:00,12:00)`, `C=[13:00,14:00)`. If sorted by `start`, how can using the immediately preceding row's `LAG(end)` to find a gap before C go wrong?

<details>
<summary>Suggested Answer</summary>

C sees B's end (`12:00`) and falsely reports a gap `[12:00,13:00)`, even though **A still covers through `20:00`**. You need the **running maximum `end`** of all preceding intervals, or merge intervals first before finding gaps.

</details>

### Exercise 19 — Interval Islands

What do `[10:00,12:00)`, `[11:00,13:00)`, `[13:00,14:00)`, `[16:00,17:00)` merge into if touching intervals count as contiguous?

<details>
<summary>Suggested Answer</summary>

Two islands: **`[10:00,14:00)`** and **`[16:00,17:00)`**.

</details>

### Exercise 20 — Concurrent Bookings

Why can two transactions both running `SELECT NOT EXISTS` followed by `INSERT` create overlapping bookings?

<details>
<summary>Suggested Answer</summary>

Both can **read the same conflict-free state** before the other `INSERT`s/`COMMIT`s. Without constraints, locking, or serializable isolation, both writes can succeed. A sound predicate does not replace write concurrency control.

</details>

### Exercise 21 — PostgreSQL Ranges

In PostgreSQL, which operator tests whether two ranges overlap? What does `'[)'` mean?

<details>
<summary>Suggested Answer</summary>

The **`&&`** operator; **`'[)'`** means inclusive lower bound and exclusive upper bound.

</details>

### Exercise 22 — System Time vs. Business Time

A price is entered into the system on Mar 10 yet effective starting Mar 01. For “which price was effective on Mar 05?”, can you simply use SQL Server `FOR SYSTEM_TIME AS OF '03/05'`?

<details>
<summary>Suggested Answer</summary>

**Not by default.** `FOR SYSTEM_TIME AS OF` queries **system time** (when rows were stored), whereas effectiveness from Mar 01 is **business valid time**. Query `valid_from`/`valid_to` or a proper bitemporal model.

</details>

### Exercise 23 — Multi-Tenant Keys

If two tenants share product code `P01`, what must the as-of `JOIN` include besides product code and timestamps?

<details>
<summary>Suggested Answer</summary>

**`tenant_id`**, plus any other columns in the price's **business key** (such as currency or channel) that scope validity.

</details>

### Exercise 24 — Infinite Upper Bounds

Do `A=[01/01,+∞)` and `B=[01/02,+∞)` overlap? If `end NULL` means infinity, what must the predicate handle?

<details>
<summary>Suggested Answer</summary>

**Yes**, from `01/02` onward. You must include **`end IS NULL OR ...`**; direct comparisons with `NULL` return `UNKNOWN`.

</details>

### Exercise 25 — DST Boundaries

Why shouldn't “from 00:00 today to 00:00 tomorrow” always be computed as `UTC_start + 24 hours` when reporting local dates?

<details>
<summary>Suggested Answer</summary>

In DST time zones, a local day can be 23 or 25 hours long. Compute **two consecutive midnights in the business time zone**, then convert each boundary to an instant/UTC.

</details>

### Exercise 26 — Filtering Non-Conflicting Proposals

Write a `NOT EXISTS` query retrieving proposed bookings that do not overlap any `CONFIRMED` booking for the same room, assuming finite `start`/`end`.

<details>
<summary>Suggested Answer</summary>

~~~sql
SELECT d.*
FROM de_xuat_lich d
WHERE d.bat_dau < d.ket_thuc
  AND NOT EXISTS (
      SELECT 1
      FROM lich_dat_phong l
      WHERE l.ma_phong = d.ma_phong
        AND l.trang_thai = 'CONFIRMED'
        AND l.bat_dau < d.ket_thuc
        AND d.bat_dau < l.ket_thuc
  );
~~~

Assumes both stored and proposed bookings use `[start,end)`, non-NULL columns, and valid room codes.

</details>

### Exercise 27 — Finding Overlapping Price Pairs

If a product has three intervals `[01/01,01/04)`, `[01/02,01/03)`, `[01/03,01/05)`, how many **pairs** truly overlap under `[start,end)`?

<details>
<summary>Suggested Answer</summary>

**Two pairs**:

- Interval 1 overlaps Interval 2.
- Interval 1 overlaps Interval 3.

Interval 2 **touches** Interval 3 at `01/03` without overlapping (exclusive upper bound). Thus there are two overlapping pairs.

</details>

### Exercise 28 — Checking DATE Bounds

If a table stores `end_date_inclusive` and SQL writes **`date BETWEEN start_date AND end_date_inclusive`**, can that be appropriate?

<details>
<summary>Suggested Answer</summary>

**Yes**, if the business domain is genuinely **whole `DATE`s** and the end date is inclusive. However, when switching to timestamp intervals `[start,end)`, update the predicate accordingly rather than copying `BETWEEN` blindly.

</details>

## 42. Capstone Scenario: Subscription Service System

Suppose each customer can hold multiple service subscriptions. Each row:

~~~text
dang_ky_dich_vu(
    ma_dang_ky,
    tenant_id,
    ma_khach,
    ma_dich_vu,
    valid_from,
    valid_to,
    trang_thai
)
~~~

Rules:

- One customer can subscribe to multiple distinct services.
- For the **same customer + same service + same tenant**, no two **`ACTIVE`** subscriptions may overlap.
- `valid_to NULL` = no expiration timestamp set.
- Intervals use **`[valid_from,valid_to)`**.
- `CANCELLED` subscriptions no longer apply under subscription policy, though history may be kept.

### 42.1. Querying the Active Subscription at Time `t`

~~~sql
SELECT *
FROM dang_ky_dich_vu
WHERE tenant_id = :tenant
  AND ma_khach = :customer
  AND ma_dich_vu = :service
  AND trang_thai = 'ACTIVE'
  AND valid_from <= :t
  AND (valid_to IS NULL OR :t < valid_to);
~~~

If data obeys the rules, this returns **at most one row** per key set and instant. Getting two rows points to an overlap or status bug.

### 42.2. Checking Whether a New Subscription Overlaps

With new `valid_from` **`:new_start`**, and new `valid_to` possibly `NULL`:

~~~sql
SELECT d.ma_dang_ky
FROM dang_ky_dich_vu d
WHERE d.tenant_id = :tenant
  AND d.ma_khach = :customer
  AND d.ma_dich_vu = :service
  AND d.trang_thai = 'ACTIVE'
  AND (:new_end IS NULL OR d.valid_from < :new_end)
  AND (d.valid_to IS NULL OR :new_start < d.valid_to);
~~~

First validate that `new_start` is non-NULL and either `new_end` is `NULL` or **`new_start < new_end`**. Otherwise, open-ended/overlap logic may fail to express the requirement properly.

### 42.3. Creating Back-to-Back Non-Overlapping Subscriptions

Old plan `[01/01,01/07)` and new plan `[01/07,+∞)` **do not overlap**. At `01/07`, only the new plan is active.

If the system requires a cooldown period between subscriptions, “non-overlapping” is insufficient; enforce a minimum gap condition per policy.

### 42.4. Data Quality Audit Report

Include independent checks for:

1. `valid_from` illegally `NULL`.
2. `valid_to <= valid_from` when `valid_to` is present.
3. Two overlapping `ACTIVE` intervals for the same business key.
4. More than one effective subscription at a test timestamp.
5. Unexpected gaps.
6. Records with invalid status or missing `tenant_id`.
7. Backdated edits breaking historical continuity.
8. Concurrent transactions updating intervals causing race conditions.

**Do not conflate detecting data bugs with automatically deleting or mutating contracts.** An overlapping interval may require confirming actual effective dates with the upstream source system before remediation.

## 43. Summary and Key Principles to Remember

1. **Define endpoint conventions before writing SQL.** For most schedules and validity ranges, **`[start,end)`** is simple and consistent.
2. Two **finite, valid, non-empty intervals** overlap iff **`a.start < b.end AND b.start < a.end`**.
3. `[10:00,12:00)` and `[12:00,14:00)` **touch** yet **do not overlap**; strict **`<`** encodes that rule.
4. **`BETWEEN`** includes both bounds by default and does not fully solve two-interval overlap.
5. **`start < end`** is a vital invariant when empty intervals are forbidden. Pair `CHECK` with `NOT NULL`/NULL policies.
6. **`NULL` in `end` is not automatically infinity.** Only use **`end IS NULL OR ...`** when the model defines `NULL = +infinity`.
7. Look up price/status at instant **`t`** via **`valid_from <= t AND (t < valid_to OR valid_to IS NULL)`**.
8. **As-of joins** must match on the complete business key **and** validity interval; overlaps cause one event to match multiple history rows.
9. **`LEFT JOIN`** should keep validity predicates in **`ON`** when preserving events without matching versions.
10. **SCD2 tables** must avoid overlaps, and may need to avoid gaps depending on business rules.
11. **Intersection** is **`[max(start),min(end))`**; to compute true occupied time, avoid double-counting overlapping spans.
12. **Gaps** and **interval merging** require running maximum `end` when intervals can nest; single-row `LEAD` is not always enough.
13. **A local calendar day is not always 24 hours** under DST; compute day bounds in the business time zone.
14. **`DATE`, `TIMESTAMP`, and `TIMESTAMPTZ`/`DATETIMEOFFSET`** have different semantics; align storage and parameter binding.
15. PostgreSQL provides **range types**, **`&&`**, and **exclusion constraints** for querying and enforcing non-overlap. Other DBMSs rely on `start`/`end` columns and transaction/locking strategies.
16. **`SELECT` conflict check then `INSERT` is unsafe under concurrency**. Protect every write path.
17. **System time** and **business valid time** answer different questions; do not substitute system history for business validity when they diverge.
18. Testing boundary values, `start = end`, `NULL`, equal bounds, duplicates, time zones, overlaps/gaps, and concurrent load is essential for any accurate temporal system.

### Guiding References

When writing SQL for production systems, consult official documentation for **your exact DBMS version and data types**:

- **PostgreSQL Documentation:** *Range Types*, *Range Functions and Operators*, *Exclusion Constraints*, *GiST Indexes*, *Date/Time Types*.
- **Microsoft Learn — SQL Server:** *Temporal Tables*, *FOR SYSTEM_TIME*, *DATETIME2*, *DATETIMEOFFSET*, *Transaction Isolation Levels*, *Locking Guide*.
- **Oracle Database SQL Language Reference:** *Datetime Data Types*, *Temporal Validity*, *Flashback Query*, *Intervals*, *Transaction Isolation*.
- **MySQL Reference Manual:** *Date and Time Data Types*, *Comparison Operators*, *InnoDB Locking and Transaction Model*.
- **SQLite Documentation:** *Date And Time Functions*, *Datatypes*, *Transactions*, *Query Planner*.

**The single most important self-check question:** **“Are both bounds inclusive or exclusive; are empty intervals and infinite bounds allowed; and at which boundary instant does one record expire and the next take effect?”**. Answering those three questions clearly allows nearly every interval-overlap and validity problem to be solved with concise, accurate, testable SQL predicates.
