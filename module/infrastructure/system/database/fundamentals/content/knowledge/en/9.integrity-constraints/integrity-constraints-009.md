# Application Validation vs. Database Enforcement: Dividing Responsibilities

> **Chapter:** Integrity Constraints  
> **Scope:** `DATABASE_FUNDAMENTALS` — fundamentals of database management systems, relational and non-relational models, table structures, keys and integrity constraints, normalization, basic SQL, transactions, concurrent access, indexing, and principles of selecting, connecting, and operating data.

## 1. Valid UI Checks Can Still Store Invalid Data

A training platform lets learners enroll in classes. The **Basic SQL** class has one seat remaining. Two learners, An and Bình, open the registration page at the same time and both see **1 seat left**.

If the application only does the following:

1. Query remaining seats.
2. If remaining seats > 0, allow enrollment.
3. Insert an enrollment record.

then both requests can read **1** before either writes. If each request inserts an enrollment, the class risks **exceeding capacity**, even though each individual request passed the application's check.

The issue is not that the developer forgot an `if` statement, but that **an isolated check does not guarantee state stays valid when multiple tasks run concurrently**.

A reliable design must distinguish:

- **Application validation:** provides early, clear feedback aligned with business context and controls interaction flows.
- **Database enforcement:** uses data types, keys, constraints, and transactions to reject invalid states right at the shared storage layer.

Both layers serve complementary purposes. **Application validation does not replace DB constraints; DB constraints also do not replace all application validation and business logic.**

### Learning Objectives

After this lesson, you can:

1. Classify which conditions should be checked in the UI, backend, DBMS, or across multiple layers simultaneously.
2. Properly use `NOT NULL`, `CHECK`, `UNIQUE`, `PRIMARY KEY`, and `FOREIGN KEY` to protect data.
3. Explain **check-then-act** bugs and why atomic operations, locks, or transactions are needed under concurrent access.
4. Distinguish single-row correctness from rules spanning multiple rows, multiple tables, and multiple services.
5. Design write flows, constraint error handling, and schema migration workflows without corrupting data.
6. Test failure cases, race conditions, and missing data to prove the DBMS layer genuinely protects critical invariants.

## 2. From Business Requirements to Data Invariants

An **invariant** is a condition that must always hold across accepted system states, regardless of whether a user submits a request from a web page, API, background job, or data import tool.

Example for a training platform:

| Business Requirement | Invariant to Protect | Common Mechanism |
|---|---|---|
| Every learner has a unique ID | No two learner rows share an ID | `PRIMARY KEY` |
| Learner name must not be missing | `display_name` must have a value, not just whitespace | `NOT NULL` and appropriate `CHECK` |
| Each username is used once | No two learners share a username per chosen rules | `UNIQUE`/unique index, optionally combined with normalization |
| Enrollment must belong to an existing class | Every `course_id` in enrollments references a valid class | `FOREIGN KEY` |
| A learner cannot enroll in the same class twice | Each `(learner_id, course_id)` pair appears at most once | Composite primary/unique key |
| Class capacity is non-negative | `remaining_seats >= 0` and does not exceed total capacity | `CHECK` |
| No overbooking beyond capacity | Two requests cannot both claim the single remaining seat | Conditional write, transactions, and appropriate locking |
| Only eligible learners can enroll | Program policy, tuition, and access permissions are satisfied | Business logic; DB supports expressible invariants |
| Send confirmation email after successful enrollment | Do not send success notifications for rolled-back transactions | Post-transaction coordination and reliable event mechanisms |

Some invariants concern only **one column or one row**, fitting declarative constraints nicely. Some concern **multiple rows**, requiring concurrency coordination. Some span **multiple services**, requiring protocols and additional business mechanisms.

### 2.1. Where Does the Trust Boundary Lie?

Look at typical traffic paths:

```mermaid
flowchart LR
    UI["Web / mobile UI"] -->|"Input data"| API["Backend / API"]
    API -->|"Parameterized SQL + transactions"| DB[("DBMS")]
    BATCH["Background jobs / imports / integrations"] --> API
    ADMIN["Privileged admin tools"] -.->|"Can write directly"| DB
    DB --> STATE["Stored data state"]
```

The UI is not the only place capable of creating data. Background jobs or other integrations can call the API directly; privileged administrators can use SQL to edit data. Checks living solely in the UI are easily bypassed.

Even the backend can have multiple running instances, or multiple services writing to one database. When an invariant can be expressed as a DB constraint, placing it in the DBMS ensures **all write paths obey the same rule**.

## 3. Dividing Responsibilities by Layer

### 3.1. UI: Early and Clear Feedback

The UI commonly checks things that help users fix mistakes immediately:

- Are mandatory fields left blank?
- Do lengths and formats of codes, phone numbers, or emails match?
- Is the start date before the end date?
- Which options are currently available based on recently loaded data?
- How should error messages be explained in user-friendly language?

For example, the UI can display **"Username must be 3 to 40 lowercase letters, digits, or underscores"** before sending the request.

However, browser-side JavaScript can be modified, bypassed, or disabled. **Never treat client-side checks as a security boundary or final integrity guarantee.**

### 3.2. Backend: Validation, Normalization, and Business Rules

The backend receives data from all ingress channels and must:

- Validate inputs against the API contract, never trusting UI checks.
- Authenticate identity and enforce **authorization**: who has permission to enroll in this class?
- Normalize data per policy: e.g., lowercase usernames, timestamp formats, currency units.
- Check rules requiring queries across multiple sources, services, or business states.
- Structure transactions/atomic writes and handle contention.
- Translate technical errors into appropriate messages; do not leak SQL, connection strings, or sensitive data.

The backend is the right place to enforce context-rich rules like **"the learner has completed prerequisite courses"**, **"registration is open within the scheduled window"**, or **"can this user enroll on behalf of another learner?"**. If those rules protect critical invariants while multiple systems write to the DB, add controls preventing other write paths from bypassing them (such as restricted privileges, transactional procedures, or clear single-owner data service design).

