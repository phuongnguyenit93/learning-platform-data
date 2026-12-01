# Business-Order Sorting with CASE in SQL

In databases, **ORDER BY** typically sorts results by name, creation date, or numeric value. However, the order needed for business display often differs from alphabetical order. For example, a support team's task list may need **BLOCKED** before **IN_PROGRESS**, followed by **NEW**, and only then **DONE** and **CANCELLED**.

If you only use ORDER BY on the status column, the database engine sorts strings according to character comparison rules (collation), without understanding which status is urgent. A **CASE expression in ORDER BY** turns each status or condition into a business-defined **rank key**.

This lesson belongs to the **Sorting and Pagination** group of Database SQL. You will use CASE to build custom sort orders, combine multiple criteria, handle NULL values, establish deterministic ordering, and paginate results. Examples run on **PostgreSQL**, while also highlighting details to watch for when using other DBMSs.

## 1. Why Is a Custom Order Needed?

Suppose a task management system has these statuses:

| Status | Meaning | Desired display order |
|---|---|---:|
| BLOCKED | Blocked, needs unblocking | 1 |
| IN_PROGRESS | Currently being worked on | 2 |
| NEW | Not started yet | 3 |
| DONE | Completed | 4 |
| CANCELLED | Cancelled | 5 |
| Unmapped status | Handled as default fallback | 99 |

A standard statement:

~~~sql
SELECT id, trang_thai
FROM cong_viec
ORDER BY trang_thai ASC;
~~~

sorts only alphabetically. For instance, CANCELLED would appear before DONE, IN_PROGRESS, and NEW. That is not the processing order a support team needs.

A CASE expression can produce numeric ranks like this:

~~~sql
CASE trang_thai
    WHEN 'BLOCKED' THEN 1
    WHEN 'IN_PROGRESS' THEN 2
    WHEN 'NEW' THEN 3
    WHEN 'DONE' THEN 4
    WHEN 'CANCELLED' THEN 5
    ELSE 99
END
~~~

When this expression is placed in ORDER BY with ASC direction, rank **1** comes before rank **2**, followed by 3, 4, 5, and 99. These numbers are priority conventions, not values stored in the status column.

## 2. Two Forms of CASE to Know

### 2.1. Simple CASE: Mapping a Single Value

~~~sql
CASE trang_thai
    WHEN 'BLOCKED' THEN 1
    WHEN 'IN_PROGRESS' THEN 2
    WHEN 'NEW' THEN 3
    WHEN 'DONE' THEN 4
    WHEN 'CANCELLED' THEN 5
    ELSE 99
END
~~~

Simple CASE is used when comparing **one expression** against specific values. It is a concise way to map status codes or priority levels to ranks.

Structure:

~~~sql
CASE bieu_thuc
    WHEN gia_tri_1 THEN ket_qua_1
    WHEN gia_tri_2 THEN ket_qua_2
    ELSE ket_qua_mac_dinh
END
~~~

### 2.2. Searched CASE: Using Conditions

~~~sql
CASE
    WHEN trang_thai = 'BLOCKED' THEN 1
    WHEN trang_thai = 'IN_PROGRESS' THEN 2
    WHEN trang_thai = 'NEW' THEN 3
    WHEN trang_thai = 'DONE' THEN 4
    WHEN trang_thai = 'CANCELLED' THEN 5
    ELSE 99
END
~~~

Searched CASE allows complex conditions such as AND, OR, date comparisons, monetary comparisons, or NULL checks. It is the right choice when priority depends on **multiple columns at once**.

### 2.3. The First Matching WHEN Branch Determines the Result

~~~sql
CASE
    WHEN muc_do IN ('CRITICAL', 'HIGH') THEN 2
    WHEN muc_do = 'CRITICAL' THEN 1
    ELSE 3
END
~~~

For CRITICAL, the first branch already matches and CASE returns **2**, not 1. To put CRITICAL before HIGH, place the more specific branch first:

~~~sql
CASE
    WHEN muc_do = 'CRITICAL' THEN 1
    WHEN muc_do = 'HIGH' THEN 2
    ELSE 3
END
~~~

**Branch order matters when conditions overlap.** With a simple CASE mapping distinct strings, branches usually do not overlap; with searched CASE, pay close attention.

### 2.4. CASE Returns Typed Values

For ranking purposes, have all THEN and ELSE branches return **integers**. Mixing numbers with a string that cannot be cast to a number can raise a data type error in PostgreSQL:

~~~sql
-- Avoid writing:
CASE
    WHEN trang_thai = 'BLOCKED' THEN 1
    ELSE 'end_of_list'
END
~~~

Replace with:

~~~sql
CASE
    WHEN trang_thai = 'BLOCKED' THEN 1
    ELSE 99
END
~~~

CASE is an **SQL expression**, not a data-modification command. Ranking with CASE does not write 1 or 99 into the table.

## 3. Preparing Practice Data

Use PostgreSQL in a **sandbox test database**. Create a temporary table so other business tables are unaffected. Temporary tables exist for the duration of the session, so run the examples within the same connection session.

~~~sql
CREATE TEMP TABLE case_cong_viec (
    id INTEGER PRIMARY KEY,
    tieu_de VARCHAR(100) NOT NULL,
    trang_thai VARCHAR(20) NOT NULL
        CHECK (trang_thai IN (
            'BLOCKED', 'IN_PROGRESS', 'NEW',
            'DONE', 'CANCELLED', 'ON_HOLD'
        )),
    muc_do VARCHAR(20)
        CHECK (muc_do IN ('CRITICAL', 'HIGH', 'MEDIUM', 'LOW')),
    han_xu_ly DATE,
    ngay_tao TIMESTAMP NOT NULL
);

