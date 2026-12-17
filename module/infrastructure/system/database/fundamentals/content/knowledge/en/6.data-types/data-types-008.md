# Boolean Values and Categorical Value Sets

In a customer support system, a ticket can be marked **urgent or not urgent**, belong to the **billing, technical, or account group**, and be in state **new, in progress, or resolved**. All three classify the ticket, yet they **should not be modeled with the same data type**:

- `is_urgent` answers a two-valued logical question—**true** or **false**—fitting the **Boolean** type.
- `category` accepts **one value from an allowed set of labels**, such as `billing`, `technical`, `account`.
- `status` represents **a state in a processing lifecycle**; there may be more than two states along with state-transition rules.

This lesson belongs to the **Data Types** chapter of the **DATABASE_FUNDAMENTALS** module. Picking the right types keeps the schema aligned with business rules, supports foundational SQL, controls `NULL`, enforces integrity constraints, and yields accurate queries. These decisions also affect indexes, transactions, concurrent updates, and how applications integrate with storage engines or analytical warehouses.

## 1. Distinguishing Booleans from Categorical Data

| Concept | What It Represents | Example | Key Considerations |
| --- | --- | --- | --- |
| **Boolean (logic)** | Truth value (true/false) for a proposition. | `is_urgent = TRUE` | In SQL, a nullable Boolean introduces an "unknown/missing" case; this is not a third Boolean value. |
| **Binary category** | One of exactly two business labels. | `delivery_method ∈ {pickup, shipping}` | Having two labels does not automatically mean Boolean; explicit option names can be clearer as codes. |
| **Nominal category** | One label from several, with no natural ordering. | `category ∈ {billing, technical, account}` | Never infer greater-than/less-than ordering between labels. |
| **Ordinal category** | One level from levels with a business ranking. | `priority ∈ {low, normal, high}` | Define order via explicit rules, not alphabetical order. |
| **Multi-label** | An entity can belong to multiple labels simultaneously. | A ticket has both `refund` and `vip` tags. | A single code column is insufficient; consider a junction table or suitable structure. |

A **value domain** specifies the allowed values an attribute may take. For example, the domain of `status` may be `{'new', 'in_progress', 'resolved'}`; the domain of a non-nullable Boolean is `{TRUE, FALSE}`.

**First design question:** does the attribute express a true/false proposition, one choice from a label set, a ranked level, or multiple simultaneous choices?

## 2. Boolean: Representing a True or False Proposition

Boolean fits when an attribute can be phrased as a **yes/no** question where both values have clear, consistent meaning:

| Attribute | `TRUE` Means | `FALSE` Means |
| --- | --- | --- |
| `is_urgent` | Requires priority handling. | Not marked urgent. |
| `email_opt_in` | User opted in to emails per defined rules. | User did not opt in or opted out per business definition. |
| `is_active` | Account is currently permitted to operate. | Account is currently disabled from operating. |
| `requires_review` | Must go through review step. | Review step not required. |

Column names should clearly state the **proposition** being asserted. Names like `flag`, `type`, or `value` reduce readability and often mask a future third state.

SQL example on a DBMS supporting the `BOOLEAN` type:

```sql
CREATE TABLE customer_preferences (
    customer_id BIGINT PRIMARY KEY,
    email_opt_in BOOLEAN NOT NULL DEFAULT FALSE
);

INSERT INTO customer_preferences (customer_id, email_opt_in)
VALUES
    (42, TRUE),
    (77, FALSE);

SELECT customer_id
FROM customer_preferences
WHERE email_opt_in = TRUE;
```

The result is customer `42`. `DEFAULT FALSE` supplies a default **when an insert omits the column**; it does not prove `FALSE` is the right business default in every situation. For marketing opt-in, for instance, you also need proper consent capture and audit tracking.

### 2.1. Is Boolean Just 0 and 1?

Semantically, **Boolean is a logical truth value**, not a numeric measurement. Some DBMSs store or represent `TRUE`/`FALSE` as `1`/`0`, yet you should not assume every DBMS permits writing `is_urgent = 1` interchangeably with `is_urgent = TRUE`.

Common differences:

- **PostgreSQL:** has a native `boolean` type and literals `TRUE`, `FALSE`, `NULL`.
- **MySQL:** `BOOLEAN`/`BOOL` is an alias for `TINYINT(1)`; it does not automatically block integers other than `0` and `1`. Add validation rules if a strict domain is required.
- **SQL Server:** commonly uses `bit`, allowing `0`, `1`, and `NULL`.
- **SQLite:** has no separate Boolean storage class; `TRUE` and `FALSE` map to integers `1` and `0`.

Therefore, the **logical design is universal**, while **DDL, column types, conversions, and constraints** must be verified on your specific DBMS. `BOOLEAN` examples in this lesson follow true-Boolean SQL semantics such as PostgreSQL's.

### 2.2. Booleans Only Make Sense When Truly Two-State

An order often moves through `draft`, `pending_payment`, `paid`, `shipped`, `cancelled`, or `refunded`. Using separate flags `is_paid`, `is_shipped`, `is_cancelled` easily permits contradictory combinations—like "shipped yet cancelled before payment"—if rules forbid them.

When an entity occupies **exactly one of several mutually exclusive states**, a single `status` column with valid codes is usually clearer. Still, certain traits can be **independent** of state: a paid order might carry `requires_manual_review`. Design starts from **business rules**, not minimizing column count.

## 3. NULL in Boolean Columns and SQL Three-Valued Logic

This is the most common source of bugs when using Booleans in SQL.

A `BOOLEAN NOT NULL` column has a logical domain of strictly `TRUE` and `FALSE`. When the column **allows `NULL`**, data falls into one of three situations:

| Column Value | Possible Interpretation |
| --- | --- |
| `TRUE` | Proposition confirmed true. |
| `FALSE` | Proposition confirmed false. |
| `NULL` | No determined value, not yet evaluated, missing data, or not applicable—must be defined by business rules. |

**`NULL` is not a third Boolean value alongside `TRUE`/`FALSE`.** In SQL, comparing against `NULL` yields the truth value **UNKNOWN**. This produces SQL's **three-valued logic**: `TRUE`, `FALSE`, and `UNKNOWN`.

For example, a system scores identity verification only after documents arrive. `verification_passed` might be defined as:

- `TRUE`: checked and passed.
- `FALSE`: checked and failed.
- `NULL`: no check result yet.

If the business must also distinguish "not started," "in review," "check cancelled," and "not applicable," a nullable Boolean **lacks sufficient semantics**; use an explicit categorical status column.

### 3.1. Truth Tables for NOT, AND, OR

**Negation `NOT`:**

| `p` | `NOT p` |
| --- | --- |
| `TRUE` | `FALSE` |
| `FALSE` | `TRUE` |
| `UNKNOWN` | `UNKNOWN` |

**Conjunction `AND`:**

| `p` | `q = TRUE` | `q = FALSE` | `q = UNKNOWN` |
| --- | --- | --- | --- |
| `p = TRUE` | TRUE | FALSE | UNKNOWN |
| `p = FALSE` | FALSE | FALSE | FALSE |
| `p = UNKNOWN` | UNKNOWN | FALSE | UNKNOWN |

**Disjunction `OR`:**

| `p` | `q = TRUE` | `q = FALSE` | `q = UNKNOWN` |
| --- | --- | --- | --- |
| `p = TRUE` | TRUE | TRUE | TRUE |
| `p = FALSE` | TRUE | FALSE | UNKNOWN |
| `p = UNKNOWN` | TRUE | UNKNOWN | UNKNOWN |

Notice that when one side is `FALSE`, `FALSE AND UNKNOWN` is still `FALSE`. When one side is `TRUE`, `TRUE OR UNKNOWN` is still `TRUE`. You cannot arbitrarily replace `UNKNOWN` with `FALSE` everywhere without changing query results.

### 3.2. WHERE Only Keeps Rows Evaluating to TRUE

If you query:

```sql
SELECT ticket_id
FROM service_tickets
WHERE verification_passed = FALSE;
```

rows with `verification_passed = NULL` **do not appear**. `NULL = FALSE` evaluates to `UNKNOWN`, and `WHERE` drops both `FALSE` and `UNKNOWN`.

To find rows **lacking a verification result**, use:

```sql
SELECT ticket_id
FROM service_tickets
WHERE verification_passed IS NULL;
```