### 3.3. DBMS: Protecting Structure and Shared State

The DBMS is suited to protect:

- Uniqueness and identity via `PRIMARY KEY`, `UNIQUE`.
- Value presence via `NOT NULL`.
- Value domains and same-row column relationships via `CHECK`.
- Cross-table referential validity via `FOREIGN KEY`.
- Integrity for multi-step operations via transactions; some concurrent invariants may require locking, conditional write clauses, isolation levels, or stored procedures/triggers.

DB constraints protect **data state**, which does not mean the DB understands every product goal. For instance, `CHECK (price >= 0)` rejects negative prices, yet does not verify whether a price list makes commercial sense or whether a promotion was approved.

### 3.4. Practical Responsibility Matrix

| Rule | UI | Backend/API | DBMS |
|---|---|---|---|
| Name field cannot be blank | Instant warning | Re-validate, normalize per rules | `NOT NULL` + non-whitespace check |
| Learner ID unique | May warn if already seen | Return clear error | `PRIMARY KEY` or `UNIQUE` is final arbiter |
| Score within 0–100 | Report error on input | Validate type/number and messaging | `CHECK` and `NOT NULL` if mandatory |
| Enrollment belongs to real course | Display valid courses only | Check permissions and course status | `FOREIGN KEY` |
| No duplicate enrollment in same course | Disable button after click | Check duplicates and design idempotency | `UNIQUE` on identifier pair |
| Never exceed capacity | Show remaining seats (advisory) | Atomic write, handle 0 seats | Transaction + conditional write/lock and seat constraints |
| Cannot access others' data | Hiding buttons is not enough | Authentication and authorization | DB roles / row-level security if used, as defense-in-depth |
| Do not send email if write fails | Show processing status | Coordinate post-commit / outbox | Transaction protects DB data |

An item in the table can appear in multiple layers. That is **defense in depth**, not waste, when each layer fulfills its distinct role.

## 4. DBMS Constraints to Master

### 4.1. `NOT NULL`: Mandatory Presence

```sql
CREATE TABLE departments (
    department_id BIGINT PRIMARY KEY,
    department_name VARCHAR(100) NOT NULL
);
```

`department_name` cannot be `NULL`. However, in PostgreSQL, `NOT NULL` **does not automatically forbid** empty strings `''` or whitespace-only strings `'   '`. If business rules disallow them, additional checks are needed.

Do not replace `NULL` with a dummy value like `'N/A'` just to satisfy `NOT NULL`. Decide whether missing data is acceptable before choosing constraints.

### 4.2. `CHECK`: Value Domain and Same-Row Rules

```sql
CREATE TABLE vouchers (
    voucher_id BIGINT PRIMARY KEY,
    discount_percent NUMERIC(5, 2) NOT NULL,
    CONSTRAINT ck_discount_range
        CHECK (discount_percent BETWEEN 0 AND 100)
);
```

15.50 is valid; -5 or 120 is rejected. On another table with both `start_at` and `end_at`, you can write a constraint verifying end time follows start time when both columns have values.

**Important point about NULL:** under SQL three-valued logic, `CHECK` rejects `FALSE` expressions yet **accepts `TRUE` or `UNKNOWN`**. Without `NOT NULL` on `discount_percent`, `NULL` would slip past `CHECK (discount_percent BETWEEN 0 AND 100)`. Thus the two constraints in the example enforce **two distinct requirements**.

Standard `CHECK` should rely on columns of the current row and DBMS-appropriate expressions. Do not assume you can put a subquery `SELECT COUNT(*) FROM enrollments ...` inside `CHECK` to enforce capacity across rows in all DBMSs.

### 4.3. `PRIMARY KEY` and `UNIQUE`: Preventing Conflicting Identifiers

```sql
CREATE TABLE learners (
    learner_id BIGINT PRIMARY KEY,
    username VARCHAR(40) NOT NULL UNIQUE
);
```

- `PRIMARY KEY` defines the table's primary key, enforcing non-`NULL` and uniqueness.
- `UNIQUE` prevents repeated values (or value combinations) per DBMS comparison rules.
- `PRIMARY KEY` is typically backed by an appropriate index; implementation depends on the product.

**Especially with `NULL`:** many DBMSs allow multiple `NULL` values in a `UNIQUE` column by default, whereas SQL Server and certain product configurations/options behave differently. If a value must always exist, add `NOT NULL`; if `NULL`s should also be treated as indistinct for uniqueness, check specific DBMS features.

**Especially with text:** `'An'` and `'an'` may compare equal or distinct depending on collation and normalization mechanisms. A rule like "case-insensitive usernames" must be designed explicitly, rather than just adding `UNIQUE` without knowing the collation.

### 4.4. `FOREIGN KEY`: No References to Nonexistent Rows

```sql
CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    learner_id BIGINT NOT NULL,
    CONSTRAINT fk_orders_learner
        FOREIGN KEY (learner_id)
        REFERENCES learners(learner_id)
);
```

Inserting an order with a `learner_id` absent from `learners` is rejected by foreign key checks. Deleting/updating parent rows may be rejected or trigger child actions depending on `ON DELETE`/`ON UPDATE` configuration.

A foreign key with a nullable column does not enforce a reference when that value is `NULL`. If business rules require every order to have a learner, `NOT NULL` is needed as shown.

**Foreign keys do not replace authorization:** an existing `learner_id` does not prove the current user has permission to create an order for that learner.

### 4.5. `DEFAULT` Is Not Data Validation

```sql
CREATE TABLE jobs (
    job_id BIGINT PRIMARY KEY,
    status VARCHAR(12) NOT NULL DEFAULT 'PENDING',
    CONSTRAINT ck_job_status
        CHECK (status IN ('PENDING', 'RUNNING', 'DONE'))
);
```