INSERT INTO case_cong_viec
    (id, tieu_de, trang_thai, muc_do, han_xu_ly, ngay_tao)
VALUES
    (101, 'Login error', 'BLOCKED', 'CRITICAL',
     DATE '2026-11-15', TIMESTAMP '2026-11-10 09:00:00'),
    (102, 'Send reminder email', 'NEW', 'LOW',
     NULL, TIMESTAMP '2026-11-10 10:00:00'),
    (103, 'Inventory sync', 'IN_PROGRESS', 'HIGH',
     DATE '2026-11-16', TIMESTAMP '2026-11-11 08:30:00'),
    (104, 'Fix checkout screen', 'IN_PROGRESS', 'CRITICAL',
     DATE '2026-11-14', TIMESTAMP '2026-11-12 14:00:00'),
    (105, 'Write documentation', 'DONE', 'MEDIUM',
     NULL, TIMESTAMP '2026-11-09 12:00:00'),
    (106, 'Test API', 'NEW', 'HIGH',
     DATE '2026-11-18', TIMESTAMP '2026-11-12 09:00:00'),
    (107, 'Cancel old task', 'CANCELLED', 'LOW',
     NULL, TIMESTAMP '2026-11-07 07:00:00'),
    (108, 'Review policy', 'BLOCKED', NULL,
     DATE '2026-11-17', TIMESTAMP '2026-11-13 15:00:00'),
    (109, 'Evaluate performance', 'ON_HOLD', 'MEDIUM',
     DATE '2026-11-20', TIMESTAMP '2026-11-11 10:00:00'),
    (110, 'Log analysis', 'NEW', 'HIGH',
     DATE '2026-11-13', TIMESTAMP '2026-11-13 16:00:00');
~~~

The table has **10 tasks**. Both muc_do and han_xu_ly are nullable. The status ON_HOLD is valid, yet intentionally omitted from the business rank mapping to demonstrate the role of ELSE.

Inspect the data:

~~~sql
SELECT id, tieu_de, trang_thai, muc_do, han_xu_ly
FROM case_cong_viec
ORDER BY id;
~~~

## 4. Sorting Statuses with CASE in ORDER BY

~~~sql
SELECT id, tieu_de, trang_thai
FROM case_cong_viec
ORDER BY
    CASE trang_thai
        WHEN 'BLOCKED' THEN 1
        WHEN 'IN_PROGRESS' THEN 2
        WHEN 'NEW' THEN 3
        WHEN 'DONE' THEN 4
        WHEN 'CANCELLED' THEN 5
        ELSE 99
    END ASC,
    id ASC;
~~~

Result:

| Position | id | trang_thai | CASE Rank |
|---:|---:|---|---:|
| 1 | 101 | BLOCKED | 1 |
| 2 | 108 | BLOCKED | 1 |
| 3 | 103 | IN_PROGRESS | 2 |
| 4 | 104 | IN_PROGRESS | 2 |
| 5 | 102 | NEW | 3 |
| 6 | 106 | NEW | 3 |
| 7 | 110 | NEW | 3 |
| 8 | 105 | DONE | 4 |
| 9 | 107 | CANCELLED | 5 |
| 10 | 109 | ON_HOLD | 99 |

The two BLOCKED rows sharing rank 1 are further sorted by id ASC; thus 101 appears before 108. ON_HOLD falls into ELSE and goes to the end.

### 4.1. Displaying the Rank for Easy Verification

~~~sql
SELECT
    id,
    trang_thai,
    CASE trang_thai
        WHEN 'BLOCKED' THEN 1
        WHEN 'IN_PROGRESS' THEN 2
        WHEN 'NEW' THEN 3
        WHEN 'DONE' THEN 4
        WHEN 'CANCELLED' THEN 5
        ELSE 99
    END AS hang_trang_thai
FROM case_cong_viec
ORDER BY hang_trang_thai, id;
~~~

In PostgreSQL, the SELECT alias hang_trang_thai can be referenced in ORDER BY. This column lets you visually verify how the ordering is computed.

### 4.2. ORDER BY Is Not WHERE

~~~sql
-- A: all tasks, with BLOCKED first.
SELECT id, trang_thai
FROM case_cong_viec
ORDER BY
    CASE WHEN trang_thai = 'BLOCKED' THEN 0 ELSE 1 END,
    id;
~~~

~~~sql
-- B: only BLOCKED tasks.
SELECT id, trang_thai
FROM case_cong_viec
WHERE trang_thai = 'BLOCKED'
ORDER BY id;
~~~

A returns **10 rows**, while B returns **2 rows**. ORDER BY only changes positions within the result set; WHERE filters out non-matching rows.

## 5. The Role of ELSE and NULL

If CASE omits ELSE, any unmatched value returns **NULL**:

~~~sql
CASE trang_thai
    WHEN 'BLOCKED' THEN 1
    WHEN 'IN_PROGRESS' THEN 2
    WHEN 'NEW' THEN 3
    WHEN 'DONE' THEN 4
    WHEN 'CANCELLED' THEN 5
END
~~~

For ON_HOLD, the sort key becomes NULL. Where NULL sits during sorting depends on the DBMS and sort direction: in PostgreSQL, ASC puts NULL last by default and DESC puts NULL first by default. Other DBMSs may use different rules.

**ELSE 99** sets an explicit policy: unranked statuses receive a large value and fall at the end under ASC. When business adds a new status, consider updating the mapping; do not let ELSE silently hide an important case.

For nullable columns, a simple CASE with a WHEN NULL branch cannot check for missing values like an equality test. Use searched CASE with IS NULL instead:

~~~sql
CASE
    WHEN muc_do IS NULL THEN 99
    WHEN muc_do = 'CRITICAL' THEN 1
    WHEN muc_do = 'HIGH' THEN 2
    WHEN muc_do = 'MEDIUM' THEN 3
    WHEN muc_do = 'LOW' THEN 4
    ELSE 99
END
~~~

In SQL, equality comparison against NULL never evaluates to TRUE. Writing WHEN muc_do = NULL will never match rows where muc_do is NULL.

## 6. Sorting by Multiple Business Criteria

A real-world list might require:

1. **Status**: BLOCKED, IN_PROGRESS, NEW, DONE, CANCELLED, others.
2. **Severity**: CRITICAL, HIGH, MEDIUM, LOW, unclassified.
3. **Due date**: earlier dates first, missing due dates later.
4. **ID**: final tie-breaker.

Expressions in ORDER BY are compared **from left to right**. When two rows tie on the first criterion, SQL evaluates the second, and so on.

~~~sql
SELECT id, tieu_de, trang_thai, muc_do, han_xu_ly
FROM case_cong_viec
ORDER BY
    CASE trang_thai
        WHEN 'BLOCKED' THEN 1
        WHEN 'IN_PROGRESS' THEN 2
        WHEN 'NEW' THEN 3
        WHEN 'DONE' THEN 4
        WHEN 'CANCELLED' THEN 5
        ELSE 99
    END ASC,
    CASE muc_do
        WHEN 'CRITICAL' THEN 1
        WHEN 'HIGH' THEN 2
        WHEN 'MEDIUM' THEN 3
        WHEN 'LOW' THEN 4
        ELSE 99
    END ASC,
    CASE WHEN han_xu_ly IS NULL THEN 1 ELSE 0 END ASC,
    han_xu_ly ASC,
    id ASC;
~~~

Result:

| Position | id | trang_thai | muc_do | han_xu_ly |
|---:|---:|---|---|---|
| 1 | 101 | BLOCKED | CRITICAL | 2026-11-15 |
| 2 | 108 | BLOCKED | NULL | 2026-11-17 |
| 3 | 104 | IN_PROGRESS | CRITICAL | 2026-11-14 |
| 4 | 103 | IN_PROGRESS | HIGH | 2026-11-16 |
| 5 | 110 | NEW | HIGH | 2026-11-13 |
| 6 | 106 | NEW | HIGH | 2026-11-18 |
| 7 | 102 | NEW | LOW | NULL |
| 8 | 105 | DONE | MEDIUM | NULL |
| 9 | 107 | CANCELLED | LOW | NULL |
| 10 | 109 | ON_HOLD | MEDIUM | 2026-11-20 |

Tasks 104 and 103 are both IN_PROGRESS, yet CRITICAL precedes HIGH. Tasks 110 and 106 are both NEW/HIGH, so due date Nov 13 precedes Nov 18.

**The order of expressions determines priority.** Placing due date before status could let a NEW task with an early due date appear ahead of a BLOCKED task even when the original rule required the opposite.

### 6.1. Using ASC and DESC on Different Keys

~~~sql
SELECT id, trang_thai, ngay_tao
FROM case_cong_viec
ORDER BY
    CASE trang_thai
        WHEN 'BLOCKED' THEN 1
        WHEN 'IN_PROGRESS' THEN 2
        WHEN 'NEW' THEN 3
        ELSE 99
    END ASC,
    ngay_tao DESC,
    id DESC;
~~~

Statuses with smaller numeric ranks still appear first; within the same status, **newer** tasks come first. One ORDER BY expression does not have to use the same direction as the others.

## 7. Using CASE to Place NULL Where Wanted

Suppose tasks **with a due date** should come before tasks **without a due date**:

~~~sql
SELECT id, han_xu_ly
FROM case_cong_viec
ORDER BY
    CASE
        WHEN han_xu_ly IS NULL THEN 1
        ELSE 0
    END,
    han_xu_ly ASC,
    id ASC;
~~~

The first expression separates rows into dated (rank 0) and undated (rank 1); the second sorts actual dates within the dated group.

PostgreSQL provides equivalent syntax for this:

~~~sql
SELECT id, han_xu_ly
FROM case_cong_viec
ORDER BY han_xu_ly ASC NULLS LAST, id;
~~~

However, NULLS FIRST/LAST is not supported uniformly across all SQL dialects. A CASE checking IS NULL expresses consistent behavior more portably across database systems.

Some queries use COALESCE with an extreme date like DATE '9999-12-31' to replace NULL. That depends on the valid date domain, can collide with real dates, and blurs the distinction between missing data and actual timestamps. When you only need to partition NULLs, CASE is clearer.

If you want **undated tasks first**, flip the CASE outputs:

~~~sql
ORDER BY
    CASE WHEN han_xu_ly IS NULL THEN 0 ELSE 1 END,
    han_xu_ly ASC,
    id
~~~

## 8. Searched CASE: Status and Due Date

Requirement: **open, overdue tasks must appear first**. This lesson uses a fixed reference date of Nov 14, 2026 so practice results do not change depending on when you run them. Real applications can pass a date parameter or use CURRENT_DATE where appropriate.

~~~sql
SELECT id, tieu_de, trang_thai, han_xu_ly
FROM case_cong_viec
ORDER BY
    CASE
        WHEN trang_thai NOT IN ('DONE', 'CANCELLED')
         AND han_xu_ly < DATE '2026-11-14'
        THEN 0
        ELSE 1
    END,
    han_xu_ly ASC NULLS LAST,
    id;
~~~

