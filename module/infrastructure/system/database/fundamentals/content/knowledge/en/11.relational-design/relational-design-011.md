# Documenting Business Rules in a Data Dictionary

> **Chapter:** Relational Design  
> **Scope:** `DATABASE_FUNDAMENTALS` — fundamentals of database management systems, relational and non-relational models, table structures, keys and integrity constraints, normalization, basic SQL, transactions, concurrency, indexes, and principles for choosing, connecting, and operating data warehouses.

## 1. The Problem: Two People Interpreting One Field Two Different Ways

A training platform has a `status` field in the `courses` table. Developer A interprets `status = 'OPEN'` as "the course is published"; Developer B interprets it as "still accepting enrollments." Two interpretations lead to two conflicting behaviors:

- A displays the course in listings whenever `status = 'OPEN'`.
- B allows enrollments whenever `status = 'OPEN'`, even when no seats remain.
- Academic operations expects a course to remain published while **temporarily pausing new enrollments**.

Without documenting data meanings and business rules, teams can write syntactically valid SQL that produces system-wide bugs.

Another example is a `capacity` column. Some think it means **total seats**, while others think it means **remaining open seats**. If reports and the enrollment flow assume different meanings, data becomes inconsistent even while the DBMS operates normally.

A **data dictionary** is a structured artifact explaining what data represents, which values are allowed, how it links to other data, and which business rules must hold true. It bridges business language, relational models, SQL DDL, APIs, testing, and operations.

**Core idea:** documenting rules in a data dictionary aligns everyone on understanding and verification; **writing documentation alone does not make the DBMS enforce rules**. Invariants must be implemented with constraints, transactions, application logic, or other mechanisms matching their scope.

### Learning Objectives

After this lesson, you will be able to:

1. Explain the role, structure, and limitations of a data dictionary in relational design.
2. Write consistent definitions for entities, attributes, keys, value domains, mandatory participation, and `NULL` semantics.
3. Convert business statements into rules with **clear subject, conditions, exceptions, and check timing**.
4. Assign rule IDs, owners, approval sources, versions, enforcement mechanisms, and tests.
5. Distinguish rules enforced via `NOT NULL`, `CHECK`, `UNIQUE`, `FOREIGN KEY` from rules requiring transactions or application logic.
6. Use a running example to cross-reference the dictionary, ER diagram, DDL, and SQL queries.
7. Detect missing rules, contradictions, policy changes, and drift between documentation and running systems.

## 2. What Is a Data Dictionary and How Does It Differ from an ERD?

A data dictionary can be a managed spreadsheet, version-controlled YAML/Markdown files, a wiki, a metadata catalog, or a dedicated metadata database. Format matters less than having **clear definitions, ownership, traceability, and maintenance when the system changes**.

| Artifact / Tool | Question Answered | Example |
|---|---|---|
| **ER Diagram (ERD)** | Which entity types exist and how are 1:1, 1:N, N:M links structured? | One learner can have many enrollments |
| **Data dictionary** | What does `enrolled_at` mean? Nullable? What unit and source? | Timestamp DB accepted the enrollment record, UTC-aware instant |
| **Business rule catalog** | Which conditions must always hold; who decides and how are they checked? | A learner cannot enroll in the same course twice |
| **DBMS DDL / schema** | Which tables, columns, and constraints exist in the DB? | `UNIQUE(learner_id, course_id)` |
| **API contract** | What inputs/outputs does an application expose? | `POST /enrollments` requires `course_id` |
| **Test suite** | How do we prove the rule holds, including invalid inputs and concurrency? | Send two concurrent enrollment requests for the same ID pair |
| **Data catalog / lineage** | Where is data created, copied, transformed, and consumed? | `course_id` from transactional DB to analytics table |

ERDs excel at showing **relationships**, yet lack room for fine details: which fields are mandatory, what zero means, what counts as an "open course," rounding rules, effective timing, or accountable owners. Conversely, a data dictionary can reference the ERD instead of redrawing every link.

### 2.1. Logical vs. Physical Dictionaries

- **Business / conceptual level:** defines "learner," "enrollment," "open course" in accessible, DB-agnostic language.
- **Logical level:** attributes, domains, candidate keys, relationships, and constraints under the relational model.
- **Physical level:** schema/table/column names, PostgreSQL vs. MySQL types, indexes, constraint names, triggers, migrations, and implementation differences.

A good dictionary entry lets you trace from **an approved rule** to **how the DBMS or application enforces it**. You do not need to cram everything into a single cell; cross-link sections to avoid duplicating facts.

### 2.2. A Dictionary Is More Than a List of Column Names

A two-column table with "Field Name" and "Data Type" helps schema readers, yet is **insufficient** when the goal is capturing business rules. You must add semantics, validity conditions, exceptions, scope, ownership, and verification.

For example, `capacity INTEGER` does not tell you:

- Is this total capacity or remaining seats?
- Can it be 0?
- Is there an upper limit by course type?
- Can it be reduced after learners have already enrolled?
- Who may edit it, and does editing require approval?
- When a course closes, how does capacity apply?

## 3. Components of a Data Dictionary Entry

No single column set fits every organization, but a practical template covers the following groups.

| Information Group | Attributes to Record | Why Needed? |
|---|---|---|
| **Identification** | Business name, technical name, table, column, metadata ID | To point to the exact object |
| **Semantics** | Definition, scope, valid examples, what it does not mean | To avoid differing interpretations |
| **Type & domain** | Logical type, physical type, length, unit, timezone, allowed values | To design columns and APIs |
| **Presence** | Mandatory or optional, meaning of `NULL`, default value | To distinguish missing from 0/blank |
| **Identity & relations** | PK, FK, UNIQUE, natural key, referenced table, participation cardinality | To protect integrity |
| **Rules** | Rule ID, preconditions, expression, exceptions, enforcement timing | For auditability and checks |
| **Lineage** | Producing system, source of truth, transformation pipeline, consumers | To align data across systems |
| **Governance** | Business owner, technical steward, sensitivity classification | For approvals and protection |
| **Lifecycle** | Version, status, effective date, backward compatibility | To manage migrations |
| **Verification** | Enforcement location, constraint name, test path, reconciliation method | So docs do not drift from reality |

Not every field is needed in introductory exercises. The goal is identifying **minimum essential metadata** and knowing how to expand as systems grow more critical.

### 3.1. Sample Column Entry

Example for `courses.capacity`:

| Metadata Field | Illustrative Value |
|---|---|
| Attribute ID | `DD-COURSE-004` |
| Business name | Maximum class enrollment capacity |
| Technical name | `courses.capacity` |
| Definition | Total permitted enrollment seats for the class, not remaining seats |
| Domain | Integer greater than 0 |
| PostgreSQL type | `INTEGER NOT NULL` |
| Unit | Enrollment seats / learners |
| `NULL` | Not allowed |
| Default | No automatic default; must come from class-opening decision |
| Related rules | `BR-COURSE-001`, `BR-COURSE-003` |
| Business owner | Academic Operations Department |
| Data source | Course Management System |
| Enforcement | `CHECK (capacity > 0)` |
| Testing | Reject 0, -1, `NULL` |

Such records can live in a metadata repository or document. Dictionaries also need **table-level and relationship-level entries** because not every rule belongs to a single column.

### 3.2. Attributes Should Include Valid and Invalid Examples

A definition like "Course code" is not enough. Add:

- **Valid:** `DB101`, `SQL-INTRO`.
- **Invalid:** empty string, disallowed spaces, duplicate codes.
- **Edge cases:** is letter casing treated as distinct?
- **Uniqueness scope:** within one term or platform-wide?
- **Mutability:** can a course code change after enrollments exist?

Examples turn vague rules into testable specifications.

## 4. Separating Data Definitions from Business Rules

These two statements relate yet differ:

> "`courses.capacity` is the maximum number of enrollment seats for a class." — **Data definition.**

> "Every class must have `capacity > 0`, and active enrollments must never exceed `capacity`." — **Business rule.**

A definition states **what a value means**; a rule states **what is permitted or required to hold**. Multiple rules can reference one column, and one rule can span multiple tables.

### 4.1. Types of Rules Commonly Documented

| Type | Question | Example |
|---|---|---|
| **Domain** | Which values are valid? | `capacity > 0` |
| **Presence** | When may data be absent? | `learner.full_name` cannot be `NULL` or whitespace only |
| **Uniqueness** | What counts as duplicate records? | `username` unique system-wide |
| **Referential** | Can it point to a nonexistent entity? | Enrollment must reference an existing class |
| **Participation** | How many links can each entity have? | Each enrollment belongs to one learner and one class |
| **Cross-column** | How do columns in the same row constrain each other? | `seats_remaining <= capacity` |
| **Cross-row / cross-table** | What must aggregations across rows satisfy? | Total valid enrollments do not exceed capacity |
| **Temporal** | When does the condition apply? | Accept enrollments only during open window |
| **State transition** | Which transitions are permitted? | Cannot confirm when class is closed |
| **Calculation** | From what data is a value derived? | Order total = sum of quantity × unit price per rules |
| **Permissions & scope** | Who can view/edit? | Learners enroll only themselves |
| **Lifecycle** | When to retain, cancel, hide, or delete? | Retain enrollment history per policy |

**Do not cram every rule into a single `CHECK`.** Rules spanning multiple rows, multiple systems, or historical behavior demand other solutions.

### 4.2. Not All Business Rules Are Single-Row Invariants

Examples:

- "Course code consists of 3–16 uppercase letters, digits, and hyphens" → checkable within one row.
- "A learner cannot have two enrollments in the same class" → uniqueness constraint on the key pair.
- "Remaining seats are never negative" → `CHECK` on the counter column.
- "Never exceed capacity under concurrent enrollments" → requires transaction design and controlling all write paths.
- "Send confirmation email within 5 minutes after payment" → depends on async processing, not a row `CHECK`.

The dictionary should document **the appropriate enforcement mechanism**, rather than turning every requirement into an impossible SQL constraint.

## 5. Writing Business Rules as Verifiable Statements

A solid rule should answer at least seven questions:

1. **Subject:** which table, entity, transaction, or event does it apply to?
2. **Condition / trigger:** in which status or upon which action?
3. **Requirement:** what must hold, what is forbidden?
4. **Exceptions:** are any special cases accepted?
5. **Check timing:** on input, on commit, on state transition, or scheduled?
6. **Scope:** within a class, a term, or the entire system?
7. **Violation outcome:** reject, hold pending, log warning, or flag reconciliation?

Compare two phrasings:

**Vague:** "Learners cannot enroll twice."

**Clearer:**

> `BR-ENR-001` — For any `(learner_id, course_id)` pair, **at most one enrollment record** may exist in `enrollments`, regardless of creation time. When a new request duplicates the pair, the DBMS rejects it and the API returns an already-enrolled error. This rule holds platform-wide.

The second statement specifies **keys**, **scope**, **temporal semantics**, and **error handling**. Note that "at most one record for all time" is **an assumption of this example**. If the business permits retakes and keeps multiple attempts, revise the rule to "at most one active record at a time" and design keys/uniques differently.

### 5.1. Business Rule Record Template

| Field | Example |
|---|---|
| Rule ID | `BR-ENR-001` |
| Short name | A learner enrolls in a class at most once |
| Formal description | No two rows share `(learner_id, course_id)` |
| Scope | Entire `enrollments` table within one system |
| Applied timing | Any `INSERT`/`UPDATE` affecting keys |
| Exceptions | None |
| Business owner | Head of Academic Affairs |
| Source / authority | Approved enrollment policy version |
| Primary enforcement | `PRIMARY KEY (learner_id, course_id)` |
| Application handling | Alert duplicate enrollment, handle unique violation |
| Testing | Two `INSERT`s with same ID pair, including concurrent |
| Status | Approved / Implemented / Tested |
| Version | `1.0`, effective per release workflow |

Names or titles in the template are illustrative roles, not universal standards. Organizations can link IDs to a requirements tracker rather than copying long specs into tables.

## 6. Running Example: Learners, Courses, and Enrollments

We use a compact model with three entities:

- `LEARNER`: a learner with an account.
- `COURSE`: a class/course offering open for enrollment.
- `ENROLLMENT`: a record of a learner enrolling in a class.

Logical ER diagram:

```mermaid
erDiagram
    LEARNER ||--o{ ENROLLMENT : registers
    COURSE ||--o{ ENROLLMENT : receives
    LEARNER {
        bigint learner_id PK
        string username UK
        string full_name
    }
    COURSE {
        bigint course_id PK
        string course_code UK
        string title
        int capacity
        int seats_remaining
        string status
    }
    ENROLLMENT {
        bigint learner_id PK,FK
        bigint course_id PK,FK
        datetime enrolled_at
    }
```