`DEFAULT` supplies a value when the column is omitted per DBMS rules; it **does not guarantee** every supplied value is valid. `CHECK` is needed. Also, a statement passing explicit `NULL` to a `NOT NULL` column will not automatically be "corrected" to the default value.

## 5. Complete Example: Class Enrollment

We build a small model in **PostgreSQL syntax** illustrating how different constraints cooperate. There are three tables: learners, courses, and enrollments.

```mermaid
erDiagram
    LEARNERS ||--o{ ENROLLMENTS : registers
    COURSES ||--o{ ENROLLMENTS : receives
    LEARNERS {
        bigint learner_id PK
        string username UK
        string display_name
    }
    COURSES {
        bigint course_id PK
        string course_code UK
        int capacity
        int remaining_seats
        string status
    }
    ENROLLMENTS {
        bigint learner_id PK,FK
        bigint course_id PK,FK
        timestamp enrolled_at
    }
```

### 5.1. DDL and Declarable Invariants

```sql
-- PostgreSQL example on a test database.
CREATE TABLE learners (
    learner_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    username VARCHAR(40) NOT NULL UNIQUE,
    display_name VARCHAR(120) NOT NULL,
    CONSTRAINT ck_username_format
        CHECK (username ~ '^[a-z0-9_]{3,40}$'),
    CONSTRAINT ck_display_name_nonblank
        CHECK (char_length(btrim(display_name)) > 0)
);

CREATE TABLE courses (
    course_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    course_code VARCHAR(20) NOT NULL UNIQUE,
    title VARCHAR(200) NOT NULL,
    capacity INTEGER NOT NULL,
    remaining_seats INTEGER NOT NULL,
    status VARCHAR(12) NOT NULL DEFAULT 'OPEN',
    CONSTRAINT ck_course_capacity CHECK (capacity > 0),
    CONSTRAINT ck_course_seats
        CHECK (remaining_seats BETWEEN 0 AND capacity),
    CONSTRAINT ck_course_status
        CHECK (status IN ('OPEN', 'CLOSED'))
);

CREATE TABLE enrollments (
    learner_id BIGINT NOT NULL REFERENCES learners(learner_id),
    course_id BIGINT NOT NULL REFERENCES courses(course_id),
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_enrollments
        PRIMARY KEY (learner_id, course_id)
);
```

Invariants currently protected:

- No two learners share `learner_id` or `username` per constraint semantics.
- `display_name` is non-missing and not whitespace-only per the chosen check.
- No course has `capacity <= 0` or `remaining_seats` negative / exceeding `capacity`.
- Course status belongs strictly to `OPEN` or `CLOSED`.
- No enrollment exists for a nonexistent learner or course.
- No duplicate enrollments exist for the same learner–course pair.

**Limitation to state clearly:** the structure above **is not yet enough** to guarantee `remaining_seats = capacity - COUNT(enrollments)` in all states. That is an invariant **spanning multiple rows and tables**; relying solely on the `CHECK`/`FOREIGN KEY` clauses above does not protect it. We will use transactions and controlled write paths in the concurrency section.

### 5.2. Preparing Data

```sql
INSERT INTO learners (username, display_name)
VALUES
    ('an_nguyen', 'An Nguyễn'),
    ('binh_le', 'Bình Lê')
RETURNING learner_id, username;

INSERT INTO courses
    (course_code, title, capacity, remaining_seats, status)
VALUES
    ('SQL-INTRO', 'SQL căn bản', 1, 1, 'OPEN')
RETURNING course_id, course_code, remaining_seats;
```

The `RETURNING` clauses show the actual assigned IDs. In a fresh database with unused sequences, the IDs of the two learners and course are typically 1, 2, and 1 respectively. **In real environments, never assume IDs equal those numbers**; applications must read values returned from writes.

### 5.3. UI and Backend Both Check to Improve User Experience

The UI can:
- Require the user to log in.
- Display remaining seats returned by the API.
- Prevent double submission while the button is processing.
- Show "Class is full" if the backend returns the corresponding result.

The backend can:
- Verify the user is authorized to enroll the requested `learner_id`.
- Check program status, deadlines, or prerequisites.
- Validate IDs, formats, and request payload structure.
- Write the enrollment with safe concurrency handling.
- Translate duplicate-enrollment or class-full errors into understandable responses.

However, **never treat displayed seat counts as a promise**: someone else may have enrolled while the user was viewing the page. The final outcome is decided only when the write operation is accepted by the DBMS.

## 6. Why Check-Then-Write Is Not Enough

Suppose exactly one seat remains. A seemingly logical yet unsafe implementation:

```sql
-- Step 1, executed separately before enrolling:
SELECT remaining_seats
FROM courses
WHERE course_id = 1;

-- If it returns 1, the application decides:
INSERT INTO enrollments (learner_id, course_id)
VALUES (1, 1);

-- Then the application updates seats without conditional protection:
UPDATE courses
SET remaining_seats = remaining_seats - 1
WHERE course_id = 1;
```

The problem is that between `SELECT` and the write commands, **state may have changed**. Two enrollment requests for **two different learners** are not blocked by the `(learner_id, course_id)` primary key. Both could insert enrollments when only one seat existed.

With `CHECK (remaining_seats BETWEEN 0 AND capacity)`, an `UPDATE` attempting to drop seats to -1 will be rejected. That protects **the seats column**, yet if `INSERT` already committed in another transaction or the system ignores update errors, the enrollments table and the seat counter can **diverge**. Thus we need not only constraints, but also **the entire business operation bound inside one atomic transaction**.

### 6.1. Two Competing Requests

```mermaid
sequenceDiagram
    participant A as An's Request
    participant DB as DBMS
    participant B as Bình's Request
    A->>DB: SELECT remaining_seats (sees 1)
    B->>DB: SELECT remaining_seats (also sees 1)
    A->>DB: INSERT enrollment (An)
    B->>DB: INSERT enrollment (Bình)
    Note over A,B: Without an atomic operation protecting capacity, both enrollments may be accepted
```

