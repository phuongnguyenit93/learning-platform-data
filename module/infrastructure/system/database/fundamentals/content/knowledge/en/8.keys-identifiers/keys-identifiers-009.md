# Why Display Sequence Numbers Are Not Identifiers

On a support ticket management screen, users see a **No.** (sequence number / STT) column with values 1, 2, 3, 4. When filtering to view only open tickets, a ticket previously on row 3 suddenly becomes row 2. When sorting oldest-first, it might become row 4. **That ticket's identity never changed**: only **its position within a displayed result** changed.

This lesson belongs to the **Keys and Identifiers** chapter of the **DATABASE_FUNDAMENTALS** module. We will distinguish display sequence numbers from primary keys, business codes, and genuinely stored ordering attributes; using `ORDER BY`, `ROW_NUMBER()`, SQL queries, `PRIMARY KEY`/`UNIQUE` constraints, pagination, and update/delete examples to design systems that always access the right record. This principle connects directly to the relational model, table structure, keys, integrity, concurrency, indexes, and data integration.

## 1. Four Concepts That Are Very Easy to Confuse

| Concept | Answers the Question | Example | Crucial Property |
| --- | --- | --- | --- |
| **Display sequence number (No. / STT)** | "Which position is this row currently sitting at in the list I'm viewing?" | 1, 2, 3 in the UI | Depends on filters, sort order, current page, and viewing time. |
| **Record identifier** | "Which exact record is this?" | `ticket_id = 7420` | Must be sufficiently stable and unique within its design scope to access the right entity. |
| **Primary key** | "Which column or set of columns does the DBMS use to uniquely identify rows in a table?" | `PRIMARY KEY (ticket_id)` | Enforced as unique and non-`NULL` at the database layer. |
| **Business ordering attribute** | "Where should this item stand according to business rules?" | `sort_position = 20` in a playlist | Stored data; can change when reordered, not automatically an identifier. |

**Practical rule:** Display sequence numbers are for **visual reading and scanning in a list**; primary keys or proper identifiers are for **viewing details, editing, deleting, linking, or recording history for an entity**.

Some UIs have a "Code" column holding a persistently stored business code such as `ORD-2026-0042` alongside a UI-generated "No." column. Both columns may display numbers, yet their roles are completely different.

## 2. Why Do Rows in the Relational Model Have No Fixed Position?

In the relational model, a table represents a relation composed of tuples; **the before/after position of rows is not a logical property of the relation**. SQL is free to return matching rows in any order unless the outermost query requests `ORDER BY`.

These two presentations carry identical information about two tickets:

| ticket_id | status |
| ---: | --- |
| 7420 | open |
| 7433 | open |

| ticket_id | status |
| ---: | --- |
| 7433 | open |
| 7420 | open |

Changing display order **does not turn ticket 7420 into ticket 7433**. Identifier values remain bound to their respective data rows.

### 2.1. Physical Order Is Not Presentation Order

The DBMS may store rows across data pages, inside index structures, across partitions, or in other storage formats. The optimizer may choose a table scan, index scan, join strategy, parallel execution, or another plan depending on load and statistics.

Even if a table has an index on its primary key or `INSERT` statements wrote rows in ascending order, the query:

```sql
SELECT ticket_id
FROM support_tickets;
```

**makes no promise** of returning rows in ascending `ticket_id` order. To guarantee that order, write:

```sql
SELECT ticket_id
FROM support_tickets
ORDER BY ticket_id ASC;
```

In an unordered query, results may **look stable across many runs**, yet that observation does not turn into a guarantee under SQL.

## 3. Sample Dataset: One Ticket, Many Display Positions

Suppose a support-ticket application uses the following table. Examples use standard SQL on an RDBMS supporting window functions, such as PostgreSQL; some pagination syntax, data types, or date/time handling may vary across DBMSs.

```sql
CREATE TABLE support_tickets (
    ticket_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    created_at TIMESTAMP NOT NULL,
    title VARCHAR(100) NOT NULL,
    status VARCHAR(20) NOT NULL
        CHECK (status IN ('open', 'closed'))
);

INSERT INTO support_tickets
    (ticket_id, customer_id, created_at, title, status)
VALUES
    (7405, 42, '2026-12-08 08:15:00', 'Cần hỗ trợ thanh toán', 'open'),
    (7412, 77, '2026-12-09 14:10:00', 'Đổi địa chỉ nhận hàng', 'open'),
    (7420, 42, '2026-12-09 14:10:00', 'Không thể đăng nhập', 'open'),
    (7429, 91, '2026-12-10 11:30:00', 'Yêu cầu hóa đơn', 'closed'),
    (7433, 77, '2026-12-10 11:30:00', 'Thay đổi lịch giao', 'open');
```