How to read:

- A learner can have **0 to many** enrollments.
- Each enrollment must belong to **exactly one** learner.
- A course can have **0 to many** enrollments.
- Each enrollment must belong to **exactly one** course.

Within this lesson's scope, we choose the rule **at most one enrollment record per learner–course pair across its lifetime**. If classes support cancel/re-enroll workflows, redesign this part; this is exactly what a data dictionary must state clearly so developers do not guess differently.

### 6.1. Questions That Must Be Answered Before Creating Tables

| Question | Example's Decision |
|---|---|
| Is username case-sensitive? | Accepts only lowercase ASCII letters, digits, and `_` |
| Can a username duplicate? | No, unique platform-wide |
| Can display name be missing? | No; nor whitespace-only |
| Can course code duplicate? | No, unique platform-wide |
| Can a class have capacity 0? | No |
| What does `seats_remaining` mean? | Unreserved seats, within range 0..capacity |
| Can a learner have multiple enrollments in the same class? | No under example policy |
| When are enrollments accepted? | When class is `OPEN` and seats remain |
| Who is allowed to write enrollments? | Authenticated, authorized backend using transactions |
| When full, what happens? | Do not write enrollment; return intelligible rejection |

Recording these decisions **before DDL** grounds column naming, keys, and concurrency logic.

## 7. Table-Level Data Dictionary

A table-level entry must explain **what each row represents**, when it exists, and who owns it.

| Table | Each Row Represents | Primary Key | Primary Write Source | Lifecycle Notes |
|---|---|---|---|---|
| `learners` | One learner profile on the platform | `learner_id` | Accounts service | Active status can be separated from history |
| `courses` | One individually identified class/opening | `course_id` | Training management service | `OPEN`/`CLOSED` is the example's enrollment status |
| `enrollments` | One recorded learner–class pair | `(learner_id, course_id)` | Enrollment service | Example does not support multiple records per pair |

**Watch how "course" is defined:** some organizations use `COURSE` for a general subject like "Introductory SQL" offered across many terms, adding `COURSE_OFFERING` or `CLASS_SECTION` for **each enrollment opening**. In this example, `COURSE` is defined as **one class/opening with its own capacity**. The dictionary must record this to avoid confusing "curriculum subject" with "scheduled class."

### 7.1. Required Table-Level Attributes

Information to include in a table-level dictionary:

- **Purpose:** which workflow does the table support?
- **Row grain:** one learner, one class, one enrollment, or one event?
- **Candidate keys:** attribute combinations identifying rows.
- **Relationships and participation:** which links are mandatory vs. optional?
- **Write frequency and authority:** who owns it and which flows may modify it?
- **Status / lifecycle:** create, update, close, archive, delete.
- **Security / retention policy:** scope and sensitivity level.
- **Referential rules:** can a parent row be deleted when child rows exist?

Without defining "what one row is," a table easily mixes **entities**, **current state**, and **event history**, hurting normalization and queries.

## 8. Column-Level Data Dictionary: A Complete Example

Below is a concise version ready for translation to DDL. Real dictionaries can add column IDs, owners, effective dates, and test links per row.

### 8.1. `learners` Table

| Column | Business Definition | PostgreSQL Type | Required | Domain / Key |
|---|---|---|---|---|
| `learner_id` | Stable technical identifier of a learner | `BIGINT` | Yes | PK, identity-generated |
| `username` | Unique login name, lowercase ASCII per rules | `VARCHAR(40)` | Yes | 3–40 chars `[a-z0-9_]`, unique |
| `full_name` | Learner's display name | `VARCHAR(120)` | Yes | Must contain non-whitespace content after trim |

### 8.2. `courses` Table

| Column | Business Definition | PostgreSQL Type | Required | Domain / Key |
|---|---|---|---|---|
| `course_id` | Technical ID of **one class offering** | `BIGINT` | Yes | PK, identity |
| `course_code` | Public class code | `VARCHAR(16)` | Yes | 3–16 uppercase ASCII letters, digits, `-`; unique |
| `title` | Class display title | `VARCHAR(200)` | Yes | Not whitespace-only |
| `capacity` | Total permitted reservation seats | `INTEGER` | Yes | Greater than 0 |
| `seats_remaining` | Unreserved seats in current state | `INTEGER` | Yes | Between 0 and `capacity` |
| `status` | Enrollment acceptance status | `VARCHAR(12)` | Yes | `OPEN` or `CLOSED` |

### 8.3. `enrollments` Table

| Column | Business Definition | PostgreSQL Type | Required | Domain / Key |
|---|---|---|---|---|
| `learner_id` | Learner of the enrollment | `BIGINT` | Yes | FK to `learners`; part of PK |
| `course_id` | Class the learner enrolled in | `BIGINT` | Yes | FK to `courses`; part of PK |
| `enrolled_at` | Timestamp DB recorded the enrollment | `TIMESTAMPTZ` | Yes | DB default, displayed per UI timezone |

**Timestamp conventions:** PostgreSQL's `TIMESTAMPTZ` represents a timezone-aware instant internally; display formatting depends on timezone settings. Dictionaries should specify **timestamp semantics**, clock source, precision, and display/conversion rules—not just the data type.

### 8.4. Semantics of `NULL` Must Be Documented Explicitly

In the sample columns, all data columns are required. In real systems, columns such as `completed_at` or `phone_verified_at` may allow `NULL`.

A dictionary entry should state:

- **`NULL` allowed?** Yes/no.
- **If yes, what does it mean?** Not yet completed, not recorded, or not applicable?
- **Different from empty string / 0?** Yes.
- **Transition from `NULL` to real value?** Who updates it and when?
- **How will reports count it?** `COUNT(*)`, `COUNT(column)`, and aggregates handle missing values differently.

Without documenting these conventions, reports easily turn "ungraded" into score 0 or "no end date yet" into a default date.

## 9. Rule Catalog with IDs: Bridging Business and Design

A data dictionary should include **a linked rule catalog** instead of repeating the same rule with slightly different wording across individual column descriptions.