That is a **race condition**: the result depends on how requests interleave during execution. Even though both requests passed backend validation, the combined outcome can still be wrong.

### 6.2. Application-Level Checks Cannot Eliminate Read-to-Write Delay

You might use a cache or application-level locks, yet if multiple backend instances, multiple write jobs, or network failures break locking assumptions, data can still conflict. A system with a shared data store should put **seat reservation and enrollment insertion inside the same DBMS transactional boundary** or use an explicitly designed coordination mechanism.

## 7. Resolving Contention with Atomic Writes and Transactions

A straightforward design in PostgreSQL is conditionally updating the **course row** and inserting the enrollment only if the update claims a seat.

### 7.1. Using `UPDATE ... WHERE ... RETURNING`

```sql
-- Sample form: run inside a transaction and bind course_id from the application.
UPDATE courses
SET remaining_seats = remaining_seats - 1
WHERE course_id = 1
  AND status = 'OPEN'
  AND remaining_seats > 0
RETURNING course_id, remaining_seats;
```

If a seat is available, the statement updates one row and returns the new seat count. If no seats remain or the course is closed, it updates **0 rows**. Row updates in the DBMS coordinate concurrent writes, unlike reading the seat count into an application variable and subtracting manually.

**Note:** getting a row back from `UPDATE` only means **a seat has been reserved within the transaction scope**; it does not yet prove enrollment succeeded. You must insert the enrollment row and `COMMIT` in the same transaction, rolling back if any step fails.

### 7.2. A Single Atomic Statement for the Enrollment Example

The snippet below uses a **PostgreSQL prepared statement**: parameter `$1` is `course_id`, `$2` is `learner_id`. Real software passes values via parameterized drivers, never concatenating raw user input into SQL strings.

```sql
PREPARE register_learner(BIGINT, BIGINT) AS
WITH reserved_seat AS (
    UPDATE courses
    SET remaining_seats = remaining_seats - 1
    WHERE course_id = $1
      AND status = 'OPEN'
      AND remaining_seats > 0
    RETURNING course_id
)
INSERT INTO enrollments (course_id, learner_id)
SELECT course_id, $2
FROM reserved_seat
RETURNING course_id, learner_id, enrolled_at;
```

Meaning:

1. `UPDATE` claims a seat only if the class is open and has seats left.
2. `INSERT ... SELECT` creates an enrollment only when `reserved_seat` returns a row.
3. Both changes occur in **the same SQL statement**, so in PostgreSQL they are handled atomically: if `INSERT` violates the primary key or foreign key, the `UPDATE`'s effect in that statement is also rolled back.
4. If no seats exist, `INSERT` adds no row and `RETURNING` returns zero rows. The backend must treat **0 rows** as a business failure, never reporting enrollment success.
5. If two requests target a course with one seat left, writes on the same row are coordinated; after the first claims the seat, the next cannot subtract down to -1 under this condition.
6. If the same learner already enrolled, the composite primary key blocks duplicates; the backend must translate the unique error into an appropriate response.

You can invoke the prepared statement via:

```sql
-- Example only when actual IDs happen to equal 1.
EXECUTE register_learner(1, 1);
```

**Important limit:** the approach above preserves capacity **only when all add, cancel, transfer, or seat-adjustment operations follow the same consistent workflow**. Another account with direct privileges could still run `INSERT INTO enrollments` directly without updating `remaining_seats`; the initial declarative constraints alone do not block that case.

In products with multiple write paths, apply one or more safeguards:

- Do not grant direct table write privileges to unnecessary application accounts.
- Encapsulate seat reservation/cancellation inside a single data-owning API or stored procedure.
- Use appropriate triggers to enforce the invariant in the DB if direct writes from multiple places are mandatory, while checking locking and load.
- Design reconciliation/recalculation of seats from enrollment records where feasible.
- For multi-row rules that do not reduce to a single lockable row, consider appropriate transaction isolation levels such as `SERIALIZABLE` and retry mechanisms when the DBMS reports conflicts.

### 7.3. Error States That Must Be Distinguished

| Operation Outcome | Technical Explanation | Appropriate Application Response |
|---|---|---|
| `RETURNING` has one row, transaction commits | Enrollment was recorded | Success |
| Zero rows updated/returned | Class has no seats, is closed, or not found per condition | Inspect further if needed to report "full", "closed", or "not found" |
| Composite enrollment primary key violation | Enrollment already exists for same learner and class | "You are already enrolled in this class" or appropriate idempotent response |
| Foreign key violation | Learner/course ID does not exist at write time | Return input error or business state error; do not expose SQL details |
| Contention or deadlock / serialization failure | DBMS requires aborting or retrying transaction | Bounded retry with backoff, ensuring idempotency |
| Connection error after sending COMMIT | App may not know whether transaction committed | Do not unconditionally re-insert; look up via request/idempotency key |

In particular, if the application loses connection at a point where it is unknown whether commit succeeded, retries must rely on a **stable request key** or reliable status lookup. DB transactions do not automatically provide "exactly once" across HTTP boundaries or between services.

## 8. Distinguishing Atomicity, Isolation, and Constraints

These concepts are related, yet do not replace one another:

| Concept | What Does It Protect? | Example |
|---|---|---|
| `UNIQUE` constraint | Prevent creating two duplicate rows per chosen key | A learner cannot enroll in the same class twice |
| `CHECK` constraint | Same-row values remain within valid domain | Non-negative seat count |
| Foreign key | References have valid targets | Course and learner must exist |
| **Atomicity** in transactions | Group of changes commits together or rolls back together | Deducting a seat and adding enrollment must succeed together |
| **Isolation** in transactions | Concurrent transactions observe/coordinate state per chosen isolation level | Two requests competing for one seat |
| **Durability** once committed | Committed data persists per DBMS guarantees | After crash, results are recovered per system mechanisms |
| Privileges and data-ownership workflows | Which write paths are allowed to mutate state | Prevent apps from bypassing reservation flow |