To find all rows that **have not passed** (assuming business rules intentionally group "failed" and "unchecked"):

```sql
SELECT ticket_id
FROM service_tickets
WHERE verification_passed = FALSE
   OR verification_passed IS NULL;
```

Distinguish both groups in display and reports if they trigger different follow-up actions.

### 3.3. Never Compare NULL with `=`

These expressions:

```sql
verification_passed = NULL
verification_passed <> NULL
```

**never** return ordinary true/false results in standard SQL when comparing against `NULL`. To test for nullness:

```sql
verification_passed IS NULL
verification_passed IS NOT NULL
```

Some DBMSs offer null-safe equality operators, which should be clearly distinguished from standard `=`.

### 3.4. CHECK Can Let UNKNOWN Pass

The constraint:

```sql
CHECK (verification_passed IN (TRUE, FALSE))
```

**does not enforce non-nullness** in standard SQL: `CHECK` does not reject rows when the expression evaluates to `UNKNOWN`. If missing values must be forbidden, explicitly declare:

```sql
verification_passed BOOLEAN NOT NULL
```

If "not yet evaluated" is valid, keep it nullable while documenting its exact meaning and query behavior.

## 4. Categorical Value Sets: Representing Allowed Labels

A **categorical attribute** picks one or more labels from a defined set. Unlike free text, these labels should use **stable internal codes**, such as:

```text
category = {billing, technical, account}
status   = {new, in_progress, resolved}
priority = {low, normal, high}
```

Here:

- `category` is nominal: `billing` is neither greater nor less than `technical`.
- `status` represents workflow state: it may have **transition rules**, rather than a linear rank.
- `priority` is ordinal: `high` outranks `normal`, which outranks `low`.

**Do not substitute lexicographical string order for business ordering.** With `ORDER BY priority ASC`, alphabetical comparison puts `high` before `low`—not "lowest priority first."

For explicit business ordering, use:

```sql
SELECT ticket_id, priority
FROM service_tickets
ORDER BY CASE priority
    WHEN 'low' THEN 1
    WHEN 'normal' THEN 2
    WHEN 'high' THEN 3
    ELSE 99
END ASC, ticket_id ASC;
```

This illustrates ordering if the table includes a `priority` column; the full schema later does not declare `priority`. When categories live in a central lookup table, a `sort_order` column can be shared across queries.

### 4.1. Separate Internal Codes from Display Labels

Storing code `in_progress` in data while displaying "In Progress" in the UI offers major benefits:

- Changing display wording does not require updating historical records.
- Supports localization into multiple languages without altering stored codes.
- Prevents spelling variants like `In Progress`, `inprogress`, `đang xử lý`, `Dang xu ly`.
- Improves consistency when joining data between applications and analytical warehouses.

Codes still require **stable contracts and version governance**. Redefining the meaning of an existing code corrupts historical data interpretation even if the code string stays the same.

### 4.2. Single Label vs. Multiple Labels?

If each support ticket belongs to **one primary group**, a `category_code` column fits well. However, if a ticket can hold multiple tags like `vip`, `refund`, and `security_review`, storing `'vip,refund,security_review'` in one string column complicates:

- Validating allowed tags, catching duplicates, or handling bad delimiters.
- Matching an exact tag without partial-substring false positives.
- Adding/removing individual tags or joining tag metadata.

In a relational model, a many-to-many junction table is cleaner:

```sql
CREATE TABLE ticket_tags (
    ticket_id BIGINT NOT NULL,
    tag_code VARCHAR(30) NOT NULL,
    PRIMARY KEY (ticket_id, tag_code)
);
```

This snippet merely illustrates **storing (ticket, tag) pairs**, omitting foreign keys since parent tables are not declared here. In production, pair it with a tag catalog table and matching foreign keys.

## 5. Enforcing Categorical Domains in the Database

In a relational DBMS, three standard options are **`CHECK`**, **`ENUM` types**, and **lookup tables with foreign keys**.