| ID | Business Rule (Assumed for Example) | Subject | Primary Enforcement Point |
|---|---|---|---|
| `BR-LRN-001` | Username required, 3–40 lowercase ASCII/digits/`_` | `learners.username` | `NOT NULL` + `CHECK` |
| `BR-LRN-002` | Username unique platform-wide | `learners.username` | `UNIQUE` |
| `BR-LRN-003` | Learner name has at least one non-whitespace char after trim | `learners.full_name` | `NOT NULL` + `CHECK` |
| `BR-CRS-001` | Class code valid and unique | `courses.course_code` | `CHECK` + `UNIQUE` |
| `BR-CRS-002` | Class capacity must exceed 0 | `courses.capacity` | `NOT NULL` + `CHECK` |
| `BR-CRS-003` | Remaining seats from 0 to capacity | `courses.seats_remaining` | `NOT NULL` + `CHECK` |
| `BR-CRS-004` | Status is only `OPEN` or `CLOSED` | `courses.status` | `NOT NULL` + `CHECK` |
| `BR-ENR-001` | No two enrollments share learner–class pair | `enrollments` | Composite primary key |
| `BR-ENR-002` | Every enrollment references existing learner and class | Both FKs of `enrollments` | `FOREIGN KEY` |
| `BR-ENR-003` | Enroll only when class is `OPEN` and seats remain | Enrollment creation flow | Conditional write + transaction |
| `BR-ENR-004` | System never accepts more than `capacity` enrollments | `courses` + `enrollments` | Transactions/control across all write paths + reconciliation |
| `BR-SEC-001` | Learners can only enroll themselves, unless granted privilege | Enrollment API | Backend authentication/authorization |

**Note:** `BR-*` names and IDs are examples for practicing governance. IDs in a real project must be stable and never reused for two different rules.

### 9.1. Do Not Treat Every Entry as One DDL Statement

For instance, `BR-CRS-002` is directly enforced by `CHECK (capacity > 0)`. However, `BR-ENR-004` spans multiple rows: if two learners enroll simultaneously, a prior `SELECT COUNT(*)` followed by `INSERT` can fail due to race conditions.

The dictionary entry should state **"DB constraint," "server transaction," "authorization," "concurrency test,"** or **"requires reconciliation,"** instead of writing a vague "backend validates" and marking it done.

### 9.2. Record the Rationale of Rules, Not Just Expressions

Examples:

- `BR-LRN-002` — **Rationale:** each username identifies one login account in the system.
- `BR-ENR-001` — **Rationale:** current policy does not permit a learner to hold multiple enrollment records for the same class.
- `BR-ENR-003` — **Rationale:** avoids overbooking and writing into closed classes.
- `BR-SEC-001` — **Rationale:** scopes privileges by learner identity.

When rules must change, maintainers can see **why they existed**, not just edit SQL syntax.

## 10. Translating Rules into PostgreSQL DDL

Below is an illustrative implementation of the data dictionary above. Syntax uses **PostgreSQL**, not guaranteed to run unchanged on every DBMS.

```sql
CREATE TABLE learners (
    learner_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    username VARCHAR(40) NOT NULL,
    full_name VARCHAR(120) NOT NULL,

    CONSTRAINT uq_learner_username UNIQUE (username),
    CONSTRAINT ck_learner_username_format
        CHECK (username ~ '^[a-z0-9_]{3,40}$'),
    CONSTRAINT ck_learner_full_name_nonblank
        CHECK (char_length(btrim(full_name)) > 0)
);

CREATE TABLE courses (
    course_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    course_code VARCHAR(16) NOT NULL,
    title VARCHAR(200) NOT NULL,
    capacity INTEGER NOT NULL,
    seats_remaining INTEGER NOT NULL,
    status VARCHAR(12) NOT NULL DEFAULT 'OPEN',

    CONSTRAINT uq_course_code UNIQUE (course_code),
    CONSTRAINT ck_course_code_format
        CHECK (course_code ~ '^[A-Z0-9-]{3,16}$'),
    CONSTRAINT ck_course_title_nonblank
        CHECK (char_length(btrim(title)) > 0),
    CONSTRAINT ck_course_capacity
        CHECK (capacity > 0),
    CONSTRAINT ck_course_remaining
        CHECK (seats_remaining BETWEEN 0 AND capacity),
    CONSTRAINT ck_course_status
        CHECK (status IN ('OPEN', 'CLOSED'))
);

CREATE TABLE enrollments (
    learner_id BIGINT NOT NULL,
    course_id BIGINT NOT NULL,
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT pk_enrollments PRIMARY KEY (learner_id, course_id),
    CONSTRAINT fk_enrollments_learner FOREIGN KEY (learner_id)
        REFERENCES learners (learner_id),
    CONSTRAINT fk_enrollments_course FOREIGN KEY (course_id)
        REFERENCES courses (course_id)
);
```

### 10.1. Constraint Names Help Trace Back to Rules

When an `INSERT` is rejected, the backend can usually inspect **the error type and constraint name**. If the dictionary records:

```text
BR-LRN-002 -> uq_learner_username -> test_unique_username
BR-CRS-003 -> ck_course_remaining  -> test_remaining_range
BR-ENR-001 -> pk_enrollments       -> test_duplicate_enrollment
BR-ENR-002 -> fk_enrollments_*     -> test_missing_parent
```

then the team can quickly map DBMS errors back to **business reasons** and suitable API messages.

Avoid embedding excessive logic inside constraint names: names should be stable, clear, aligned with system conventions, and within DBMS length limits.

### 10.2. Data Types Are Part of the Rules Too

A "non-negative seats" rule should not be stored in a `VARCHAR` only to be cast in every query. `INTEGER` fits integer seat counts; `TIMESTAMPTZ` fits `enrolled_at` representing an instant; `VARCHAR` fits class codes not used for arithmetic.

**Dictionaries must document both semantics and type:** a table can use valid SQL types that still misrepresent the business domain.

### 10.3. `CHECK` and the `NULL` Issue

In SQL, `CHECK` only rejects when an expression evaluates to `FALSE`, whereas `TRUE` and `UNKNOWN` pass. If `NOT NULL` is omitted on `capacity`, `capacity > 0` with `NULL` evaluates to `UNKNOWN` and slips past `CHECK`.

Therefore, the dictionary should specify **two distinct rules** when required: "must not be missing" and "must be greater than 0." DDL likewise needs both `NOT NULL` and `CHECK`.

## 11. Cross-Table Rules: Documenting DDL Limitations

Rule `BR-ENR-004` states total enrollments never exceed capacity. This is **not completely enforced by the DBMS** via `CHECK (seats_remaining BETWEEN 0 AND capacity)` and FKs alone.

Suppose one seat remains and two learners enroll concurrently:

```text
Time T1: Request A reads seats_remaining = 1
Time T2: Request B reads seats_remaining = 1
Time T3: A decides "seat available"
Time T4: B also decides "seat available"
Time T5: Both attempt to write an enrollment
```

This is a **check-then-act race**. Writing only "backend checks available seats" omits critical concurrency conditions from the dictionary.

### 11.1. Describing a Rule Completely Enough to Implement

A fuller entry for `BR-ENR-003`:

| Field | Content |
|---|---|
| Event | Receive request to create a new enrollment |
| Preconditions | User authorized, learner/class exist |
| Business condition | `courses.status = 'OPEN'` and `seats_remaining > 0` |
| Effect on success | Decrement one seat, add exactly one enrollment |
| Atomicity | Both changes commit or roll back together |
| Concurrency | Two requests racing for the last seat cannot both succeed |
| Duplicate enrollment | DB rejects key collision; API classifies error |
| Enforcement mechanism | Conditional update inside transaction with appropriate locking |
| Testing | 2–N concurrent requests for a class with 1 seat left |
| Operational condition | Every enrollment insert/delete/adjust path follows the same workflow |

Defining clearly **what counts as success** and **what gets rejected** matters more than a single SQL snippet.

### 11.2. Atomic Write Example in PostgreSQL

One illustrative implementation runs a conditional seat-reserving `UPDATE` and a dependent `INSERT` **within the same statement**:

```sql
-- $1 is course_id, $2 is learner_id bound by the backend.
WITH seat_reserved AS (
    UPDATE courses
       SET seats_remaining = seats_remaining - 1
     WHERE course_id = $1
       AND status = 'OPEN'
       AND seats_remaining > 0
     RETURNING course_id
)
INSERT INTO enrollments (course_id, learner_id)
SELECT course_id, $2
FROM seat_reserved
RETURNING learner_id, course_id, enrolled_at;
```

Interpretation:

- If the class is closed or full, `UPDATE` returns **0 rows**, so `INSERT` adds nothing. The API must treat this as unsuccessful, never reporting "Enrolled."
- If the enrollment insert violates an FK or primary key, the seat reservation in the same statement rolls back under PostgreSQL statement atomicity.
- When two requests race for the last seat, updating the same course row is serialized by the DBMS; the second statement cannot subtract below 0 based on a stale read.
- If the backend performs additional operations alongside enrollment, wrap them in an appropriate **transaction** and handle rollbacks.
- When deleting an enrollment or adjusting capacity, define corresponding updates to `seats_remaining`; if another write path inserts rows directly without reserving seats, counter and enrollments drift out of sync.

**Distinction:** checking "seats available" in the app is helpful for early user feedback, yet the final decision must come from **a write operation on DB-protected state**. Counting enrollments from the client before `INSERT` is not strong enough under concurrency.

### 11.3. Not Every Cross-System Requirement Belongs to the Database

If enrollment also depends on payment confirmation from an external service, the enrollment DB transaction **cannot automatically roll back the payment service's transaction**. The dictionary should link the business rule to workflow states, retries, idempotency, outbox patterns, or compensating actions per system architecture.

The dictionary can state that a `CONFIRMED` enrollment corresponds to a valid payment, while specifying **who confirms, in which state, within what timeout, and how exceptions are handled**. Never label a rule extending beyond DB transactions as "guaranteed by DB."

## 12. Documenting Calculation Rules and Derived Data

Not every column is user-entered. Some fields are **computed from other fields**:

- Order total from quantities, unit prices, taxes, and discounts.
- Remaining seats from capacity and recorded enrollments.
- Course completion rate from completed lessons and required lessons.
- Current age from birth date and reference date.

For derived data, the dictionary should record:

| Field to Specify | Example for `seats_remaining` |
|---|---|
| Logical formula | `capacity - reserved_seats` |
| What counts as "reserved"? | In the example: every `enrollments` row reserves a seat |
| Data sources | `courses.capacity` and `enrollments` |
| Update timing | Atomically with adding/removing enrollments |
| Unit | Seats / learners |
| Precision | Integer, non-negative |
| Physically stored? | Yes, as a transactionally managed counter |
| Reconciliation | Compare against count of matching enrollment rows |
| Rule owner | Academic Operations and Enrollment Service teams |

### 12.1. Right Formula, Yet Data Can Still Drift

Suppose `capacity = 10`, `seats_remaining = 3`. We deduce seven seats are taken—**provided** workflows always update in sync. If an import tool inserts enrollments without decrementing the counter, the rule breaks even though `CHECK (0 <= seats_remaining <= capacity)` stays green.

A PostgreSQL reconciliation query:

```sql
SELECT
    c.course_id,
    c.capacity,
    c.seats_remaining,
    COUNT(e.learner_id) AS enrollment_count
FROM courses AS c
LEFT JOIN enrollments AS e
    ON e.course_id = c.course_id
GROUP BY c.course_id, c.capacity, c.seats_remaining
HAVING c.seats_remaining <> c.capacity - COUNT(e.learner_id);
```

If this query returns rows, there is drift between the counter and enrollments under **the current data assumptions**. However, if the product introduces temporary holds, cancellations, refunds, or waitlists, the formula must update to match business logic. That is why the dictionary must state **the exact semantics of "reserved seats."**

### 12.2. When to Store vs. When to Recompute?

Storing `seats_remaining` speeds up availability checks and supports single-row atomic updates, yet must stay consistent with enrollments. Computing `capacity - COUNT(enrollments)` on demand avoids duplicating a counter, yet under contention requires locking, overbooking protection, and query optimization.

This is a design trade-off; the dictionary should clearly name **source fields**, **derived fields**, **formulas**, and **the reason for storing derived data**, rather than treating all columns as peers.

## 13. Time, Scope, and Exception Rules

A statement "learners can only enroll while the class is open" is vague without specifying **when and by whose clock**.

A sharper version:

> `BR-ENR-005` — New enrollment requests are accepted only when class status is `OPEN` **at the moment the write operation is processed**, within the approved enrollment window; if a pending request arrives and the class closes before writing, the write is rejected.

If `registration_opens_at` and `registration_closes_at` exist:

- Are open/close boundaries inclusive? E.g., `start <= now < end`.
- Are timestamps stored as UTC/timezone-aware instants or local wall-clock times?
- Does "now" come from the DB, backend, or user device?
- Are administrator-granted exceptions permitted?
- Does the rule evaluate at **request submission time** or **commit time**?