Task **110 — Log analysis** is due Nov 13 and still NEW, so it falls into rank 0. Tasks due exactly on Nov 14 are not considered **overdue** because the condition uses strictly less-than.

If you omit the status check, already-completed tasks with old due dates could be pushed to the top, violating the goal of surfacing open work.

### 8.1. Specific Conditions Must Precede Broad Conditions

Suppose you want this order:

1. Overdue **and CRITICAL**.
2. Overdue at other severity levels.
3. Not overdue, but CRITICAL.
4. All remaining cases.

~~~sql
SELECT id, trang_thai, muc_do, han_xu_ly
FROM case_cong_viec
ORDER BY
    CASE
        WHEN han_xu_ly < DATE '2026-11-14'
         AND muc_do = 'CRITICAL'
         AND trang_thai NOT IN ('DONE', 'CANCELLED')
        THEN 1

        WHEN han_xu_ly < DATE '2026-11-14'
         AND trang_thai NOT IN ('DONE', 'CANCELLED')
        THEN 2

        WHEN muc_do = 'CRITICAL'
         AND trang_thai NOT IN ('DONE', 'CANCELLED')
        THEN 3

        ELSE 4
    END,
    id;
~~~

The overdue-and-CRITICAL branch must precede the general overdue branch. Reversing them would cause a task meeting both conditions to match the broader branch first and receive rank 2.

### 8.2. NULL When Evaluating Date Conditions

When the due date is NULL, comparing han_xu_ly less than the reference date yields UNKNOWN. That WHEN branch is not selected, and CASE moves on to subsequent branches or ELSE.

If you want tasks **without a due date** prioritized for review, add an explicit condition:

~~~sql
CASE
    WHEN han_xu_ly IS NULL
     AND trang_thai NOT IN ('DONE', 'CANCELLED')
    THEN 0
    WHEN han_xu_ly < DATE '2026-11-14'
     AND trang_thai NOT IN ('DONE', 'CANCELLED')
    THEN 1
    ELSE 2
END
~~~

Do not rely on NULL accidentally falling into ELSE and assume that matches the business requirement.

## 9. Special Priority Patterns

### 9.1. Pinning a Specific Task to the Top

~~~sql
SELECT id, tieu_de, trang_thai
FROM case_cong_viec
ORDER BY
    CASE WHEN id = 104 THEN 0 ELSE 1 END,
    ngay_tao DESC,
    id;
~~~

ID 104 receives rank 0 and sits at the top, while all other IDs are sorted by newest creation time. This is the **pinned item** pattern. In real systems, the list of pinned tasks can be passed from the application or stored as data rather than hard-coded into every SQL query.

### 9.2. Different Time Sort Directions per Group

Suppose within the BLOCKED group, older tasks must come first to clear the backlog; outside the BLOCKED group, newer tasks come first.

~~~sql
SELECT id, trang_thai, ngay_tao
FROM case_cong_viec
ORDER BY
    CASE WHEN trang_thai = 'BLOCKED' THEN 0 ELSE 1 END,
    CASE
        WHEN trang_thai = 'BLOCKED' THEN ngay_tao
        ELSE NULL
    END ASC,
    CASE
        WHEN trang_thai <> 'BLOCKED' THEN ngay_tao
        ELSE NULL
    END DESC,
    id;
~~~

The first key splits the groups. The second time key only holds values for BLOCKED with ASC; the third key only holds values for the remaining group with DESC. Splitting keys like this expresses opposite sort rules in the same ORDER BY.

### 9.3. Display Labels Distinct from Rank Keys

~~~sql
SELECT
    id,
    CASE trang_thai
        WHEN 'BLOCKED' THEN 'Needs unblocking'
        WHEN 'IN_PROGRESS' THEN 'In progress'
        WHEN 'NEW' THEN 'Not started'
        WHEN 'DONE' THEN 'Done'
        WHEN 'CANCELLED' THEN 'Cancelled'
        ELSE 'Other'
    END AS nhan_hien_thi
FROM case_cong_viec
ORDER BY
    CASE trang_thai
        WHEN 'BLOCKED' THEN 1
        WHEN 'IN_PROGRESS' THEN 2
        WHEN 'NEW' THEN 3
        WHEN 'DONE' THEN 4
        WHEN 'CANCELLED' THEN 5
        ELSE 99
    END,
    id;
~~~

Human-readable display labels are used for presentation, while numeric ranks are used for sorting. If you ORDER BY on the display label, the order depends on collation and may not match the intended priority order.

## 10. Establishing Deterministic Order for Pagination

If you only ORDER BY the status CASE expression, many rows share the same rank. SQL **does not guarantee the order among rows that match on all ORDER BY keys**. One run may return NEW tasks as 102, 106, 110; another run may change when the execution plan or underlying data changes.

For paginated screens, add a **unique** final criterion, such as primary key id:

~~~sql
ORDER BY
    CASE trang_thai
        WHEN 'BLOCKED' THEN 1
        WHEN 'IN_PROGRESS' THEN 2
        WHEN 'NEW' THEN 3
        ELSE 99
    END,
    id
~~~

This determines the order for **the dataset at query time**. It does not automatically create an immutable snapshot across multiple page loads when other users modify data.

### 10.1. LIMIT and OFFSET in PostgreSQL

Example first page of size 4, ordered by status → severity → due date → ID:

~~~sql
SELECT id, tieu_de, trang_thai, muc_do, han_xu_ly
FROM case_cong_viec
ORDER BY
    CASE trang_thai
        WHEN 'BLOCKED' THEN 1
        WHEN 'IN_PROGRESS' THEN 2
        WHEN 'NEW' THEN 3
        WHEN 'DONE' THEN 4
        WHEN 'CANCELLED' THEN 5
        ELSE 99
    END,
    CASE muc_do
        WHEN 'CRITICAL' THEN 1
        WHEN 'HIGH' THEN 2
        WHEN 'MEDIUM' THEN 3
        WHEN 'LOW' THEN 4
        ELSE 99
    END,
    CASE WHEN han_xu_ly IS NULL THEN 1 ELSE 0 END,
    han_xu_ly ASC,
    id ASC
LIMIT 4 OFFSET 0;
~~~

**Page 1:** 101, 108, 104, 103.

Change the last line to:

~~~sql
LIMIT 4 OFFSET 4;
~~~

**Page 2:** 110, 106, 102, 105.

With 1-based page numbering, OFFSET is typically (page_number - 1) × page_size. LIMIT/OFFSET values passed by an application should be validated so they are not excessive or invalid.

### 10.2. Why Can OFFSET Duplicate or Skip Rows?

Suppose a user views page 1, and then a NEW task changes status to BLOCKED before they view page 2. It can move toward the top of the list. When running OFFSET 4 for page 2, the server skips the first four rows **of the new dataset**, not strictly the four rows seen in the previous query.

A unique ID resolves ties, but does not prevent concurrent modifications. If a more stable experience is needed, consider **keyset pagination** or snapshots depending on requirements.

## 11. Keyset Pagination with a CASE Key

Keyset pagination (cursor pagination) fetches rows that come **after the key of the last row on the previous page**. When sorting by status and ID, the cursor must contain both.

### 11.1. Computing the Rank Key with a CTE

~~~sql
WITH ranked AS (
    SELECT
        id,
        tieu_de,
        trang_thai,
        CASE trang_thai
            WHEN 'BLOCKED' THEN 1
            WHEN 'IN_PROGRESS' THEN 2
            WHEN 'NEW' THEN 3
            WHEN 'DONE' THEN 4
            WHEN 'CANCELLED' THEN 5
            ELSE 99
        END AS hang_trang_thai
    FROM case_cong_viec
)
SELECT id, trang_thai, hang_trang_thai
FROM ranked
ORDER BY hang_trang_thai, id
LIMIT 3;
~~~

First page:

| id | hang_trang_thai |
|---:|---:|
| 101 | 1 |
| 108 | 1 |
| 103 | 2 |

The end-of-page cursor is **rank 2, ID 103**, not just ID 103.

### 11.2. Fetching Rows After the Cursor

PostgreSQL supports tuple comparison:

~~~sql
WITH ranked AS (
    SELECT
        id,
        trang_thai,
        CASE trang_thai
            WHEN 'BLOCKED' THEN 1
            WHEN 'IN_PROGRESS' THEN 2
            WHEN 'NEW' THEN 3
            WHEN 'DONE' THEN 4
            WHEN 'CANCELLED' THEN 5
            ELSE 99
        END AS hang_trang_thai
    FROM case_cong_viec
)
SELECT id, trang_thai, hang_trang_thai
FROM ranked
WHERE (hang_trang_thai, id) > (2, 103)
ORDER BY hang_trang_thai, id
LIMIT 3;
~~~

Result: **104, 102, 106**. When both keys are ascending and non-NULL, this can be expressed equivalently as:

~~~sql
WHERE hang_trang_thai > 2
   OR (hang_trang_thai = 2 AND id > 103)
~~~

If severity, due date, DESC directions, or NULLs are added, the cursor condition must reflect **all sort keys and directions**. You cannot simply copy this pair comparison directly for every complex ordering.

Keyset pagination avoids several issues of OFFSET, yet **does not create an immutable snapshot**. If ranks or data change between page views, the result set can still shift.

## 12. Avoiding Repeated CASE Expressions with Derived Tables or CTEs

If you want to both filter by rank and sort by rank, you might otherwise need to repeat CASE multiple times. In PostgreSQL, a SELECT alias works in ORDER BY, yet **cannot be used directly in WHERE at the same level**:

~~~sql
-- Invalid in PostgreSQL because WHERE does not know alias hang:
SELECT
    id,
    CASE WHEN trang_thai = 'BLOCKED' THEN 1 ELSE 9 END AS hang
FROM case_cong_viec
WHERE hang = 1;
~~~

Use a derived table:

~~~sql
SELECT dt.id, dt.trang_thai, dt.hang
FROM (
    SELECT
        id,
        trang_thai,
        CASE
            WHEN trang_thai = 'BLOCKED' THEN 1
            ELSE 9
        END AS hang
    FROM case_cong_viec
) AS dt
WHERE dt.hang = 1
ORDER BY dt.id;
~~~

Or use WITH/CTE to compute the rank once and filter/sort in the outer query. This keeps long queries readable and convenient when building cursors.

### 12.1. When Business Order Changes Frequently

If the status mapping changes frequently or multiple queries share the same rule, you can store ranks in a configuration table:

~~~sql
CREATE TEMP TABLE case_thu_tu_trang_thai (
    trang_thai VARCHAR(20) PRIMARY KEY,
    thu_tu INTEGER NOT NULL UNIQUE
);

INSERT INTO case_thu_tu_trang_thai (trang_thai, thu_tu)
VALUES
    ('BLOCKED', 1),
    ('IN_PROGRESS', 2),
    ('NEW', 3),
    ('DONE', 4),
    ('CANCELLED', 5);
~~~

Then JOIN:

~~~sql
SELECT
    cv.id,
    cv.trang_thai,
    COALESCE(tt.thu_tu, 99) AS hang_trang_thai