Even with transactions, **separate read-then-write steps** under an insufficient isolation level can still suffer race conditions. Atomicity of two statements alone does not stop multi-row invariants from breaking when concurrent transactions read stale state. When required, use conditional writes, appropriate locks, constraints, or stronger isolation levels.

### 8.1. Why Is `SELECT ... FOR UPDATE` Sometimes Useful?

In PostgreSQL, the backend can start a transaction, lock the course row via `SELECT ... FOR UPDATE`, check seats, update, and insert the enrollment before committing. This **coordinates transactions locking the same row**.

Yet if another write path ignores that convention, cross-table invariants can still break. Moreover, holding locks too long increases latency and deadlock risk. Prefer short transactions, lock only the necessary scope, and test under concurrency.

### 8.2. System-Wide Consistency vs. Single-DBMS Consistency

A transaction in one DBMS protects rows within its managed scope. If the workflow also calls an external payment API, sends an email, or updates inventory in another service, **you cannot assume a DB `ROLLBACK` undoes external side effects**.

For example, sending a confirmation email **before commit** can leave the user receiving a success message even though the transaction ultimately rolls back. Coordinate post-commit events, transactional outbox patterns, reliable queues, or compensating mechanisms as needed; these tools also require handling duplicate delivery and failures.

## 9. Missing Data: Why `CHECK` Is Not Enough

A common mistake is writing the constraint:

```sql
CREATE TABLE scores (
    learner_id BIGINT PRIMARY KEY,
    grade INTEGER CHECK (grade BETWEEN 0 AND 100)
);
```

The `grade` column lacks `NOT NULL`. When `grade = NULL`, `grade BETWEEN 0 AND 100` evaluates to **UNKNOWN** under three-valued logic. In SQL, `CHECK` rejects only FALSE; it **allows** TRUE and UNKNOWN.

Therefore:

| `grade` | Check Result | Accepted by DDL Above? |
|---:|---|---|
| 80 | TRUE | Yes |
| -5 | FALSE | No |
| 120 | FALSE | No |
| `NULL` | UNKNOWN | Yes |

If a score must be present:

```sql
CREATE TABLE final_scores (
    learner_id BIGINT PRIMARY KEY,
    grade INTEGER NOT NULL CHECK (grade BETWEEN 0 AND 100)
);
```

This rule illustrates **separating presence from value domain**. In the backend, similar checks produce "Score not entered" instead of "Score out of range"; in the DB, both constraints protect state even when requests arrive from other write paths.

### 9.1. Conditional Checks Across Multiple Columns

Suppose `status = 'GRADED'` requires a score. Wrong way to write it:

```sql
CHECK (status <> 'GRADED' OR grade BETWEEN 0 AND 100)
```

If `status = 'GRADED'` and `grade = NULL`, the condition becomes `FALSE OR UNKNOWN = UNKNOWN` and `CHECK` still accepts it.

Better approach:

```sql
CREATE TABLE assessments (
    assessment_id BIGINT PRIMARY KEY,
    status VARCHAR(12) NOT NULL
        CHECK (status IN ('PENDING', 'GRADED')),
    grade INTEGER CHECK (grade BETWEEN 0 AND 100),
    CONSTRAINT ck_graded_must_have_grade
        CHECK (status <> 'GRADED' OR grade IS NOT NULL)
);
```

Additional rules are needed if `PENDING` must not have a score, if statuses must follow a specific sequence, or if scores cannot change once graded. Same-row `CHECK` does not automatically protect **historical state-transition rules**.

## 10. Why Data Valid When Submitted Can Be Invalid When Written

Checks "before writing" sometimes describe only a **snapshot of past state**:

- Username `an_nguyen` was unique when the app checked, yet another request wrote it first.
- The class was still open when the page loaded, yet an admin closed it before registration arrived.
- Learner ID existed when the backend checked, yet another transaction altered/deleted data before write time, depending on constraints and concurrency.
- Discount rate was valid at calculation time, yet the campaign ended before the order was confirmed.

**Pre-checks for early feedback** remain helpful, but are not the final decision. The DBMS must resolve validity at write time; the application must handle DB outcomes even after running pre-checks.

### 10.1. Example of a Contested Username

Both requests execute:

```sql
SELECT 1 FROM learners WHERE username = 'mai_anh';
```

Both see zero rows. If relying on that result to run:

```sql
INSERT INTO learners (username, display_name)
VALUES ('mai_anh', 'Mai Anh');
```

only the `UNIQUE(username)` constraint provides final protection: at most one transaction commits with that name per DBMS rules. The losing request must catch and handle the uniqueness violation error.

Do not "pre-check and skip `UNIQUE` for speed". The two serve different roles: pre-checks improve UX; constraints protect data under contention.

### 10.2. DBMS Errors Are Part of the System Contract

The backend should distinguish:

- **Input errors** caught by API pre-validation: return field-correction guidance.
- **Data conflicts** from `UNIQUE`/state: return an understandable error code without leaking unnecessary details.
- **Missing referenced records** from FK: explain that the target does not exist or is unavailable if permitted to disclose.
- **Transient contention errors**: retry transaction appropriately, never infinitely.
- **Infrastructure errors**: keep data safe, log/alert, and return a response that does not assume success.

In PostgreSQL, **SQLSTATE** codes can classify errors in the backend: e.g., `23505` for unique violation, `23503` for foreign key violation, `23514` for check violation, and `23502` for not-null violation. These codes are **PostgreSQL-specific**; other drivers and DBMSs have different error codes/mechanisms. Always rely on machine-readable error codes rather than parsing raw error message text, which can vary across versions and locales.