If the screen requests "**newest** tickets first; ties broken by larger ID first," the app sorts by `created_at DESC, ticket_id DESC`:

| List Display No. | ticket_id | created_at | status |
| ---: | ---: | --- | --- |
| 1 | **7433** | 2026-12-10 11:30:00 | open |
| 2 | **7429** | 2026-12-10 11:30:00 | closed |
| 3 | **7420** | 2026-12-09 14:10:00 | open |
| 4 | **7412** | 2026-12-09 14:10:00 | open |
| 5 | **7405** | 2026-12-08 08:15:00 | open |

When the user views only tickets with `status = 'open'`, the list becomes:

| Filtered List No. | ticket_id | status |
| ---: | ---: | --- |
| 1 | 7433 | open |
| 2 | **7420** | open |
| 3 | 7412 | open |
| 4 | 7405 | open |

**Ticket 7420 changed from No. 3 to No. 2**, yet `ticket_id` remains `7420`. If the user flips sort order to oldest-first, ticket 7420's display number shifts again without creating any new record.

### 3.1. Display Sequence Number Is a Context-Dependent Mapping

Think of it as:

```text
Display No. = f(filtered result set, sort rule, current page, read timestamp)

ticket_id = stored identifier of the ticket in the data
```

A display number has no unique meaning without specifying **which list, which sort order, which page, and which moment in time**. Meanwhile, a properly designed identifier lets the application pinpoint the exact same entity across different views.

```mermaid
flowchart LR
    A["Ticket with ticket_id = 7420"] --> B["List of all tickets"]
    A --> C["List where status = open"]
    A --> D["List sorted oldest to newest"]
    B --> E["No. 3"]
    C --> F["No. 2"]
    D --> G["No. 3 in sample dataset"]
    E --> H["Same ticket_id = 7420"]
    F --> H
    G --> H
```

Note: in the sample dataset, sorting **all** tickets by `created_at ASC, ticket_id ASC` yields 7405, 7412, 7420, 7429, 7433; so ticket 7420 also happens to get No. 3 in that view. This **does not prove display numbers are stable**: changing filters, inserting records, or sorting by another criterion can still shift its position.

## 4. Generating Display Sequence Numbers Properly in SQL

If a UI needs row numbers, the application can number the **already-sorted** result set. When asking the DBMS to compute display numbers, SQL provides the window function `ROW_NUMBER()`.

```sql
SELECT
    ROW_NUMBER() OVER (
        ORDER BY created_at DESC, ticket_id DESC
    ) AS display_no,
    ticket_id,
    title,
    status,
    created_at
FROM support_tickets
ORDER BY created_at DESC, ticket_id DESC;
```

In this query:

1. `ROW_NUMBER() OVER (...)` assigns **1, 2, 3, ...** to rows in the result set according to the window's specified ordering.
2. `ORDER BY` at the **end of the query** dictates the output display order.
3. `ticket_id` serves as the tie-breaker when two tickets share the same `created_at`. Because it is unique, the ordering is deterministic for **a single data snapshot**.
4. `display_no` is purely a **derived query column**—it is not stored in the table and does not become a primary key.

### 4.1. With Filters, ROW_NUMBER Numbers the Filtered Set

```sql
SELECT
    ROW_NUMBER() OVER (
        ORDER BY created_at DESC, ticket_id DESC
    ) AS display_no,
    ticket_id,
    status
FROM support_tickets
WHERE status = 'open'
ORDER BY created_at DESC, ticket_id DESC;
```

Displayed output:

| display_no | ticket_id |
| ---: | ---: |
| 1 | 7433 |
| 2 | 7420 |
| 3 | 7412 |
| 4 | 7405 |

Here `7420` sits at position 2 rather than 3 because the input set to the numbering step was filtered down to four rows.

### 4.2. What Happens If the Tie-Breaker Key Is Omitted?

If you write:

```sql
ROW_NUMBER() OVER (ORDER BY created_at DESC)
```