| Representation | How It Works | Strengths | Limitations to Note |
| --- | --- | --- | --- |
| `VARCHAR` + `CHECK (... IN (...))` | String column checked against a fixed list of codes. | Explicit in DDL; fits small, stable lists. | Adding/removing values requires altering the constraint and running a schema migration. |
| DBMS-native `ENUM` | Type predefining accepted labels. | Concise; expresses domain at type level. | Syntax, adding/modifying values, sort order, and portability differ by DBMS. |
| **Lookup table + `FOREIGN KEY`** | One row per valid code; business table references it. | Easy to attach display labels, sort order, active flags, and metadata. | Adds a table, joins, and data governance; existence check alone does not restrict state transitions. |

No single option fits every scenario. For three stable codes, `CHECK` may suffice. When business users manage categories in an admin UI, need translations, or attach metadata, a **lookup table** usually pays off.

### 5.1. Using CHECK for Small Categories

Example:

```sql
CREATE TABLE support_ticket_categories_demo (
    ticket_id BIGINT PRIMARY KEY,
    category_code VARCHAR(20) NOT NULL
        CHECK (category_code IN ('billing', 'technical', 'account'))
);
```

The DBMS rejects values outside the allowed set **when constraints are supported and enforced**. Verify DBMS version/mode: never assume every engine enforces `CHECK` identically.

Declare `NOT NULL` separately if missing categories are forbidden.

### 5.2. Lookup Tables and Foreign Keys

Suppose support categories grow over time:

```sql
CREATE TABLE support_categories (
    category_code VARCHAR(20) PRIMARY KEY,
    label_vi VARCHAR(80) NOT NULL,
    is_selectable BOOLEAN NOT NULL DEFAULT TRUE
);

INSERT INTO support_categories (category_code, label_vi, is_selectable)
VALUES
    ('billing', 'Thanh toán', TRUE),
    ('technical', 'Kỹ thuật', TRUE),
    ('account', 'Tài khoản', TRUE);

CREATE TABLE support_tickets_by_category (
    ticket_id BIGINT PRIMARY KEY,
    category_code VARCHAR(20) NOT NULL,
    FOREIGN KEY (category_code)
        REFERENCES support_categories (category_code)
);
```

The foreign key prevents inserting a `category_code` absent from `support_categories`. However, `is_selectable = FALSE` is only metadata: **the foreign key does not automatically block assigning a retired category**. Application logic or additional checks must enforce "do not allow retired categories on new tickets."

When retiring a code, deleting its catalog row breaks foreign keys on historical tickets. Typically, keep historical rows, mark them unselectable, or migrate old data under control.

### 5.3. When to Consider ENUM?

Some DBMSs support `ENUM` natively; PostgreSQL, for instance, lets you define an enum type once and reuse it across columns. Because `ENUM` **varies significantly in implementation details**, the snippet below is *design pseudocode* only:

```text
DEFINE ENUM ticket_status = {new, in_progress, resolved}
status ticket_status NOT NULL
```

Do not run the snippet above verbatim as SQL. Before picking `ENUM`, investigate how your DBMS handles adding/removing/renaming labels, ordering, migrations, ORM mapping, and portability.

## 6. Complete Example: Designing a Support Ticket Table

Suppose requirements state:

- Each ticket has a unique ID and creation timestamp.
- `is_urgent` flag: **must be true or false**; defaults to non-urgent.
- `verification_passed` result: `TRUE` = checked and passed, `FALSE` = checked and failed, `NULL` = no result yet.
- `category_code`: one of `billing`, `technical`, `account`.
- `status`: one of `new`, `in_progress`, `resolved`.
- Tickets in `resolved` status must have `resolved_at`.

Here is an **illustrative PostgreSQL-compatible SQL** schema:

```sql
CREATE TABLE service_tickets (
    ticket_id BIGINT PRIMARY KEY,
    is_urgent BOOLEAN NOT NULL DEFAULT FALSE,
    verification_passed BOOLEAN,
    category_code VARCHAR(20) NOT NULL
        CHECK (category_code IN ('billing', 'technical', 'account')),
    status VARCHAR(20) NOT NULL DEFAULT 'new'
        CHECK (status IN ('new', 'in_progress', 'resolved')),
    created_at TIMESTAMP NOT NULL,
    resolved_at TIMESTAMP,
    CHECK (status <> 'resolved' OR resolved_at IS NOT NULL)
);
```

Insert sample data:

```sql
INSERT INTO service_tickets
    (ticket_id, is_urgent, verification_passed,
     category_code, status, created_at, resolved_at)
VALUES
    (1001, TRUE,  NULL,  'billing',   'new',
     '2026-12-10 09:00:00', NULL),
    (1002, FALSE, TRUE,  'technical', 'in_progress',
     '2026-12-11 11:00:00', NULL),
    (1003, TRUE,  FALSE, 'account',   'resolved',
     '2026-12-12 08:00:00', '2026-12-12 10:00:00'),
    (1004, FALSE, NULL,  'billing',   'new',
     '2026-12-13 14:00:00', NULL);
```

Inspect the data:

| ticket_id | is_urgent | verification_passed | category_code | status |
| ---: | --- | --- | --- | --- |
| 1001 | TRUE | NULL | billing | new |
| 1002 | FALSE | TRUE | technical | in_progress |
| 1003 | TRUE | FALSE | account | resolved |
| 1004 | FALSE | NULL | billing | new |

Here, `ticket_id` is the **primary key**. `NOT NULL` and `CHECK` enforce domain validity in the DBMS. However, they **do not** automatically enforce workflow rules such as "only transition `new → in_progress → resolved`"; enforcing **state transition order** requires transactional application validation or additional DBMS mechanisms.

### 6.1. Querying Booleans

Find urgent tickets:

```sql
SELECT ticket_id, category_code, status
FROM service_tickets
WHERE is_urgent = TRUE
ORDER BY ticket_id;
```

Result: `1001` and `1003`.

Find tickets that are both urgent **and verified as passed**:

```sql
SELECT ticket_id
FROM service_tickets
WHERE is_urgent = TRUE
  AND verification_passed = TRUE;
```

No rows match. Ticket 1001 has no result yet (`NULL`), while 1003 failed verification (`FALSE`). Never silently treat 1001's `NULL` as `TRUE`.

### 6.2. Distinguishing the Three Cases of a Nullable Boolean

```sql
SELECT
    ticket_id,
    CASE
        WHEN verification_passed = TRUE  THEN 'Đạt'
        WHEN verification_passed = FALSE THEN 'Không đạt'
        ELSE 'Chưa có kết quả'
    END AS verification_result
FROM service_tickets
ORDER BY ticket_id;
```

Result:

| ticket_id | verification_result |
| ---: | --- |
| 1001 | Chưa có kết quả |
| 1002 | Đạt |
| 1003 | Không đạt |
| 1004 | Chưa có kết quả |

In searched `CASE` expressions, a `WHEN` branch is chosen only when its condition evaluates to `TRUE`. For `NULL`, both comparisons evaluate to `UNKNOWN`, falling into `ELSE`.

### 6.3. Querying Categorical Value Sets

Count tickets by category:

```sql
SELECT category_code, COUNT(*) AS ticket_count
FROM service_tickets
GROUP BY category_code
ORDER BY category_code;
```

Result:

| category_code | ticket_count |
| --- | ---: |
| account | 1 |
| billing | 2 |
| technical | 1 |

Find open tickets in specific categories:

```sql
SELECT ticket_id, category_code, status
FROM service_tickets
WHERE category_code IN ('billing', 'account')
  AND status <> 'resolved'
ORDER BY ticket_id;
```

Returns `1001` and `1004`, since `1003` is `resolved`.

### 6.4. What DEFAULT, NOT NULL, and CHECK Protect

| Declaration | What Does It Protect? | What Does It NOT Protect? |
| --- | --- | --- |
| `DEFAULT FALSE` | Supplies a default when the column is omitted on insert. | Does not override explicit `NULL` passed by a caller if the column allows `NULL`. |
| `NOT NULL` | Prevents missing values in the column. | Does not ensure business validity without other constraints. |
| `CHECK (status IN (...))` | Blocks out-of-domain status codes when evaluated as `FALSE`. | Does not govern valid state transitions across updates. |
| `CHECK (status <> 'resolved' OR resolved_at IS NOT NULL)` | Blocks `resolved` status lacking a resolution timestamp. | Does not enforce `resolved_at >= created_at`, nor forbid `resolved_at` on non-resolved rows. |