The dictionary must clarify both **data validity windows** and **rule evaluation timing**. Never just write "during registration hours."

### 13.1. Uniqueness Scope Must Be Specified Concretely

"Username is unique" needs to answer:

- Unique within one class, one tenant organization, or platform-wide?
- Is letter casing sensitive?
- Can deactivated usernames be reused?
- Does the rule change when merging two systems?

The current DDL puts `UNIQUE(username)` on the shared table, meaning unique **within the table** per DB comparison semantics. In a multi-tenant system, `UNIQUE(tenant_id, username)` may be required. Business rules must specify this before choosing keys.

### 13.2. Exceptions Must Have Boundaries and Audit Trails

A rule like "No enrollments after deadline" might have an exception "academic staff may extend late entry by 48 hours." Document clearly:

- Who has authority to approve?
- Which classes does the exception cover?
- Must reason and approval logs be recorded?
- Does the exception bypass **time checks** only, or also **capacity** limits?
- Can the exception be reused multiple times?

Never write simply "admins can override all rules," as that easily breaks invariants and hinders auditing.

## 14. Classifying Enforcement Levels and Testing

A useful rule catalog distinguishes **documented-only rules** from rules already enforced and tested.

An illustrative status flow:

```text
DRAFT
  ↓ reviewed by business stakeholders
APPROVED
  ↓ backed by enforcement code and linked migration
IMPLEMENTED
  ↓ covered by functional, bad-data, and concurrency tests as needed
VERIFIED
  ↓ retired from active enforcement, history retained
RETIRED
```

Never mark `VERIFIED` solely because a `CHECK` clause exists in a document. Point to **executed test cases**, environment, and traceable results.

### 14.1. Traceability Matrix from Rules to Enforcement Points

| Rule | UI / Backend | DBMS | Tests |
|---|---|---|---|
| `BR-LRN-001` | Show username rules | `ck_learner_username_format` + `NOT NULL` | Empty/boundary length/uppercase |
| `BR-LRN-002` | Friendly duplicate message | `uq_learner_username` | Two `INSERT`s with same username, including concurrent |
| `BR-CRS-003` | Display seat counts | `ck_course_remaining` | Write -1; write above capacity |
| `BR-ENR-001` | Warn already enrolled | `pk_enrollments` | Insert duplicate ID pair |
| `BR-ENR-002` | Validate input IDs | Two FKs | Enroll nonexistent ID |
| `BR-ENR-003` | Check permission + full-class notice | Conditional write in transaction | Two users racing for last seat |
| `BR-SEC-001` | Verify caller permissions | DB roles/RLS optionally added | One learner enrolling on behalf of another |

The `DBMS` column can list **constraints**, transactions/stored procedures, triggers, RLS, indexes, or references to other implementation patterns. If there is no DB-level guarantee, never write "DB constraint" just to fill the table nicely.

### 14.2. Bidirectional Traceability

- **From requirements to code:** `BR-ENR-001` → constraint name → table-creation migration → test.
- **From code to requirements:** see `pk_enrollments` or `WHERE status = 'OPEN'` → find which approved rule mandates it.
- **From operational error to root cause:** when DB returns a unique violation, backend maps constraint name to "Already enrolled in this class."

Bidirectional traceability uncovers **rules whose enforcement was lost** after refactoring or **stale code persisting** after policy changes.

## 15. Example Tests Derived from the Dictionary

A dictionary should generate test cases, not merely serve as passive docs.

### 15.1. Valid Data

```sql
INSERT INTO learners (username, full_name)
VALUES ('mai_anh', 'Mai Anh')
RETURNING learner_id;

INSERT INTO courses
    (course_code, title, capacity, seats_remaining, status)
VALUES ('SQL-INTRO', 'SQL căn bản', 2, 2, 'OPEN')
RETURNING course_id;
```

The application retrieves real IDs from `RETURNING` and calls the safe enrollment flow. Never assume IDs are always 1, because sequences may have advanced.

### 15.2. Invalid Data That Must Be Rejected

```sql
-- PostgreSQL: each statement below intentionally violates one constraint.
-- Execute separately in a test database.

-- Username too short.
INSERT INTO learners (username, full_name)
VALUES ('ab', 'Mai Anh');

-- Username contains uppercase outside allowed domain.
INSERT INTO learners (username, full_name)
VALUES ('Mai_Anh', 'Mai Anh');

-- Display name contains only whitespace.
INSERT INTO learners (username, full_name)
VALUES ('mai_anh2', '   ');

-- Invalid capacity.
INSERT INTO courses
    (course_code, title, capacity, seats_remaining)
VALUES ('SQL-BAD', 'SQL kiểm thử', 0, 0);

-- Remaining seats exceed capacity.
INSERT INTO courses
    (course_code, title, capacity, seats_remaining)
VALUES ('SQL-BAD2', 'SQL kiểm thử', 2, 3);
```

These illustrative error statements should not run sequentially inside a PostgreSQL transaction already aborted into error state without `ROLLBACK`. These are **intentional bad-data tests**, not commands for production systems.

### 15.3. Testing Uniqueness

Dictionary records `BR-LRN-002` → test:

- Insert the same username twice.
- Write concurrently from two connections.
- Write differing casing: under the lowercase-ASCII rule, uppercase values must be rejected by `CHECK` before uniqueness even applies.
- If changing policy to allow Unicode/case-insensitive usernames, update tests and normalization/uniqueness rules accordingly.

### 15.4. Testing Referential Integrity and Concurrency

From `BR-ENR-002` and `BR-ENR-003`, test:

- `INSERT` enrollment with nonexistent `learner_id` → FK violation.
- `INSERT` enrollment with nonexistent `course_id` → FK violation.
- Two requests for the same learner/class → at most one enrollment record created.
- Two distinct learners racing for a class with 1 seat left → at most one succeeds.
- Transaction rolled back after reserving a seat → seat must not leak.
- API timeout after uncertain commit → retry must avoid duplicate writes.

Concurrency tests must execute **nearly simultaneously**, not just sequentially before declaring the system safe.

## 16. Lifecycle Governance of the Data Dictionary

A dictionary is useful only if it continuously reflects **currently active policies** and how the system enforces them.

### 16.1. Business Owners and Technical Owners