## 11. Security and Authorization Are Not the Job of `CHECK`

A record can satisfy every constraint yet still be written by an **unauthorized user**.

For example, `enrollments(learner_id=42, course_id=9)` may be valid for foreign keys, capacity, and uniqueness, yet a logged-in user `learner_id=5` must not arbitrarily enroll on behalf of someone else if business rules forbid it.

The backend must:

1. Authenticate the caller.
2. Determine identity and scope (learner, administrator, instructor).
3. Verify permissions on the course and action.
4. Execute DB operations using a least-privilege application account.
5. Return data and errors strictly according to access policies.

In some systems, **row-level security (RLS)** or DB role privileges add defense-in-depth for row and object scope. However, configuring RLS properly is complex and DBMS-dependent; never assume RLS lets you drop business authorization checks in the API.

### 11.1. Use Parameterized Queries

Correct in principle:

```python
# Pseudocode following Python DB-API driver interface;
# exact placeholder depends on driver.
cursor.execute(
    "SELECT learner_id FROM learners WHERE username = %s",
    (username_from_request,)
)
```

Never concatenate user input into SQL:

```python
# DO NOT do this: easily introduces SQL injection vulnerabilities.
sql = "SELECT learner_id FROM learners WHERE username = '" + user_input + "'"
```

Application-layer length or format checks **do not replace** parameterized queries. Conversely, parameterization protects value transmission, but does not mean business rules are automatically validated.

### 11.2. Never Return Raw Constraint Messages to Users

Database messages can contain table names, column names, conflicting values, or operational details. The backend should map recognized errors to API error codes and user-designed messages. Meanwhile, internal logs should contain enough detail for investigation while excluding passwords, tokens, or sensitive PII.

## 12. When Invariants Exceed Single-Row Scope

Declarative constraints are powerful, yet **not every business rule maps cleanly to `CHECK`**.

### 12.1. Class Enrollment Capacity Limits

Invariant:

```text
Number of active enrollments in class <= class capacity
```

depends on multiple rows in `enrollments` and one row in `courses`. A standard `CHECK` on `courses` cannot safely compare itself against all rows in the enrollments table.

Design options to choose from:

- **Counter/reservation row:** use `remaining_seats` and conditional updates inside transactions, as shown above. All write paths must follow the same logic.
- **Lock course row and count:** hold a lock on the class-representative row, check count, and insert enrollment inside a transaction; all competing operations must obey the same locking protocol.
- **Stored procedure/trigger:** place seat-synchronization logic in the DB if direct writes from many places occur; verify lifecycles for add, delete, cancel, and status changes.
- **`SERIALIZABLE` isolation and retries:** can protect read/write-condition rules when transactions are structured and retried properly; do not simply flip an isolation setting and drop checks.
- **Dedicated "seat" entity design:** if appropriate for the business, model each seat as an individual row/slot and use unique constraints to guard slot claims.

There is no single answer for every system. What matters is having a clear **source of truth**, controlled write paths, and proof that rules hold under concurrency.

### 12.2. State-Transition Rules

For an order, `CHECK (status IN ('NEW','PAID','CANCELED'))` rejects statuses outside the list. Yet the rule **"cannot transition from `CANCELED` to `PAID`"** depends on **before and after** states. Simple same-row constraints normally cannot express transition history.

The backend can use a conditional update:

```sql
UPDATE orders
SET status = 'PAID'
WHERE order_id = 42
  AND status = 'NEW'
RETURNING order_id;
```

This statement updates **0 rows** if the status is no longer `NEW`. This is DB-level **compare-and-set**, safer than reading status into the app and performing an unconditional update. If multiple write paths update directly, restrict privileges or add DB mechanisms so all writers obey the same rule.

### 12.3. Cross-Service Invariants

For example, "only confirm the order when payment succeeded and inventory reserved stock" may span the sales DB, payment service, and inventory service. A `FOREIGN KEY` in the sales DB cannot verify state inside another service's independent DB.

Choose an appropriate orchestration architecture: business state machines, saga/compensation patterns, outbox, idempotency, events, re-checks, and reconciliation. Data may be **temporarily inconsistent** across services, yet must follow clear state rules and recovery paths.

## 13. Modifying Constraints on Systems with Existing Data

Adding `NOT NULL`, `UNIQUE`, or FKs after an application is live is a **schema migration**, not merely editing one line of DDL.

### 13.1. High-Level Safe Process

1. **Define the invariant** from business requirements. E.g., every `username` must be non-blank and lowercase-unique.
2. **Audit legacy data**: are there existing `NULL`s, duplicates, or broken references?
3. **Determine remediation policy for invalid data**: verified corrections, business-approved merges, audit logs; do not delete records arbitrarily just to make migration pass.
4. **Update write paths** so new data stops creating violations.
5. **Clean/backfill** existing data per policy.
6. **Add DBMS constraints**, accounting for locks, index build times, online migrations, and version compatibility.
7. **Test under load and concurrency**, including constraint failures, rollbacks, and ingestion flows.
8. **Monitor post-deployment**, keeping rollback/recovery plans and reconciliation checks ready if needed.

### 13.2. Example: Detecting Duplicate Usernames

```sql
-- PostgreSQL: find duplicate usernames per chosen lower() comparison.
SELECT lower(username) AS normalized_username,
       COUNT(*) AS duplicate_count
FROM learners
GROUP BY lower(username)
HAVING COUNT(*) > 1;
```

**Note:** in the sample DDL, `username` is already restricted to lowercase and `UNIQUE`, so this duplication cannot happen via valid write paths. The query above is useful when cleaning **legacy data prior to adding constraints** or on tables lacking such rules. `lower()` does not solve all Unicode/international identifier normalization issues; username policies must be agreed upon beforehand.

### 13.3. Example: Detecting Data Needing Cleanup Before `NOT NULL`