FROM case_cong_viec AS cv
LEFT JOIN case_thu_tu_trang_thai AS tt
    ON tt.trang_thai = cv.trang_thai
ORDER BY COALESCE(tt.thu_tu, 99), cv.id;
~~~

ON_HOLD has no mapping yet, so it receives rank 99. This approach lets you adjust rules via data, though you must control write permissions on configuration data and ensure missing ranks cannot cause unexpected consequences.

**CASE fits small, stable status sets; a configuration table fits ranks that need centralized management or frequent updates.**

## 13. ORDER BY CASE with GROUP BY, DISTINCT, and UNION

### 13.1. Sorting Status Groups

~~~sql
SELECT
    trang_thai,
    COUNT(*) AS so_cong_viec
FROM case_cong_viec
GROUP BY trang_thai
ORDER BY
    CASE trang_thai
        WHEN 'BLOCKED' THEN 1
        WHEN 'IN_PROGRESS' THEN 2
        WHEN 'NEW' THEN 3
        WHEN 'DONE' THEN 4
        WHEN 'CANCELLED' THEN 5
        ELSE 99
    END;
~~~

Result:

| trang_thai | so_cong_viec |
|---|---:|
| BLOCKED | 2 |
| IN_PROGRESS | 2 |
| NEW | 3 |
| DONE | 1 |
| CANCELLED | 1 |
| ON_HOLD | 1 |

GROUP BY aggregates and counts rows. CASE simply orders the grouped rows according to business order.

### 13.2. SELECT DISTINCT Imposes ORDER BY Restrictions

In PostgreSQL, SELECT DISTINCT requires that ORDER BY expressions appear appropriately in the SELECT list. If you only want a deduplicated list of statuses sorted by CASE, wrap it in a derived table:

~~~sql
SELECT dt.trang_thai
FROM (
    SELECT DISTINCT trang_thai
    FROM case_cong_viec
) AS dt
ORDER BY
    CASE dt.trang_thai
        WHEN 'BLOCKED' THEN 1
        WHEN 'IN_PROGRESS' THEN 2
        WHEN 'NEW' THEN 3
        WHEN 'DONE' THEN 4
        WHEN 'CANCELLED' THEN 5
        ELSE 99
    END;
~~~

### 13.3. UNION ALL and Sort Expressions

Some database engines restrict ORDER BY after UNION/UNION ALL to referencing only result columns. You can wrap the UNION in a derived table to sort with CASE:

~~~sql
SELECT dt.trang_thai
FROM (
    SELECT trang_thai
    FROM case_cong_viec
    WHERE trang_thai = 'BLOCKED'

    UNION ALL

    SELECT trang_thai
    FROM case_cong_viec
    WHERE trang_thai = 'NEW'
) AS dt
ORDER BY
    CASE dt.trang_thai
        WHEN 'BLOCKED' THEN 1
        WHEN 'NEW' THEN 2
        ELSE 99
    END,
    dt.trang_thai;
~~~

UNION ALL preserves duplicate rows: the sample dataset has two BLOCKED and three NEW rows. If each status should appear only once, use UNION or DISTINCT as required.

## 14. CASE in ORDER BY of Window Functions

The ROW_NUMBER() function has its own ORDER BY inside OVER (...):

~~~sql
SELECT
    id,
    trang_thai,
    ROW_NUMBER() OVER (
        ORDER BY
            CASE trang_thai
                WHEN 'BLOCKED' THEN 1
                WHEN 'IN_PROGRESS' THEN 2
                WHEN 'NEW' THEN 3
                WHEN 'DONE' THEN 4
                WHEN 'CANCELLED' THEN 5
                ELSE 99
            END,
            id
    ) AS so_thu_tu
FROM case_cong_viec
ORDER BY so_thu_tu;
~~~

**ORDER BY inside OVER** determines the numbering order; the **outermost ORDER BY** determines the display order. Without an outer ORDER BY, do not assume rows will appear in the exact sequence computed by ROW_NUMBER.

You can number rows within each status using PARTITION BY:

~~~sql
SELECT
    id,
    trang_thai,
    muc_do,
    ROW_NUMBER() OVER (
        PARTITION BY trang_thai
        ORDER BY
            CASE muc_do
                WHEN 'CRITICAL' THEN 1
                WHEN 'HIGH' THEN 2
                WHEN 'MEDIUM' THEN 3
                WHEN 'LOW' THEN 4
                ELSE 99
            END,
            id
    ) AS so_trong_nhom
FROM case_cong_viec
ORDER BY trang_thai, so_trong_nhom;
~~~

In the second query, each status group gets its own sequence. To sort **the groups** by business priority rather than alphabetically, add a CASE expression to the outer ORDER BY as well.

## 15. Do Not Rely on ORDER BY Inside a Subquery

Consider:

~~~sql
SELECT dt.id, dt.trang_thai
FROM (
    SELECT id, trang_thai
    FROM case_cong_viec
    ORDER BY
        CASE WHEN trang_thai = 'BLOCKED' THEN 0 ELSE 1 END,
        id
) AS dt;
~~~

Do not infer that the outer SELECT's results will **always** appear in the subquery's order. When final output order matters, place ORDER BY on the outermost query.

An ORDER BY inside a subquery can be meaningful when paired with LIMIT/FETCH to **choose which rows** enter the derived table. Yet presenting the final result still requires an outer ORDER BY. Some DBMSs, such as SQL Server, also impose specific restrictions on ORDER BY inside derived tables.

## 16. Performance of ORDER BY CASE

CASE builds an expression-based sort key. A regular index on the trang_thai column does not necessarily help the server return rows in CASE rank order, because lexicographical string order differs from business order.