- **Business owner:** decides and approves semantics, rules, and exceptions. E.g., Academic Head approves "whether a learner can re-enroll in the same course."
- **Data steward:** ensures terminology consistency, description quality, and update workflows.
- **Technical owner:** ensures schemas, migrations, APIs, indexes, tests, and monitoring implement the rules.
- **Security/privacy owner:** advises on access controls, sensitivity classification, retention, and sharing where applicable.
- **Data consumers:** report when definitions cause ambiguity or reporting errors.

One person may wear multiple hats in small teams, yet **business approval authority** and **technical implementation accountability** should stay clear.

### 16.2. Changing the Re-Enrollment Policy: A Migration Example

Suppose old rule `BR-ENR-001` forbade two rows with the same `(learner_id, course_id)`. A year later, Academic Affairs decides **learners may retake courses**, with at most **one ACTIVE enrollment** per class at any moment.

Merely dropping `PRIMARY KEY (learner_id, course_id)` could accidentally permit unlimited duplicate active enrollments. The proper change must review:

1. **Row grain definition:** a row now represents **one enrollment attempt**, no longer "one learner–class pair."
2. **Primary key:** add `enrollment_id` or `attempt_no` to identify attempts.
3. **Status:** add `ACTIVE`, `CANCELED`, or equivalent lifecycle concepts.
4. **Uniqueness:** only one `ACTIVE` enrollment per pair, potentially via a PostgreSQL partial unique index.
5. **Capacity accounting:** cancelling and re-enrolling must keep seat counts consistent.
6. **APIs and reports:** existing endpoints, enrollment counts, and distinct-learner counts may change semantics.
7. **Historical data:** migrate legacy rows and assign traceable new identifiers.
8. **Tests and docs:** update rule IDs/versions, test suites, and data contracts.

Example of **one piece** of the new PostgreSQL design (not a complete migration):

```sql
-- Assuming enrollments ALREADY has enrollment_id, learner_id, course_id, status.
CREATE UNIQUE INDEX uq_one_active_enrollment
    ON enrollments (learner_id, course_id)
    WHERE status = 'ACTIVE';
```

This enforces at most one **ACTIVE** enrollment per pair, yet does not itself define cancellation, seat reservation, state transitions, or concurrent status updates. This snippet only illustrates **the impact of a rule change on keys and constraints**. Do not run this index statement against the unmodified legacy table structure.

### 16.3. Controlling Changes Through a Cycle

```mermaid
flowchart TD
    A["Business requirement changes"] --> B["Review dictionary and related rules"]
    B --> C["Approve semantics, scope, exceptions"]
    C --> D["Design schema / API / migration"]
    D --> E["Test legacy data and concurrency"]
    E --> F["Deploy with controls"]
    F --> G["Reconcile and monitor"]
    G --> H["Update status, version, and reference docs"]
```

Dictionaries need **versioning and changelogs**. Never silently edit a definition line while leaving old reports and APIs running under prior semantics without notice.

## 17. Common Mistakes When Documenting Business Rules

**"A data dictionary only needs column names and types."** Without business semantics, `NULL` rules, units, domains, lineage, and rules, consistent design is difficult.

**"'Must not duplicate' is clear enough."** Not enough without knowing which columns define duplication, within what scope, whether casing matters, and whether cancelled records can be reused.

**"Documented in the dictionary means the DB guarantees it."** Docs do not self-enforce. Corresponding DDL, transactions, code, and tests are required.

**"Tables with FKs mean the ERD and business rules are fully enforced."** FKs enforce references, not all min/max counts, state histories, capacities, or access permissions.

**"Having `CHECK (score >= 0)` guarantees the column cannot be missing."** With `NULL`, comparisons evaluate to `UNKNOWN`, which `CHECK` can allow. Add `NOT NULL` when presence is mandatory.

**"Remaining seats equals capacity."** False under the example's definitions. One is **total capacity**, the other is **unreserved seats**.

**"Just validate in the backend before writing."** Concurrent requests can read the same stale state; scoped constraints/atomic writes are needed.

**"Rules are identical across all organizations."** "Learner ID," "course," "enrollment," and "completed" vary in meaning. Never copy rules without confirming approval sources.

**"Every exception can be handled by admin privileges."** Exceptions need types, bounds, approvers, and audit logs; never break invariants ad hoc.

**"One report formula is enough; no need to document time definitions."** Identical formulas with different date boundaries, time zones, or cancellation handling yield different numbers.

**"Changing a rule only needs updating documentation."** Analyze impacts on schemas, migrations, legacy data, APIs, tests, reports, and operations.

**"Every business rule should become a trigger."** Triggers can help with some invariants, yet add complexity and must be tested for performance, concurrency, permissions, and observability. Prefer declarative constraints when sufficient.

## 18. Practice Exercises

### Exercise 1. Writing a Column Definition

A table has `reserved_count INTEGER`. Requirement: "quantity already reserved," unclear whether temporary holds count.

**Question:** What minimum questions must you ask before placing `CHECK`?

*Suggested answer:* Counting unit, which statuses count as "reserved," whether `NULL` is permitted, class/opening scope, update timing, data source, and rollback rules on cancellation. `CHECK (reserved_count >= 0)` only guards the value domain, not what "reserved" means.

### Exercise 2. Turning Vague Statements into Rules

Vague statement: "Each learner can enroll only once."

**Question:** Rewrite into a rule specifying subject, scope, timing, and exceptions.

*Reference answer:* "Within a single class opening, no two enrollment records may share `(learner_id, course_id)` at any time; this applies even when cancelled, with no exceptions. To retake, a separate class opening is required." This is one selectable policy, not universal truth across all platforms.

### Exercise 3. Choosing Enforcement Locations

Fill in the appropriate mechanism for:

1. Username is non-`NULL`.
2. Username is unique.
3. Enrollment belongs to an existing learner.
4. Never exceed capacity when two users race for the last seat.
5. A learner can enroll only themselves.

*Answer:* (1) `NOT NULL`; (2) `UNIQUE` / suitable index; (3) `FOREIGN KEY`; (4) conditional writes, transactions, and unified write paths; (5) backend authentication and authorization, optionally supplemented by DB permissions/RLS.

### Exercise 4. Distinguishing NULL and 0

Column `final_grade INTEGER` may be missing before grading. Someone proposes storing 0 instead of `NULL` so `AVG(final_grade)` runs easily.

*Answer:* Do not do this if 0 is a valid real score. `NULL` means "ungraded"; `0` means "graded and scored 0." Replacing it skews analytics and must follow business rules.