In this schema, `status` is `NOT NULL`, so its `CHECK` always evaluates cleanly; in more complex constraints, analyze how `NULL` might evaluate a `CHECK` expression to `UNKNOWN`.

## 7. When Is a Single Categorical Column Not Enough?

A `status` column records the **current state**, yet cannot answer "which states did the ticket pass through and how long did it spend in each?"

When history is needed, consider an event/history table:

```sql
CREATE TABLE ticket_status_history (
    ticket_id BIGINT NOT NULL,
    changed_at TIMESTAMP NOT NULL,
    new_status VARCHAR(20) NOT NULL
        CHECK (new_status IN ('new', 'in_progress', 'resolved')),
    FOREIGN KEY (ticket_id) REFERENCES service_tickets(ticket_id)
);
```

This is an **illustrative skeleton**—it lacks a primary key for history rows and does not address two changes sharing the same timestamp. Real designs need an event ID or sequence number, transition rules, concurrency control, and consistency between history and current state.

For categorical data:

- **One choice from many:** one constrained code column may suffice.
- **Multiple simultaneous choices:** use a junction table or multi-valued structure.
- **State progression over time:** record change history if auditing or analytics require it.
- **Need display labels, ordering, retirement flags:** a lookup table usually helps.

## 8. Data Quality, Indexes, and Category Changes

### 8.1. Normalize Data Before Storage

Forms or APIs might submit the same status as `"In Progress"`, `"IN_PROGRESS"`, or `"đang xử lý"`. The application layer should normalize to the **canonical code** `in_progress` before saving, relying on DBMS constraints as the final safety net.

Note: whether string comparisons are case-sensitive depends on **collation**, DBMS, and settings. `CHECK` on strings alone does not guarantee uniform case handling across systems.

### 8.2. Indexes on Booleans or Low-Cardinality Columns

Because a Boolean takes only two values, column-level **selectivity** is low when rows are evenly split. Indexing `is_urgent` alone does not automatically speed up queries; benefit depends on table size, skew, filter ratio, and execution plan.

A frequent query:

```sql
SELECT ticket_id, created_at
FROM service_tickets
WHERE status = 'new'
ORDER BY created_at DESC, ticket_id DESC;
```

You might evaluate a composite index matching the filter and sort pattern:

```sql
CREATE INDEX idx_tickets_status_created
ON service_tickets(status, created_at DESC, ticket_id DESC);
```

This is an example for **performance evaluation**, not a blanket rule to index every table. Measure against real data and query plans; indexes add storage and write cost. Some DBMSs support **partial/filtered indexes** to target heavily queried values, though syntax and support vary.

### 8.3. Changing Categories Requires a Plan

Suppose support adds a `waiting_for_customer` status. Before deploying, determine:

1. New semantics and valid transitions.
2. What old data currently holds and whether backfills are needed.
3. Which `CHECK`, `ENUM`, or lookup tables must change.
4. Whether apps, APIs, reports, dashboards, sync jobs, and warehouses recognize the new code.
5. Rollout sequencing so old and new application versions stay compatible during deployment.

Updating a category set is therefore a direct example of **schema migration and data-contract governance**, not merely adding a dropdown option.

## 9. Common Confusions

| Confusion | Correct Understanding |
| --- | --- |
| "Booleans always hold strictly two states even when nullable." | Logical Boolean has `TRUE`/`FALSE`, yet nullable columns add missingness; SQL expressions can yield `UNKNOWN`. |
| "`NULL` is the same as `FALSE`." | `NULL` means no determined value, distinct from `FALSE`. |
| "`WHERE flag <> TRUE` returns `NULL` rows too." | Comparisons with `NULL` yield `UNKNOWN`; include `IS NULL` explicitly if missing rows are wanted. |
| "`CHECK (flag IN (TRUE, FALSE))` always forbids `NULL`." | Under standard SQL, `CHECK` passes `UNKNOWN`; add `NOT NULL`. |
| "Two labels always mean use Boolean." | Use Boolean for true/false propositions; two codes like `pickup`/`shipping` often communicate semantics better. |
| "Every status should be an `is_*` flag." | Multiple flags allow invalid combinations; a single status column fits mutually exclusive states better. |
| "Sorting `priority` alphabetically gives priority order." | Business order must be defined explicitly via `sort_order` or `CASE`. |
| "`ENUM` works the same in all DBMSs." | Support, syntax, and altering values vary by engine. |
| "A foreign key to a lookup table guarantees the code is still selectable." | Foreign keys only verify existence; retirement rules need extra enforcement. |
| "A status `CHECK` enforces valid state transitions." | `CHECK` validates row state; history and transition rules require additional business logic. |