On PostgreSQL, you can inspect the expected plan:

~~~sql
EXPLAIN
SELECT id, trang_thai
FROM case_cong_viec
ORDER BY
    CASE trang_thai
        WHEN 'BLOCKED' THEN 1
        WHEN 'IN_PROGRESS' THEN 2
        WHEN 'NEW' THEN 3
        ELSE 99
    END,
    id;
~~~

EXPLAIN reveals the optimizer's plan. For small tables, scanning and sorting can be trivial; for large tables, the plan depends on statistics, indexes, predicates, and PostgreSQL version.

When a CASE rule is used repeatedly on large datasets, consider:

- **Expression index** if the DBMS supports it and the expression aligns with the query plan.
- **Precomputed rank column or generated column** when the order is stable and heavily queried.
- **Rank configuration table** if business priority changes over time.
- **Filtering required rows before sorting** if it does not alter the query goal.
- **Keyset pagination** when browsing deep pages where OFFSET would be large.

Every optimization option carries storage, update, or maintenance overhead. Do not add them just because a small sample dataset uses CASE.

## 17. DBMS Differences

ORDER BY CASE is widely supported, though row-limiting syntax and NULL rules differ slightly.

| DBMS | CASE in ORDER BY | Notes |
|---|---|---|
| PostgreSQL | Yes | LIMIT/OFFSET, NULLS FIRST/LAST, expression indexes |
| MySQL/MariaDB | Yes | LIMIT/OFFSET, default NULL order may differ |
| SQL Server | Yes | OFFSET ... FETCH or TOP; no LIMIT |
| Oracle | Yes | FETCH FIRST ... ROWS ONLY on supported versions |
| SQLite | Yes | LIMIT/OFFSET, distinct data typing and optimizer behavior |

### 17.1. SQL Server

~~~sql
-- Example assuming table dbo.CongViec exists.
SELECT Id, TrangThai
FROM dbo.CongViec
ORDER BY
    CASE TrangThai
        WHEN 'BLOCKED' THEN 1
        WHEN 'IN_PROGRESS' THEN 2
        WHEN 'NEW' THEN 3
        ELSE 99
    END,
    Id
OFFSET 0 ROWS FETCH NEXT 20 ROWS ONLY;
~~~

This is a T-SQL sample; table and column names should be adjusted to match the actual database.

### 17.2. MySQL/MariaDB

~~~sql
SELECT id, trang_thai
FROM cong_viec
ORDER BY
    CASE trang_thai
        WHEN 'BLOCKED' THEN 1
        WHEN 'IN_PROGRESS' THEN 2
        WHEN 'NEW' THEN 3
        ELSE 99
    END,
    id
LIMIT 20 OFFSET 0;
~~~

### 17.3. Oracle

~~~sql
SELECT id, trang_thai
FROM cong_viec
ORDER BY
    CASE trang_thai
        WHEN 'BLOCKED' THEN 1
        WHEN 'IN_PROGRESS' THEN 2
        WHEN 'NEW' THEN 3
        ELSE 99
    END,
    id
FETCH FIRST 20 ROWS ONLY;
~~~

This example uses row-limiting syntax from Oracle versions that support it.

### 17.4. SQLite

~~~sql
SELECT id, trang_thai
FROM cong_viec
ORDER BY
    CASE trang_thai
        WHEN 'BLOCKED' THEN 1
        WHEN 'IN_PROGRESS' THEN 2
        WHEN 'NEW' THEN 3
        ELSE 99
    END,
    id
LIMIT 20;
~~~

The non-PostgreSQL examples reference a hypothetical table named cong_viec; the PostgreSQL DDL in Section 3 will not necessarily run verbatim on every DBMS.

**Collation:** when an ORDER BY criterion is a person's name or task title, Vietnamese text, uppercase, and lowercase order still depends on string comparison rules. CASE returns **numeric ranks** to order business groups, yet if you append a name as a secondary criterion, that name remains subject to collation.

## 18. Common Mistakes

| Pattern or assumption | Problem | Solution |
|---|---|---|
| ORDER BY trang_thai automatically sorts by business order | Sorts only by characters | Use CASE to map ranks |
| Omitting ELSE | Unmatched values return NULL | Set ELSE per policy |
| Using WHEN x = NULL | NULL comparison never yields TRUE | Use IS NULL |
| Rank 1 is highest priority yet using DESC | Larger ranks come first | Use ASC or assign ranks intentionally |
| Placing due date before status | Due date becomes primary criterion | Order expressions by priority |
| Omitting ID at the end of ORDER BY | Tied ranks have non-deterministic order | Add a unique key |
| Placing broad WHEN before specific WHEN | Specific condition gets shadowed | Check branch order |
| Mixing numbers and strings in CASE outputs | Can cause type conversion error | Use consistent return types |
| Having CASE in SELECT without ORDER BY | Computes rank without sorting | Add ORDER BY |
| Thinking ORDER BY in a subquery is enough | Outer order is not guaranteed | Put ORDER BY in the final SELECT |
| Assuming OFFSET never duplicates across pages | Data can change between loads | Consider cursor/snapshot |
| Assuming CASE speeds up queries on its own | Does not replace an index | Check EXPLAIN |

## 19. Practice Exercises and Solutions

The following exercises use the case_cong_viec table created in Section 3.

### Exercise 1. NEW Before IN_PROGRESS and BLOCKED

**Requirement:** an assignment screen wants NEW → IN_PROGRESS → BLOCKED → DONE → others, with ascending ID within the same status.