tickets with identical `created_at` values have no deterministic relative order. The `ROW_NUMBER` assigned to simultaneous tickets **can vary** when the DBMS chooses a different execution plan.

To make display numbers deterministic on a given dataset, include a **unique key** at the end of the sort list, such as `ORDER BY created_at DESC, ticket_id DESC`.

### 4.3. ROW_NUMBER vs. RANK / DENSE_RANK

Given three tickets on the same timestamp, a date-ordered result might use:

- `ROW_NUMBER()`: assigns distinct numbers to each row, e.g., 1, 2, 3; requires a tie-breaker to determine which row gets which number.
- `RANK()`: tied rows receive the same rank and leave gaps afterward, e.g., 1, 1, 3.
- `DENSE_RANK()`: tied rows receive the same rank without leaving gaps, e.g., 1, 1, 2.

These are **computed outputs driven by data and query**, not persistent row identifiers. Also note: `ROW_NUMBER() OVER (PARTITION BY status ORDER BY ...)` **restarts numbering from 1 within each status group**, so multiple rows across the full result can share display number 1 if they belong to different groups.

## 5. Why Never Use Display Numbers to View, Edit, or Delete Records?

Suppose in the current list, a user clicks **"Delete"** on row number 2. They intend to delete **ticket 7429**, not a record with `ticket_id = 2`, nor "whichever ticket happens to sit in second place" on a fresh query.

**Incorrect ways to pass info:**

```text
User clicks "Delete row 2"
Application sends: DELETE /tickets/2
Or application re-queries the list and picks the item at index 2
```

The first mistake confuses **display No. = 2** with **`ticket_id = 2`**. The second risks picking the wrong ticket if the list shifted due to new data, filters, or sorting.

**Correct way:** UI components carry both `display_no` and `ticket_id` in each row's internal data. When the user acts, the app **reads the `ticket_id` bound to the chosen row**.

```text
Displayed row:
{
  display_no: 2,
  ticket_id: 7429,
  title: "Yêu cầu hóa đơn"
}

User clicks "View details" on that row:
GET /tickets/7429

User clicks "Delete" after confirmation:
DELETE /tickets/7429
```

These calls are **API route illustrations**, not executed operations. The backend must verify caller identity and permissions before performing actions.

### 5.1. Updating in SQL Using the Real Key

Never write an update statement using a UI position:

```sql
-- SEMANTICALLY WRONG: display_no is not the table's key!
UPDATE support_tickets
SET status = 'closed'
WHERE ticket_id = :display_no;
```

Pass the **real ID**:

```sql
UPDATE support_tickets
SET status = 'closed'
WHERE ticket_id = :ticket_id;
```

`:ticket_id` is an **application-bound parameter**, not standalone SQL copy-pasteable across every DBMS; parameter syntax varies by driver/library.

**Do not trust an ID merely because it came from the UI.** The backend must verify access permissions, ticket existence, and business conditions. A primary key helps **locate the right row**; it does not prove the caller **is authorized to modify that row**.

### 5.2. Keys Alone Do Not Resolve All Concurrency Conflicts

If two people edit ticket 7429 simultaneously, both may use the right `ticket_id`, yet the later write overwrites the earlier person's changes. Consider transactions, update policies, or **optimistic concurrency control** via a version column.

For example, if the table adds a `version BIGINT NOT NULL` column, a conditional update can be:

```sql
UPDATE support_tickets
SET status = 'closed',
    version = version + 1
WHERE ticket_id = :ticket_id
  AND version = :expected_version;
```

If **0** rows are updated, the application must distinguish between a missing record, insufficient permissions (depending on security model), and a version conflict; never unconditionally report "saved successfully." This SQL snippet assumes **the `version` column has been added**; the initial sample table did not include it.

## 6. Sorting, Filtering, Pagination, and New Data All Shift Display Numbers

### 6.1. Changing Filters or Sort Order

Switching from "all tickets" to "open tickets only," or from "newest first" to "oldest first," changes the row set and order. Reassigning display numbers is the **expected** behavior for the new list, not a change in ticket codes.

### 6.2. Changing Pages: Page-Relative vs. List-Wide Numbers

Suppose each page holds two tickets, with two display conventions:

- **Per-page numbering:** every page starts at 1.
- **Full-result numbering:** page two starts at 3, page three starts at 5, assuming unchanged data and order.