```sql
SELECT COUNT(*) AS missing_names
FROM learners
WHERE display_name IS NULL
   OR char_length(btrim(display_name)) = 0;
```

Interpretation depends on column type and current setup. With `NOT NULL` and `CHECK` already active, violation count must be 0 in valid state. On a legacy system lacking constraints, this query estimates cleanup volume.

### 13.4. Do Not Arbitrarily "Fix" Bad Data with Dummy Values

Adding `DEFAULT 0` to all ungraded scores to pass `NOT NULL` distorts reports. Deleting duplicate records to pass `UNIQUE` destroys history. Business decisions are required on how to merge, recover, and log modified records.

## 14. DBMS Differences Affect Strategy

SQL features share names yet differ in detail across systems:

| Topic | What to Verify Before Deployment |
|---|---|
| `CHECK` | Does the DBMS version enforce or ignore `CHECK`? Which functions/expressions are allowed? |
| `UNIQUE` and `NULL` | Are multiple `NULL`s allowed? Is `NULLS NOT DISTINCT` or an alternative supported? |
| Strings and collation | Do case sensitivity, accents, and whitespace affect uniqueness? |
| Foreign keys | Does the storage engine/config support FKs? What are defaults and `ON DELETE` behaviors? |
| Temporal types | Are timezones, precision, and conversions suitable for the data? |
| Transactions and isolation | What are the default isolation level, deadlock handling, and retry behaviors? |
| Migrations | Are online constraint/index additions supported? Is there deferred legacy-data validation? |
| Triggers/procedures | How do execution rules, privileges, performance impact, and testing differ? |

For instance, SQLite requires enabling foreign key checks per connection in common setups (`PRAGMA foreign_keys = ON`); MySQL requires an FK-supporting engine like InnoDB and version attention for `CHECK`; PostgreSQL offers `NOT VALID` for certain constraints and delayed validation; SQL Server has its own constraint-checking and trusted-constraint states.

These are **points to verify on the target running version**, never excuses to omit DB constraints. If architecture switches DBMSs, build an integrity test suite independent of application code.

## 15. Designing Tests to Prove Invariants

A solid test suite must generate **invalid inputs** and **concurrent scenarios**, not just a single succeeding request.

| Scenario | Required Outcome |
|---|---|
| Create learner without name | DB rejects via `NOT NULL` or `CHECK`, backend explains clearly |
| Create two learners with same username | At least one request rejected for uniqueness, even when sent concurrently |
| Enroll in nonexistent class | FK prevents invalid reference |
| Enroll same learner–class twice | Composite primary key blocks duplicate rows |
| Two learners compete for one seat | At most one enrollment accepted when one seat remains |
| Add enrollment then seat-reservation step fails | No "business orphan" enrollment left; whole transaction rolls back |
| Set seat count to -1 | `CHECK` rejects |
| Write `NULL` to mandatory column | `NOT NULL` rejects |
| Use API permissions of another user | Backend rejects, even if referenced IDs are valid |
| Retry same request after timeout | Does not create two enrollments / duplicate business writes |
| Import bad data via privileged tool | DB still rejects constraint violations |
| Email service fails after commit | Enrollment remains accurate; retry/notification flow handles recovery |

### 15.1. Test at the DB Layer, Not Only via API

Testing only through the API can create the illusion "the system is safe" when actually the app is checking manually while the DB lacks constraints. Test against a staging/test database using SQL statements that intentionally violate rules.

Example with `courses` from section 5:

```sql
-- Must fail because capacity <= 0:
INSERT INTO courses
    (course_code, title, capacity, remaining_seats)
VALUES ('BAD-ZERO', 'Lớp không hợp lệ', 0, 0);

-- Must fail because remaining_seats > capacity:
INSERT INTO courses
    (course_code, title, capacity, remaining_seats)
VALUES ('BAD-OVER', 'Lớp không hợp lệ', 10, 11);
```

Run error-test statements separately in a test environment. In PostgreSQL, an error inside a transaction puts the transaction into a state requiring `ROLLBACK` before continuing.

### 15.2. Concurrency Testing Requires Truly Parallel Requests

A test doing "send An's request, wait for completion, then send Bình's request" will never expose race conditions. Fire multiple nearly simultaneous requests targeting a class with one seat left, then reconcile:

- Count of confirmed successful requests.
- Row count in `enrollments` for the class.
- Value of `remaining_seats`.
- `remaining_seats >= 0` constraint.
- State after retries, timeouts, or rollbacks.

Simply checking the UI displays "0 seats" is insufficient: verify the final stored data too.

### 15.3. Testing During Migrations and Operations

During application rollouts, an older backend version may still run while a new version deploys. Test schema compatibility, old and new write paths, and how DB constraints reject obsolete invalid data.

If the application suddenly logs frequent constraint errors after deployment, that may signal a data-contract mismatch between versions; do not "solve" it by disabling constraints without understanding the root cause.

## 16. Common Mistakes

**"The UI blocks bad input, so the DB doesn't need constraints."** Users and other programs can call APIs directly; background jobs or imports can write data bypassing the UI.

**"Backend runs SELECT first, so duplicates are impossible."** `SELECT` results go stale when two transactions write concurrently. `UNIQUE` or DB-level write protection is needed.

**"`NOT NULL` means empty strings cannot be entered."** In PostgreSQL, `''` and `'   '` are not `NULL`. Explicit length/content rules are needed.

**"`CHECK` blocks NULL because the expression has a comparison."** Under 3VL, comparisons with NULL yield UNKNOWN and `CHECK` allows UNKNOWN. Add `NOT NULL` or `IS NOT NULL` as appropriate.

**"`FOREIGN KEY` means the user is authorized to use the referenced record."** FKs only protect referential integrity; access authorization is a separate concern.

**"Using transactions automatically prevents all race conditions."** Transactions provide atomicity and a specific isolation level. You must inspect contention conditions, use atomic writes/locks/`SERIALIZABLE` appropriately, and handle conflicts.