## 10. Application Exercises

### Exercise 1 — Boolean or Category?

Pick the best representation for three attributes:

1. `is_urgent`: is the ticket urgent?
2. `payment_method`: `cash`, `card`, `bank_transfer`.
3. `priority`: `low`, `normal`, `high`.

**Suggested answer:** (1) Boolean; (2) nominal category with a controlled code set; (3) ordinal category with explicit sort ordering. One Boolean cannot adequately model priority levels.

### Exercise 2 — Handling NULL

Three rows have `verification_passed` values `TRUE`, `FALSE`, and `NULL`. Which rows does this query return?

```sql
SELECT ticket_id
FROM service_tickets
WHERE verification_passed = FALSE;
```

**Answer:** Only the `FALSE` row. The `NULL` row fails `WHERE` because the comparison yields `UNKNOWN`. To include unchecked rows, add `OR verification_passed IS NULL`.

### Exercise 3 — Reading Truth Tables

Evaluate:

- `TRUE AND UNKNOWN`
- `FALSE AND UNKNOWN`
- `FALSE OR UNKNOWN`
- `TRUE OR UNKNOWN`

**Answer:** `UNKNOWN`, `FALSE`, `UNKNOWN`, and `TRUE`, respectively.

### Exercise 4 — Choosing Constraints

The application requires `status` to be `new`, `in_progress`, or `resolved`. Given:

```sql
status VARCHAR(20) CHECK (status IN ('new', 'in_progress', 'resolved'))
```

what is missing?

**Answer:** `NOT NULL` if missing values are disallowed. In SQL, `CHECK` does not reject `NULL` because the expression evaluates to `UNKNOWN`.

### Exercise 5 — Multi-Label Design

A ticket can carry `refund`, `vip`, and `escalated` simultaneously. Why not rely on a single `is_refund` Boolean?

**Suggested answer:** A Boolean expresses only one proposition and cannot represent an open set of tags. In a relational model, use `ticket_tags(ticket_id, tag_code)` with a composite primary key, tag catalog, and foreign keys.

### Exercise 6 — Choosing CHECK vs. Lookup Table

Support manages many ticket categories, frequently adds new ones, edits Vietnamese/English labels, and retires older options from new selection.

**Suggested answer:** A lookup table with stable codes, multilingual labels, a selectable flag, and foreign keys is a strong candidate. Retirement checks must still be enforced at the appropriate layer; foreign keys only verify existence.

### Exercise 7 — Adding a New Status

An app adds `waiting_for_customer`. Beyond updating UI forms, what else must be checked?

**Suggested answer:** Domain updates in `CHECK`/`ENUM`/lookup tables, valid state transitions, legacy data, APIs, running app versions, reports, analytics pipelines, and backward-compatible rollout steps.

### Exercise 8 — Picking the Right Type for a Quantity

`priority` uses codes `low`, `normal`, `high`. To compute the "average priority" of support tickets, can you average the label strings directly?

**Answer:** No. If business goals genuinely require an average priority score, define a mapping like `low → 1`, `normal → 2`, `high → 3` (or a suitable scale) and clarify what the average means. With ordinal data, intervals between levels are **not inherently equal**; averaging assigned scores is a convention, not an intrinsic property of labels.

## Takeaways

**Booleans** model true/false propositions. **Categorical value sets** model allowed codes carrying nominal, ordinal, or lifecycle-state semantics. **`NULL`** must carry clear business meaning; in SQL, expressions involving `NULL` can yield `UNKNOWN`, so `WHERE`, `CHECK`, and comparisons require care.

When designing schemas, pick types from **business semantics**, apply `NOT NULL`, `CHECK`, `ENUM`, or **lookup tables with foreign keys** where appropriate, and separate **stored codes** from **display labels**. These simple choices make data easier to govern, query accurately, and evolve cleanly.