With `LIMIT` and `OFFSET`, a SQL example is:

```sql
SELECT ticket_id, created_at, status
FROM support_tickets
ORDER BY created_at DESC, ticket_id DESC
LIMIT 2 OFFSET 2;
```

On the opening dataset, this query fetches **7420** and **7412** (page two). The UI might show full-result display numbers **3** and **4** using `offset + index_on_page + 1`, where `index_on_page` is zero-based.

Those numbers 3 and 4 **are not the IDs** of 7420 and 7412.

### 6.3. Adding or Deleting Records Shifts Display Numbers

If a new ticket `ticket_id = 7440` arrives with `created_at = '2026-12-11 08:00:00'`, it rises to the top of a newest-first list. Every existing ticket's display number increments by 1; **no ticket changes its ID**.

Likewise, deleting a ticket or changing its status so it no longer matches a filter shifts subsequent positions.

### 6.4. Having ORDER BY Still Does Not Freeze a List Over Time

`ORDER BY created_at DESC, ticket_id DESC` with a unique tie-breaker yields a **deterministic order over the set of rows visible at query time**. It does not freeze data between two HTTP requests.

For example, page one loads at 10:00 and page two loads at 10:01. A new ticket inserted at 10:00:30 can shift `OFFSET` on page two, causing duplicates or skipped rows across pages. When consistent browsing is needed:

- Consider **keyset pagination** using an appropriate sort-key tuple and cursor.
- Consider snapshots or fixed-set mechanisms per business contract.
- Regardless of method, ticket actions must still rely on **`ticket_id`**, never on display numbers.

A keyset example for descending order after a page's last ticket having timestamp `:last_created_at` and ID `:last_ticket_id`:

```sql
SELECT ticket_id, created_at, status
FROM support_tickets
WHERE created_at < :last_created_at
   OR (
       created_at = :last_created_at
       AND ticket_id < :last_ticket_id
   )
ORDER BY created_at DESC, ticket_id DESC
LIMIT 2;
```

When sorting descending, rows **after** the cursor have lexicographically smaller key tuples. `:last_*` represents safely bound parameters. With nullable columns, different sort keys, or filters, the predicate must be redesigned accordingly.

Keyset pagination avoids position shifts caused by inserts/deletes **ahead of the cursor**, yet **does not by itself provide a snapshot** when data changes between reads.

## 7. How Does a Primary Key Identify a Row?

In a relational table, a **primary key (`PRIMARY KEY`)** is a column or set of columns constrained by the DBMS to be **unique and non-`NULL`**. For example:

```sql
CREATE TABLE tickets_pk_demo (
    ticket_id BIGINT PRIMARY KEY,
    title VARCHAR(100) NOT NULL
);
```

No two distinct rows can share the same `ticket_id` in the table. Consequently:

```sql
SELECT ticket_id, title
FROM tickets_pk_demo
WHERE ticket_id = 7420;
```

can match **at most one row** in that table, regardless of which display number it currently has in the UI. If no row matches, the result is empty; a primary key **does not guarantee** the supplied ID always exists.

### 7.1. Candidate Keys, Primary Keys, and Alternate Keys

Distinguish further concepts:

- **Candidate key:** a minimal attribute set sufficient to uniquely identify a row per data/relation rules.
- **Primary key:** the key selected as the official identifier of the table and declared with a DBMS constraint.
- **Surrogate key:** an identifying value created solely for recognition, such as numeric `ticket_id` or UUID; not an inherent business property.
- **Natural key:** an attribute or set of attributes with pre-existing business meaning that qualifies as an identifier, such as a country code under a finalized standard.
- **Alternate key / additional unique key:** another identifier besides the primary key whose uniqueness the application also needs to preserve, typically enforced via `UNIQUE` with DBMS-appropriate `NULL` handling.

For instance, an app may use `ticket_id` as the primary key while having a `public_ticket_code` like `SUP-2026-0042` constrained unique for user lookups. A **persisted, unique display code** can be a business identifier; it is not a transient display sequence number computed from result position.

### 7.2. Composite Keys and Uniqueness Scope

Some entities have identifiers unique only **within a scope**. For instance, an invoice's line numbers may be unique within that invoice:

```sql
CREATE TABLE invoice_lines (
    invoice_id BIGINT NOT NULL,
    line_no INT NOT NULL,
    product_code VARCHAR(30) NOT NULL,
    quantity INT NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (invoice_id, line_no)
);
```