~~~sql
SELECT id, trang_thai
FROM case_cong_viec
ORDER BY
    CASE trang_thai
        WHEN 'NEW' THEN 1
        WHEN 'IN_PROGRESS' THEN 2
        WHEN 'BLOCKED' THEN 3
        WHEN 'DONE' THEN 4
        ELSE 99
    END,
    id;
~~~

**Results by group:** NEW: 102, 106, 110; IN_PROGRESS: 103, 104; BLOCKED: 101, 108; DONE: 105; remaining statuses: 107, 109.

### Exercise 2. Unassigned Severity Must Come First

**Requirement:** unclassified first, followed by CRITICAL, HIGH, MEDIUM, LOW.

~~~sql
SELECT id, muc_do
FROM case_cong_viec
ORDER BY
    CASE
        WHEN muc_do IS NULL THEN 0
        WHEN muc_do = 'CRITICAL' THEN 1
        WHEN muc_do = 'HIGH' THEN 2
        WHEN muc_do = 'MEDIUM' THEN 3
        WHEN muc_do = 'LOW' THEN 4
        ELSE 99
    END,
    id;
~~~

**Answer:** ID 108 comes first because muc_do is NULL. Next comes the CRITICAL group consisting of 101, 104.

### Exercise 3. Tasks Without a Due Date Come Last

~~~sql
SELECT id, han_xu_ly
FROM case_cong_viec
ORDER BY
    CASE WHEN han_xu_ly IS NULL THEN 1 ELSE 0 END,
    han_xu_ly,
    id;
~~~

**Result:** dated group ordered 110, 104, 101, 103, 108, 106, 109; undated group is 102, 105, 107.

### Exercise 4. Fetch the First Three Tasks by Business Status

~~~sql
SELECT id, trang_thai
FROM case_cong_viec
ORDER BY
    CASE trang_thai
        WHEN 'BLOCKED' THEN 1
        WHEN 'IN_PROGRESS' THEN 2
        WHEN 'NEW' THEN 3
        WHEN 'DONE' THEN 4
        WHEN 'CANCELLED' THEN 5
        ELSE 99
    END,
    id
LIMIT 3;
~~~

**Answer:** 101, 108, 103. With unchanged data, the next page using LIMIT 3 OFFSET 3 will return 104, 102, 106.

### Exercise 5. Explain Why a CASE Returns the Wrong Rank

~~~sql
CASE
    WHEN muc_do IN ('CRITICAL', 'HIGH') THEN 2
    WHEN muc_do = 'CRITICAL' THEN 1
    ELSE 3
END
~~~

**Answer:** CRITICAL receives rank 2 because the first branch matches and CASE stops evaluating. Move the dedicated CRITICAL branch ahead of the combined branch.

### Exercise 6. Count Tasks by Status Sorted in Business Order

~~~sql
SELECT trang_thai, COUNT(*) AS so_luong
FROM case_cong_viec
GROUP BY trang_thai
ORDER BY
    CASE trang_thai
        WHEN 'BLOCKED' THEN 1
        WHEN 'IN_PROGRESS' THEN 2
        WHEN 'NEW' THEN 3
        WHEN 'DONE' THEN 4
        WHEN 'CANCELLED' THEN 5
        ELSE 99
    END;
~~~

**Answer:** BLOCKED 2, IN_PROGRESS 2, NEW 3, DONE 1, CANCELLED 1, ON_HOLD 1.

### Exercise 7. ON_HOLD Must Appear Between NEW and DONE

~~~sql
SELECT id, trang_thai
FROM case_cong_viec
ORDER BY
    CASE trang_thai
        WHEN 'BLOCKED' THEN 1
        WHEN 'IN_PROGRESS' THEN 2
        WHEN 'NEW' THEN 3
        WHEN 'ON_HOLD' THEN 4
        WHEN 'DONE' THEN 5
        WHEN 'CANCELLED' THEN 6
        ELSE 99
    END,
    id;
~~~

**Answer:** ID 109 (ON_HOLD) appears after the NEW group and before DONE. The status values stored in the table do not need to be modified.

### Exercise 8. Fetch Three Rows After a Cursor

**Requirement:** order by status rank then ascending ID. The previous page's cursor is rank 2, ID 104.

~~~sql
WITH ranked AS (
    SELECT
        id,
        trang_thai,
        CASE trang_thai
            WHEN 'BLOCKED' THEN 1
            WHEN 'IN_PROGRESS' THEN 2
            WHEN 'NEW' THEN 3
            WHEN 'DONE' THEN 4
            WHEN 'CANCELLED' THEN 5
            ELSE 99
        END AS hang_trang_thai
    FROM case_cong_viec
)
SELECT id, trang_thai
FROM ranked
WHERE (hang_trang_thai, id) > (2, 104)
ORDER BY hang_trang_thai, id
LIMIT 3;
~~~

**Answer:** 102, 106, 110 — the three NEW tasks ordered by ID.

## 20. Takeaways

**ORDER BY CASE** translates business priority rules into explainable sort keys:

- Simple CASE fits mapping status codes; searched CASE fits evaluating multiple columns and compound conditions.
- WHEN branches are evaluated in order, and ELSE should define a clear policy for unmapped values.
- Multiple expressions in ORDER BY create **hierarchical** ordering: for example, status, severity, due date, then a unique key.
- Handle NULL deliberately and choose ASC/DESC to match the meaning of numeric ranks.
- When paginating, include a unique tie-breaker; OFFSET can shift positions when data changes, while cursors must carry all sort keys.
- For frequently changing rules, consider a rank configuration table; for large datasets, inspect the execution plan before optimizing.

By using CASE in ORDER BY properly, SQL lists reflect real operational workflows while keeping priority logic transparent and compatible with application pagination requirements.