**"All invariants should be written as triggers."** Triggers help for rules hard to express declaratively, yet obscure logic, add overhead, and need careful testing; prefer declarative constraints when sufficient and use triggers intentionally.

**"The database guarantees everything, so the backend needs no checks."** The DB does not understand UX, business authorization, external-service policies, or user-facing error formatting.

**"When the DB rejects an operation, just return the raw SQL error to the browser."** That leaks internal details and creates confusing UX. The backend must map errors by code and policy.

**"With a DB transaction, sending emails/payments also rolls back."** Side effects outside the DB live outside the transaction; dedicated orchestration, idempotency, and compensation/recovery mechanisms are required.

## 17. Self-Practice

### Exercise 1. Choose the Layer of Responsibility

A form requires a learner name up to 120 characters, non-empty. **Which layers should check and why?**

*Suggested answer:* UI checks for immediate feedback; backend re-validates inputs from all clients; DB has `VARCHAR(120) NOT NULL` and a non-whitespace check per DBMS. Each layer serves a distinct purpose.

### Exercise 2. Duplicate Enrollment Bug

Two requests both `SELECT` and see no enrollment for learner 10 in class 20. Both then `INSERT`. **What must protect the final data?**

*Suggested answer:* Composite primary key or `UNIQUE (learner_id, course_id)` in the DB. One of the two writes must be rejected or handled idempotently, rather than relying on the prior `SELECT`.

### Exercise 3. Class Capacity

Only one seat remains in a class, and two different learners enroll concurrently. **Why is `PRIMARY KEY (learner_id, course_id)` not enough?**

*Suggested answer:* Two distinct key pairs are both unique-valid, yet together exceed capacity. Atomic seat reservation on the shared resource, transactions, and protection across all write paths are required.

### Exercise 4. CHECK and NULL

With `grade INTEGER CHECK (grade BETWEEN 0 AND 100)`, is `NULL` rejected?

*Answer:* No, if `NOT NULL` is absent, because the CHECK expression evaluates to UNKNOWN and SQL CHECK accepts UNKNOWN. To require a score, add `NOT NULL`.

### Exercise 5. A Cancelled Order

An order has `status = 'CANCELED'`. The application does not want it transitioning directly to `PAID`. **Why is `CHECK (status IN (...))` insufficient?**

*Suggested answer:* CHECK only checks whether the current status belongs to the set, unaware of transition history. You can use `UPDATE ... WHERE status = 'NEW'` and verify row count; if multiple write paths exist, lock down the rule in the API/procedure or an appropriate DB mechanism.

### Exercise 6. Legacy Data with Duplicate Usernames

You want to add `UNIQUE(username)` but discover many duplicate rows. **Should you delete all duplicate rows and run the migration?**

*Suggested answer:* Never arbitrarily. Define a merge/rename policy with business owners, inventory FK references, control write paths, and run the migration with reconciliation and proper backup/restore.

### Exercise 7. Confirmation Email Before COMMIT

The backend sends an "Enrollment successful" email, and then a detail `INSERT` fails causing the transaction to roll back. **Which invariant was violated?**

*Suggested answer:* The user was notified of success when the enrollment was never committed. Email is an external side effect outside the DB transaction; coordinate post-commit or use an outbox/reliable delivery mechanism, while handling duplicate sends.

### Exercise 8. Handling Database Errors

PostgreSQL returns SQLSTATE `23505` on duplicate username creation. **What should the backend do?**

*Suggested answer:* Identify the constraint error, roll back if the transaction is in an aborted state, return a policy-aligned conflict response (e.g., HTTP 409 for a REST API), and avoid returning raw SQL messages exposing table names or restricted values.

### Exercise 9. Can `FOREIGN KEY` Be Dropped for Speed?

A team wants to drop the FK between `enrollments` and `learners` because the backend already pre-checks. **What is the risk?**

*Suggested answer:* Other write paths and concurrency can create nonexistent references. Dropping an FK for technical reasons requires measuring performance, auditing all data contracts, and providing strong replacement controls; never drop it merely because one backend check exists.

### Exercise 10. Designing Exam Scores

Scores may be omitted while an exam is ungraded. Once `status = 'GRADED'`, a score between 0–100 is mandatory. **Write the constraints.**

*Reference answer (PostgreSQL):*

```sql
status VARCHAR(12) NOT NULL
    CHECK (status IN ('PENDING', 'GRADED')),
grade INTEGER
    CHECK (grade BETWEEN 0 AND 100),
CHECK (status <> 'GRADED' OR grade IS NOT NULL)
```

These three clauses verify three things: status is recognized, score is within range when present, and graded exams cannot lack a score.

## 18. Key Takeaways

- **Application validation** provides user-friendly errors, authentication/authorization, and context-aware business rules; **DB enforcement** prevents stored state from violating enforceable invariants.
- Wherever feasible, place **`NOT NULL`, `PRIMARY KEY`, `UNIQUE`, `CHECK`, and `FOREIGN KEY`** in the DBMS so every write path obeys the same rules.
- Check-then-write **is unsafe under contention** without atomic writes, locking, or appropriate isolation levels.
- **Transactions** protect atomicity; protecting cross-row/cross-table invariants requires designing all write steps and update paths consistently.
- **`CHECK` permits UNKNOWN**; forbidding `NULL` requires `NOT NULL` or an explicit presence check.
- **Foreign keys and unique constraints** protect data structure, yet do not replace authorization checks, business conditions, or cross-service guarantees.
- Constraint error classification, retry/idempotency handling, concurrency testing, and reconciled migrations are integral parts of integrity design, not an afterthought after writing DDL.

Proper division of responsibilities is not choosing **the application or the database**. It is designing a system where the application delivers clear UX and business logic, while the database serves as the reliable guardian for the invariants it can enforce.