`line_no = 1` can appear on many different invoices. Only the **pair `(invoice_id, line_no)`** identifies a line in this schema.

Moreover, `line_no` here is a **persisted value** participating in the primary key, not a temporary display number from `ROW_NUMBER()`. If the app lets users drag-and-drop reorder lines, using `line_no` as both primary key and display position can force key changes and reference updates. In that case, consider separating a stable `line_id` from a mutable `sort_position`.

### 7.3. PRIMARY KEY Does Not Imply Natural Ordering

`ticket_id` might take values 7405, 7412, 7420, yet that **does not guarantee** those records were created in that order or that `SELECT` will return them in that order. Primary keys protect **identity**, while `ORDER BY` specifies **result order**.

## 8. Why Aren't Auto-Increment IDs Display Sequence Numbers Either?

Many apps use numeric IDs auto-generated by `IDENTITY`, `AUTO_INCREMENT`, `SEQUENCE`, or equivalents. Such IDs can resemble display sequence numbers because values often grow over time. However, their purpose is **issuing identifiers**, not producing gapless row numbers for display lists.

Common situations:

1. **Row deletions:** deleting ID 102 does not renumber IDs 103 and 104 down to 102 and 103.
2. **Aborted transactions or failed inserts:** some number generators consume a value before a transaction rolls back or a statement fails, leaving gaps.
3. **Concurrency:** multiple transactions obtain IDs and finish in different orders; a larger ID does not prove a transaction **committed** later.
4. **Partitioning or multiple nodes:** ID allocation may use disjoint ranges or avoid a single shared counter.
5. **Imports or migrations:** IDs may be preserved, remapped across systems, or assigned from legacy sources under custom rules.

| Misconception | Reality |
| --- | --- |
| "ID 105 is the 105th row." | Rows may have been deleted, numbers skipped, or data imported from elsewhere. |
| "Missing ID 104 means data was lost." | Gaps can be normal behavior of the number-allocation mechanism. |
| "A larger ID definitely means created or committed later." | No general guarantee, especially under concurrency and multiple generators. |
| "With an auto-increment ID, `SELECT` automatically sorts ascending." | To sort by ID, use `ORDER BY ticket_id`. |
| "IDs are secret so they can replace permission checks." | An ID is not proof the caller is authorized to access it. |

**Never try to "compact" or renumber primary keys to eliminate gaps**, as doing so can break foreign keys, saved URLs, audit logs, caches, and references from external systems.

## 9. If the Business Truly Needs Ordering, Model It as Data

There are **business-meaningful orders**: lesson order in a course, workflow steps, song order in a playlist, or drag-and-drop priority order. In those cases, store a dedicated attribute rather than conflating position with ID.

Example:

```sql
CREATE TABLE playlist_items (
    item_id BIGINT PRIMARY KEY,
    playlist_id BIGINT NOT NULL,
    song_id BIGINT NOT NULL,
    sort_position INT NOT NULL CHECK (sort_position > 0),
    UNIQUE (playlist_id, sort_position)
);
```

In this design:

- `item_id` identifies the playlist entry and stays stable across reordering.
- `sort_position` is the **stored position** within each playlist, mutable when reordered.
- `UNIQUE (playlist_id, sort_position)` prevents two items in the **same playlist** from occupying the same slot when enforced by the DBMS.
- You still must specify `ORDER BY sort_position, item_id` when **displaying** to make output order explicit.

Note: **swapping two rows' positions** under a `UNIQUE` constraint can cause a transient conflict if updated row-by-row. The application must pick an appropriate swap strategy, such as transactions, intermediate positions, spacing gaps between values, or deferrable constraint checking if supported by the DBMS.

### 9.1. Computed Display Numbers vs. Stored Positions

| Field | Generated From | Persists Without Running a Query? | Should Be Used as Identifier? |
| --- | --- | --- | --- |
| `display_no = ROW_NUMBER() ...` | Current query result set. | No. | **No.** |
| `sort_position` | Written and updated by the app in the table. | Yes. | Usually **no**, because position can change. |
| `item_id` | Issued and stored by the system. | Yes. | **Yes**, when uniquely constrained and properly scoped. |

Do not use the same column both to identify an object and to represent a continuously shifting position, unless constraints and impact on all references have been thoroughly evaluated.