### Exercise 5. Writing a Column Dictionary Entry

Create a dictionary entry for `courses.course_code` covering name, definition, type, domain, `NULL`, uniqueness, examples, owner, and testing.

*Hint:* Use Section 8's definitions; clarify the class code identifies an **opening**, not a general subject, and test missing, malformed, and duplicate codes.

### Exercise 6. Distinguishing DDL from Cross-Row Invariants

The sample schema has `CHECK (seats_remaining BETWEEN 0 AND capacity)`. Can two staff members both enroll someone successfully when 1 seat remains if the backend does a prior `SELECT` followed by two separate writes?

*Answer:* Yes, there is a risk if write paths are not atomically protected. CHECK keeps seats non-negative, yet does not automatically ensure enrollment row count and counter stay aligned. Transactions and conditional updates are needed, with no alternative write paths bypassing them.

### Exercise 7. Mapping Rules to Tests

Given rule `BR-ENR-001`: each learner–class pair appears at most once.

**Question:** List two test cases, including one concurrency test.

*Answer:* (1) Insert the same pair twice sequentially; the second fails. (2) Two connections attempt inserting the same pair nearly simultaneously; at most one commits; backend handles unique/idempotency errors.

### Exercise 8. Username Uniqueness Scope

A platform begins serving multiple organizations. Each organization may have its own `admin` account. How must the old `UNIQUE(username)` rule be revisited?

*Answer:* Scope uniqueness by organization, e.g., `UNIQUE(tenant_id, username)`, protect `tenant_id`, and enforce authorization. Update the dictionary, schema, APIs, migrations, and legacy data tests.

### Exercise 9. Effective Dates and Timezones

A class accepts enrollments until "23:59 on the last day of the month." Is that description sufficient?

*Answer:* No. Specify timezone, minutes/seconds/nanoseconds, inclusive vs. exclusive closing boundary, clock source, and requests submitted just before a delayed commit. Often expressed cleanly with an exclusive upper bound `now < registration_closes_at` in a unified timezone and clock.

### Exercise 10. Changing Retake Rules

Initially `PRIMARY KEY (learner_id, course_id)`. Now learners can cancel and re-enroll in the same class. What must change?

*Suggested answer:* Redefine row grain as one enrollment attempt, add an attempt identifier, include status, enforce at most one ACTIVE attempt, update capacity handling, and adjust migrations, APIs, and tests. Do not simply drop the primary key and leave duplicate data unchecked.

### Exercise 11. Writing a Traceability Path

From `BR-LRN-002` "unique username," write the chain from requirement to operations.

*Illustrative answer:* `BR-LRN-002` → `learners.username` → `uq_learner_username` → migration creating `UNIQUE` → duplicate and concurrent insert tests → backend classifies unique violations → API returns appropriate message → monitor conflict error metrics.

### Exercise 12. Reporting Discrepancy from Differing Definitions

Academic Affairs reports "100 learners"; Engineering reports "120 enrollments." Is one side necessarily wrong?

*Answer:* No. 100 distinct learners could have created 120 enrollments. Clarify **row grain**, KPI definitions of "learner" vs. "enrollment," status/time filters, and `COUNT(DISTINCT learner_id)` vs. `COUNT(*)`.

### Exercise 13. Handling Exceptions

An instructor is permitted to add a late learner after the deadline. Should the system temporarily disable all constraints on `enrollments`?

*Answer:* No. Time exceptions need explicit approvers and bounds. PK/FK, duplicate rules, capacity, and permissions still need protection; if a separate capacity override exists, it must be approved and audited.

### Exercise 14. Reviewing Legacy Data Before Migration

The new dictionary requires `capacity > 0`, yet the legacy table has some classes with `capacity = 0`. Should we run `ALTER TABLE ... ADD CHECK` and automatically reset them all to 1?

*Answer:* Do not auto-change without understanding what those legacy classes mean. Profile the data, consult the business owner, fix/backfill per policy, update write paths, and roll out constraints using appropriate DBMS features with logging/reconciliation.

## 19. Checklist When Handing Over a Data Dictionary

Before signing off a relational model for deployment, verify:

- [ ] Every table defines **what one row represents**.
- [ ] Every column has a name, meaning, type, unit, domain, and examples.
- [ ] Nullable fields document **when and why values may be missing**.
- [ ] Primary keys, candidate keys, FKs, and uniqueness rules are specified.
- [ ] ERD relationships are translated into properly scoped constraints, including mandatory/optional.
- [ ] Key business rules have **IDs, verifiable descriptions, owners, versions, and approval sources**.
- [ ] Cross-row/cross-table rules state transaction mechanisms, write paths, and concurrency tests.
- [ ] Temporal rules specify timezone, boundaries, and evaluation timing.
- [ ] Access-control rules are not confused with FKs or hard-to-guess IDs.
- [ ] Derived data rules document sources, formulas, update mechanisms, and reconciliation.
- [ ] Traceability exists from rules to DDL, APIs, migrations, and tests.
- [ ] All schema/policy changes evaluate existing data and include approvers.
- [ ] Anything **not yet enforced** is marked honestly rather than labeled "guaranteed."
- [ ] A process exists to detect drift between the dictionary, running schemas, and business outputs.

## 20. Key Takeaways

- A **data dictionary** is the semantic contract connecting business needs with relational models and running systems; it requires far more than column names and types.
- **Data definitions** state what values mean; **business rules** state what must hold, in what scope, and when.
- Every rule should have **a stable ID, subject, conditions, exceptions, owner, enforcement point, and tests**.
- Key, domain, and referential invariants generally fit `NOT NULL`, `CHECK`, `UNIQUE`, `PRIMARY KEY`, and `FOREIGN KEY`.
- **Cross-row/cross-table, state-machine, and concurrency** invariants require transaction design, atomic writes, and write-path control—not just writing "backend checks."
- Rules for `NULL`, time, units, statuses, and uniqueness scope must be written explicitly, as they are common sources of reporting and integrity bugs.
- **Documentation does not enforce data by itself**; link dictionaries to DDL, migrations, APIs, tests, and monitoring.
- Dictionaries must be **maintained under version control** as rules evolve, especially changes affecting keys or row grain.

Documenting business rules in a data dictionary aligns design, engineering, QA, analytics, and operations around **a shared data language**. When every definition traces to corresponding constraints and tests, the relational model is not just formally valid—it preserves business meaning as the system evolves.