## 10. ID Stability Does Not Automatically Guarantee Business Correctness

Identification is a necessary foundation, yet does not replace other mechanisms:

### 10.1. Primary Key vs. Foreign Key

Example:

```sql
CREATE TABLE ticket_comments (
    comment_id BIGINT PRIMARY KEY,
    ticket_id BIGINT NOT NULL REFERENCES support_tickets(ticket_id),
    body VARCHAR(500) NOT NULL
);
```

`comment_id` identifies each comment, while `ticket_id` is a **foreign key** linking the comment to the ticket. If ticket 7420 shifts from display No. 3 to No. 2, comments still reference `ticket_id = 7420` without needing updates.

If foreign keys used list display numbers instead, a single filter or sort operation would point references to the wrong ticket.

### 10.2. Data Differs Across Tenants or Systems

In a **multi-tenant** system, `ticket_id = 42` might be unique **system-wide** or unique only **within each tenant**, depending on the schema.

If unique only within a tenant, a composite identifier like `(tenant_id, ticket_id)` and matching constraints may be needed. Never assume code 42 suffices globally once the system spans multiple data scopes.

When integrating data from multiple DBMSs into a data warehouse, two sources both having code 42 does not mean those records belong to the same entity. You may need `source_system` or an identity mapping key; **even less can report display numbers ever be used to merge entities**.

### 10.3. IDs May Be Public Yet Still Require Access Control

A predictable sequential ID should not be treated as a password or secret access code. Conversely, using hard-to-guess UUIDs does not replace authentication and authorization. For any request like `GET /tickets/7420`, the backend must verify whether the caller **is permitted to view ticket 7420**.

An identifier answers **"which ticket?"**, whereas authentication and authorization answer **"who can do what with this ticket?"**.

## 11. Designing UI and API Flows to Avoid Confusing Display Numbers with IDs

A simple implementation architecture:

```mermaid
sequenceDiagram
    participant U as User
    participant UI as UI
    participant API as Business API
    participant DB as Database
    UI->>API: GET /tickets?status=open&sort=latest
    API->>DB: SELECT ticket_id, ... ORDER BY ...
    DB-->>API: Rows with ticket_id
    API-->>UI: List with real IDs
    UI->>UI: Compute display No. from visual position
    U->>UI: Select row No. 2
    UI->>API: GET /tickets/7420
    API->>API: Check access permissions
    API->>DB: SELECT ... WHERE ticket_id = 7420
    DB-->>API: Ticket 7420
    API-->>UI: Ticket details
```

This flow illustrates that **display numbers are computed for presentation**, while all actions use the real `ticket_id`. When a user switches filters, the UI simply recalculates display numbers; it never updates ticket IDs.

Pseudocode UI example:

```javascript
const rows = [
  { ticket_id: 7433, title: "Thay đổi lịch giao" },
  { ticket_id: 7420, title: "Không thể đăng nhập" }
];

const displayed = rows.map((row, index) => ({
  ...row,
  displayNo: index + 1
}));

function onOpenTicket(row) {
  // Pass the ticket's real ID, NOT displayNo.
  return openTicketDetails(row.ticket_id);
}
```

This is illustrative frontend code; `openTicketDetails` is assumed to be an already-defined function. Real applications must handle loading errors, list refreshes, access controls, and stable keys when rendering lists.

**Check:** upon re-sorting or filtering, each UI element must continue carrying the **exact ID** of its record, even though `displayNo` changed.

## 12. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Row 3 is always the same entity." | Display numbers depend on sort order, filters, pagination, and timing. |
| "If ID is 7420, the ticket must be on row 7420." | An ID is an identifier, not a row index. |
| "Inserted earlier means `SELECT` always returns it earlier." | SQL guarantees no order without an outermost `ORDER BY`. |
| "Using `ROW_NUMBER()` gives you a primary key." | `ROW_NUMBER()` numbers the current query output; it creates no table identity constraint. |
| "Auto-increment codes never have gaps." | Deletions, rollbacks, sequence mechanics, and concurrency create gaps. |
| "Larger ID always means created or committed later." | ID allocation order and creation/commit order have no universal guarantee. |
| "`PRIMARY KEY` automatically sorts data on query." | Primary keys enforce uniqueness; `ORDER BY` requests result ordering. |
| "Having `ORDER BY created_at` determines every ticket's position." | Ties on `created_at` need a tie-breaker key, such as `ticket_id`. |
| "Display sequence number and `sort_position` are the same." | Display numbers are derived transiently; `sort_position` is a stored business attribute. |
| "Right primary key makes every update safe." | You still need permission checks, business conditions, transactions, or lost-update protection. |
| "Knowing someone else's ID lets you view their data." | IDs do not replace authentication and authorization. |

## 13. Applied Exercises with Solutions

### Exercise 1 — Distinguishing Display No. and ID

A list sorted newest-first yields:

| No. | ticket_id |
| ---: | ---: |
| 1 | 7433 |
| 2 | 7429 |
| 3 | 7420 |

Question: the user selects No. 3 to view details; which code must the API receive?

**Answer:** `ticket_id = 7420`. The number 3 is only the row's position in the current list.

### Exercise 2 — Changing Filters

After filtering `status = 'open'`, ticket 7420 shifts from No. 3 to No. 2. Does the primary key need updating?

**Answer:** No. The object did not change; only the result set/presentation changed. `ticket_id` remains 7420.

### Exercise 3 — Generating Display No. in SQL

Write a query showing `open` tickets, newest first, numbered 1, 2, 3, ...; break ties by larger ticket ID first.

**Answer:**

```sql
SELECT
    ROW_NUMBER() OVER (
        ORDER BY created_at DESC, ticket_id DESC
    ) AS display_no,
    ticket_id,
    title
FROM support_tickets
WHERE status = 'open'
ORDER BY created_at DESC, ticket_id DESC;
```

IDs in order are 7433, 7420, 7412, 7405; corresponding display numbers are 1, 2, 3, 4.

### Exercise 4 — Identifying an Update Bug

The UI sends `display_no = 2`, and the backend runs:

```sql
UPDATE support_tickets
SET status = 'closed'
WHERE ticket_id = 2;
```

What is the design bug?

**Answer:** It conflated **UI list position** with **ticket identifier**. It must pass the selected row's real `ticket_id` using bound parameters, while checking permissions and update conditions.

### Exercise 5 — Auto-Increment IDs with Gaps

A table has IDs 100, 102, 103; 101 is missing. Can we conclude a row 101 was deleted?

**Answer:** Insufficient evidence. Value 101 may have been allocated to an uncommitted transaction, or skipped due to allocation mechanics or other data history. Never manually backfill ID 101 if doing so breaks allocation rules or references.

### Exercise 6 — Business Ordering vs. Primary Key

In a playlist, when dragging a song from position 5 to position 1, should the system change `item_id` or `sort_position`?

**Answer:** Keep `item_id` stable and update `sort_position` along with affected items per policy. Handle consistency and uniqueness constraints inside a transaction if required by the design.

### Exercise 7 — Pagination

Page two displays Nos. 3 and 4, corresponding to tickets 7420 and 7412. A new ticket is inserted at the top of the list before the user refreshes. Do page two's display numbers still reliably point to the two old tickets?

**Answer:** No. With `OFFSET`, positions shift as data changes. Consider keyset pagination and consistency rules, and **every view/edit/delete action must still use the real ID**.

### Exercise 8 — Composite Identifiers

Two different invoices both have line `line_no = 1`. When is `line_no` enough to identify a line?

**Answer:** If line numbers are only unique within each invoice, `line_no` alone **is insufficient across the whole table**; you need the pair `(invoice_id, line_no)` or a stored unique `line_id`. If lines change positions constantly, consider keeping a separate key and using a different business ordering column.

### Exercise 9 — Identifiers and Access Control

An app uses UUIDs instead of auto-increment numbers and requests viewing a ticket by UUID. Can permission checks be skipped because UUIDs are hard to guess?

**Answer:** No. Any identifier only names the object. The backend must still authenticate the user and check permissions on that specific record.

## Takeaways

**A display sequence number is a record's position within a specific result; an identifier is how the system recognizes that record.** Display numbers change across sorting, filtering, pagination, or row insertions/deletions; a `PRIMARY KEY` or appropriate business identifier locates the right entity and keeps references stable.

In SQL, use `ORDER BY` to specify ordering, `ROW_NUMBER()` to generate derived display numbers when needed, and always **carry the real identifying key in application/API payloads** when viewing, updating, deleting, or linking records. If order is part of the business domain, store it as a **separate attribute** and manage it consistently—**never confuse it with a primary key**.
