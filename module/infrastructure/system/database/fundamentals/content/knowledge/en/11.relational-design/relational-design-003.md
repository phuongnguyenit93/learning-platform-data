# Mapping One-to-One Relationships and Ensuring Uniqueness

## 1. The Problem: Is "One Profile per Person" as Simple as It Sounds?

A learning platform stores learner information in a `learners` table and wants to add an **extended profile** containing preferred language, biography, and personal preferences. The business requirement is:

> Each learner has **at most one** extended profile; each extended profile must belong to **exactly one** learner.

If you only create a `learner_id` column in the profile table, two profile rows could point to the same learner. Then the actual relationship is **one-to-many (1–N)**, even if the designer names the table "one-to-one profile."

To model **one-to-one (1–1)** properly, you must understand **relationship multiplicity**, **mandatory/optional participation**, and database-level constraints. In the **Relational Design** chapter of **DATABASE_FUNDAMENTALS**, this lesson focuses on two common 1–1 mapping approaches:

1. **Shared primary key:** the secondary table's key is also a foreign key to the primary table.
2. **Foreign key with a unique constraint (`foreign key + UNIQUE`):** the secondary table has its own key; the linking column is constrained against duplicates.

The lesson also explains when **you do not need to split tables**, how to handle `NULL`, the meaning of `ON DELETE`, cases requiring mandatory 1–1 on both sides, and traps when data changes over time.

**Learning objectives:** After this lesson, learners can correctly read 1–1/0..1 notation; choose FK placement; write PostgreSQL DDL with `PRIMARY KEY`, `FOREIGN KEY`, `UNIQUE`, and `NOT NULL`; prove that a schema allows at most one linked record; distinguish "at most one" from "must have one"; design queries, handle legacy data, and run safe transactions.

The SQL examples use **PostgreSQL**. The core ideas apply across many relational DBMSs, though details regarding `NULL` in `UNIQUE`, partial indexes, and deferred constraints depend on the product and version.

## 2. A One-to-One Relationship Is Described in Both Directions

A **1–1 relationship** states that a record on side A links to **at most one** record on side B, and a record on side B links to **at most one** record on side A.

This **does not automatically mean** every record A or B must have a partner. When reading requirements, separate two axes:

- **Maximum cardinality:** at most one or at most many?
- **Minimum participation:** can it be absent (0), or is it mandatory (1)?

### 2.1. Common Possibilities

| From Side A to B | From Side B to A | Interpretation |
| --- | --- | --- |
| `0..1` | `1..1` | Each A may not have B yet; each B must belong to exactly one A |
| `0..1` | `0..1` | Both sides can stand independently, but neither can pair with more than one partner |
| `1..1` | `1..1` | Each A must have exactly one B, and each B must have exactly one A |
| `1..1` | `0..1` | Each A must have B; B may not yet be linked to A |

Example **learner–profile**: a learner may not have filled out an extended profile yet, whereas an existing profile must belong to a learner. This is **`0..1` from learner to profile** and **`1..1` from profile to learner**.

```mermaid
erDiagram
    LEARNERS ||--o| LEARNER_PROFILES : "may have"
    LEARNERS {
        bigint learner_id PK
        text email
        text full_name
    }
    LEARNER_PROFILES {
        bigint learner_id PK,FK
        text preferred_language
        text bio
    }
```

In the diagram, on the `LEARNER_PROFILES` end, the optional-one symbol indicates each learner has **0 or 1** profile. On the `LEARNERS` end, the exactly-one symbol indicates a profile must link to **one** learner.

**Checking both directions is mandatory.** If you only ask "each profile belongs to one learner," a 1–N relationship also satisfies that statement. You must also ask "how many profiles can one learner have?".

### 2.2. One-to-One vs. One-to-Many and Many-to-Many

| Requirement | Relationship Type | Common Representation |
| --- | --- | --- |
| One learner has many enrollments; each enrollment belongs to one learner | 1–N | FK `enrollments.learner_id`, no standalone `UNIQUE` on this column |
| Each learner has at most one profile; each profile belongs to one learner | 1–1 | Shared PK or `UNIQUE NOT NULL` FK |
| One learner enrolls in many courses; one course has many learners | N–N | Junction table `enrollments` with two FKs and appropriate keys/constraints |
| One enrollment is issued at most one certificate; each certificate belongs to one enrollment | 1–1 | FK `certificates.enrollment_id UNIQUE NOT NULL` |

**SQL differentiation rule:** An FK from B to A only guarantees that each row in B references a valid row in A (if non-NULL); it **does not yet limit** how many rows in B reference the same A. Enforcing "at most one" requires adding **`UNIQUE` on the FK** or having the **FK also serve as the PK**.

## 3. First: Do You Really Need to Split into Two Tables?

Not every logical 1–1 relationship needs two physical tables.

Suppose every learner must have a `preferred_language` field, which is a simple attribute read alongside the learner and has no separate access permissions or lifecycle. In that case, a single table may make sense:

```sql
CREATE TABLE learners_simple (
    learner_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name TEXT NOT NULL,
    preferred_language TEXT NOT NULL DEFAULT 'vi'
);
```

Storing `preferred_language` directly in `learners_simple` avoids `JOIN`s when querying and prevents missing-row issues in a secondary table.

Splitting tables usually has stronger justification when:

- The group of attributes is **optional**, and many learners do not need them.
- Data is **sensitive**, with different authorization or retention policies.
- Attributes have **their own lifecycle**: created later, approved, or revoked per business rules.
- The attribute group is large, rarely read, and needs separation of load and access patterns.
- Another system or functional component manages the extension under an independent workflow.
- You need to normalize relationships with secondary entities that have distinct requirements.

**Do not split just because "a table needs a primary key."** An attribute can stay in the main table. Conversely, keeping a sensitive group of data in the main table does not automatically make the model wrong, though it can be disadvantageous for access control and operations.

## 4. Approach 1 — Shared Primary Key

This is the natural choice when the secondary table **has no independent identity** separate from the main table. The profile's ID **is** the learner's ID.

### 4.1. Declaring Tables in PostgreSQL

The example below is a standalone schema for use in a fresh test database:

```sql
CREATE TABLE learners (
    learner_id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    full_name TEXT NOT NULL
              CHECK (length(btrim(full_name)) > 0),
    email TEXT NOT NULL UNIQUE
);

CREATE TABLE learner_profiles (
    learner_id BIGINT PRIMARY KEY
               REFERENCES learners(learner_id)
               ON DELETE CASCADE,
    preferred_language TEXT NOT NULL DEFAULT 'vi',
    timezone_name TEXT NOT NULL DEFAULT 'Asia/Ho_Chi_Minh',
    bio TEXT
);
```

The `learner_profiles.learner_id` column holds **two roles simultaneously**:

1. **`PRIMARY KEY`:** each `learner_id` appears **at most once** in `learner_profiles` and cannot be `NULL`.
2. **`FOREIGN KEY`:** that `learner_id` value must exist in `learners`.

Thus **each profile belongs to exactly one learner, and each learner has at most one profile**. There is no need to add `UNIQUE(learner_id)` because `PRIMARY KEY` already includes uniqueness.

**Note on `ON DELETE CASCADE`:** deleting a learner causes the secondary profile to be deleted as well. This is a data lifecycle choice, suitable when a profile makes no sense if the learner is deleted and there is no retention requirement. It does **not** mean deleting a profile automatically deletes the learner.

### 4.2. Inserting Illustrative Data

```sql
INSERT INTO learners(learner_id, full_name, email)
VALUES
    (1, 'An', 'an@example.com'),
    (2, 'Bình', 'binh@example.com');

INSERT INTO learner_profiles(
    learner_id, preferred_language, timezone_name, bio
)
VALUES (1, 'vi', 'Asia/Ho_Chi_Minh', 'Đang học SQL');
```

Result:

**`learners`**

| learner_id | full_name | email |
| ---: | --- | --- |
| 1 | An | an@example.com |
| 2 | Bình | binh@example.com |

**`learner_profiles`**

| learner_id | preferred_language | timezone_name | bio |
| ---: | --- | --- | --- |
| 1 | vi | Asia/Ho_Chi_Minh | Đang học SQL |

An has a profile; Bình does not yet have a profile. This model is **valid**, because the learner side only requires `0..1` profiles.

### 4.3. Testing Uniqueness and Referential Violations

Try **each statement separately** in a test environment:

```sql
-- Invalid: profile for learner_id = 1 already exists.
INSERT INTO learner_profiles (learner_id, bio)
VALUES (1, 'Hồ sơ thứ hai của An');

-- Invalid: learner_id = 999 is not in learners.
INSERT INTO learner_profiles (learner_id, bio)
VALUES (999, 'Hồ sơ mồ côi');

-- Invalid: PK cannot be NULL.
INSERT INTO learner_profiles (learner_id, bio)
VALUES (NULL, 'Không xác định học viên');

-- Valid: learner Bình does not have a profile yet.
INSERT INTO learner_profiles(learner_id, bio)
VALUES (2, 'Hồ sơ của Bình');
```

If using PostgreSQL and an erroneous statement occurs inside an explicit transaction, you must handle `ROLLBACK` or `SAVEPOINT` before continuing. Do not treat a block with multiple failing statements as a script to execute all at once expecting subsequent statements to succeed.

### 4.4. Why Is It Called "Shared PK"?

With this design, there is no need for a separate auto-generated `profile_id` column. The profile and the learner are linked by **the same identifier**:

```text
learners:
    learner_id = 1        --> Learner An

learner_profiles:
    learner_id = 1        --> An's profile
    (both PK and FK)
```

Advantages:

- Short DDL that clearly expresses identity dependence.
- Cannot accidentally create two profiles for the same learner.
- No extra ID column or separate `UNIQUE` constraint needed.
- Referencing and joining tables use the same key, which is often convenient for queries.
- Creating a profile for a nonexistent learner is blocked by the DBMS.

Limitations:

- The secondary profile has no independent ID; if the business needs to manage multiple **profile versions** or profile types, the model must change.
- Changing a learner's identifier affects the profile; in practice, use stable IDs to minimize PK changes.
- The secondary table may lack a row for some time after creating a learner; PK/FK alone does **not yet** force every learner to have a profile.

## 5. Approach 2 — Separate Key and UNIQUE Foreign Key

Sometimes the record on the secondary side has an **independent identity**, is published externally, or is referenced in business flows. For example, each **course enrollment** can be issued **at most one official completion certificate**; the certificate has its own code for public verification.

### 5.1. Schema with Two Distinct Keys

We use the `learners` table already created; add `courses` and `enrollments`, then the certificates table:

```sql
CREATE TABLE courses (
    course_id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    title TEXT NOT NULL
);

CREATE TABLE enrollments (
    enrollment_id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    learner_id BIGINT NOT NULL REFERENCES learners(learner_id),
    course_id BIGINT NOT NULL REFERENCES courses(course_id),
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (learner_id, course_id)
);

CREATE TABLE completion_certificates (
    certificate_id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    enrollment_id BIGINT NOT NULL UNIQUE
                  REFERENCES enrollments(enrollment_id),
    certificate_code TEXT NOT NULL UNIQUE,
    issued_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

In this design:

- `completion_certificates.certificate_id` is the certificate's **independent PK**.
- `completion_certificates.enrollment_id` is the **FK** to the enrollment.
- `UNIQUE(enrollment_id)` ensures an enrollment **cannot have two certificates**.
- `NOT NULL` ensures an existing certificate must be tied to an enrollment.
- `UNIQUE(certificate_code)` protects the public certificate code from duplicates; it **does not replace** `UNIQUE(enrollment_id)`.

In `enrollments`, `UNIQUE(learner_id, course_id)` is **an example assumption**: each learner enrolls in a course at most once. If a learner can retake the course across multiple terms, you must add a term/attempt or design an appropriate business key; certificate issuance remains tied to **the specific enrollment**.

```mermaid
erDiagram
    ENROLLMENTS ||--o| COMPLETION_CERTIFICATES : "is issued"
    ENROLLMENTS {
        bigint enrollment_id PK
        bigint learner_id FK
        bigint course_id FK
    }
    COMPLETION_CERTIFICATES {
        bigint certificate_id PK
        bigint enrollment_id FK,UK
        text certificate_code UK
        timestamptz issued_at
    }
```

From enrollment to certificate is `0..1`: the course might not be completed or a certificate might not yet be issued. In the reverse direction, every certificate must tie to exactly one enrollment.

### 5.2. Why Is an FK Alone Not Enough?

If declared as:

```sql
-- WRONG design if business requires 1–1:
CREATE TABLE demo_certificates_without_unique (
    certificate_id BIGINT PRIMARY KEY,
    enrollment_id BIGINT NOT NULL
                  REFERENCES enrollments(enrollment_id)
);
```

Then two certificates with different `certificate_id` values can still reference **the same** `enrollment_id`. The DBMS only checks that the target enrollment exists, **not how many times it is referenced**.

To shift from **1–N** capability to **1–1**, constrain the many side:

```sql
-- A valid alternative structure:
enrollment_id BIGINT NOT NULL UNIQUE
              REFERENCES enrollments(enrollment_id)
```

The snippet above is a **column definition fragment** for illustration, not a standalone SQL command to run after `CREATE TABLE`.

### 5.3. Behavioral Illustration

Assuming valid enrollments `enrollment_id = 1001` and `1002` already exist:

```sql
-- One certificate for enrollment 1001:
INSERT INTO completion_certificates(
    certificate_id, enrollment_id, certificate_code
) VALUES (501, 1001, 'CERT-2026-0001');

-- Invalid: enrollment_id = 1001 is already used by a certificate.
INSERT INTO completion_certificates(
    certificate_id, enrollment_id, certificate_code
) VALUES (502, 1001, 'CERT-2026-0002');

-- Valid for 1–1 if enrollment 1002 exists:
INSERT INTO completion_certificates(
    certificate_id, enrollment_id, certificate_code
) VALUES (503, 1002, 'CERT-2026-0003');
```

To run the example, **insert `courses` and `enrollments` first**; the IDs and statements here are illustrative. Business rules such as "must achieve a passing score to receive a certificate" are **not** automatically checked by this schema.

**Important assumption:** only one official certificate per enrollment. If certificates can be **re-issued multiple times as independent issuances**, consider a **1–N** model between enrollment and issuances, or 1–1 for the current certificate plus an issuance history table. Do not add `UNIQUE` before clarifying the business rules.

### 5.4. When to Choose Shared Primary Key vs. Separate Key?

| Question | Shared PK | FK + UNIQUE and Separate PK |
| --- | --- | --- |
| Does the secondary record have an independent public identity? | Not typical | More suitable |
| Does the secondary record's life depend on the main record? | Very suitable | Can also be used |
| Need a separate short/stable ID for the secondary object? | Not built-in | Yes |
| Want the FK to always be mandatory? | PK also forbids NULL | Explicitly declare `NOT NULL` |
| Want to enforce at most one secondary record per main record? | PK on FK | `UNIQUE` on FK |
| Simplicity | Fewer columns/constraints | More flexible, needs extra constraints |

Both approaches guarantee **at most one partner**, provided the right constraints are used. Neither option is always best for every entity type.

## 6. Optional One-to-One on Both Sides: Nullable UNIQUE FK

Consider an organization with employees and lockers:

> An employee can be assigned at most one locker; a locker can be unassigned or assigned to at most one employee.

This is a **`0..1` relationship on both sides**.

```mermaid
erDiagram
    EMPLOYEES o|--o| LOCKERS : "may be assigned"
    EMPLOYEES {
        bigint employee_id PK
        bigint locker_id FK,UK
    }
    LOCKERS {
        bigint locker_id PK
        text locker_code UK
    }
```

### 6.1. Which Side Holds the FK?

We can place `locker_id` on `employees` because when viewing an employee, the application often needs to know which locker is assigned. Standalone example:

```sql
CREATE TABLE lockers (
    locker_id BIGINT PRIMARY KEY,
    locker_code TEXT NOT NULL UNIQUE
);

CREATE TABLE employees (
    employee_id BIGINT PRIMARY KEY,
    full_name TEXT NOT NULL,
    locker_id BIGINT UNIQUE
              REFERENCES lockers(locker_id)
);
```

Here `locker_id` **does not have `NOT NULL`** because an employee might not yet have a locker assigned.

Suppose:

```sql
INSERT INTO lockers (locker_id, locker_code)
VALUES (10, 'L-10'), (20, 'L-20');

INSERT INTO employees(employee_id, full_name, locker_id)
VALUES
    (1, 'Lan', 10),
    (2, 'Minh', NULL),
    (3, 'Nga', NULL);
```

In PostgreSQL with default `UNIQUE` semantics:

- Employee Lan has locker 10.
- Minh and Nga both have `locker_id = NULL`; this is **valid**.
- Locker 20 is not yet assigned to anyone.
- Another employee cannot be given `locker_id = 10`, because it violates `UNIQUE`.
- `locker_id = 999` cannot be assigned if that locker does not exist, because it violates the FK.

### 6.2. Two Questions About NULL and UNIQUE

**Question 1: Does `UNIQUE(locker_id)` allow multiple employees with `NULL`?**

In PostgreSQL, **yes by default**. NULL represents no designated value; default `UNIQUE` does not treat NULL values as equal to reject duplicates. Consequently, multiple employees can **remain unassigned**, while each specific locker ID cannot be assigned to two people.

**Question 2: Should `UNIQUE NULLS NOT DISTINCT` be used?**

PostgreSQL 15 and newer support the `NULLS NOT DISTINCT` option to treat NULLs as not distinct during uniqueness checks. If applied to `locker_id`, having **more than one unassigned employee** could be rejected, contradicting normal requirements. Therefore, **do not use that option just to "tighten" a 1–1 relationship**.

Other DBMSs may behave differently with `UNIQUE` and `NULL`; always verify the DBMS and version in use.

### 6.3. What If the FK Is Placed on the `lockers` Table?

You could choose:

```sql
CREATE TABLE demo_lockers_assignment (
    locker_id BIGINT PRIMARY KEY REFERENCES lockers(locker_id),
    assigned_employee_id BIGINT UNIQUE
                         REFERENCES employees(employee_id)
);
```

With this approach, every locker has a row in the table; a locker may be unassigned, and an employee can be assigned to at most one locker. That is still an optional 1–1 in multiplicity.

**Choose which side holds the FK based on lifecycle, optionality, and access patterns**—do not place FKs on both tables just because the diagram has two arrows. Two opposing FKs easily create circular dependencies that are hard to insert/delete and prone to inconsistency unless carefully constrained.

## 7. "At Most One" Is Different from "Mandatory Exactly One"

This is the most important trap when learning 1–1 mapping.

### 7.1. Shared PK Does Not Guarantee Every Learner Has a Profile

In the `learners`–`learner_profiles` example, learner Bình without a profile is still valid. Why?

- The PK and FK in `learner_profiles` only check **existing profile rows**.
- There is no constraint forcing **each learner row** to have a row in the profiles table.

In other words:

\[
\text{Shared PK + FK} \Rightarrow \text{each profile has exactly one learner, each learner has at most one profile.}
\]

It does **not** automatically imply that every learner has at least one profile.

### 7.2. UNIQUE NOT NULL FK Also Does Not Force the Parent Side to Have a Child

In `completion_certificates`:

- `NOT NULL` ensures a certificate must reference an enrollment.
- The FK ensures that enrollment exists.
- `UNIQUE(enrollment_id)` ensures each enrollment has at most one certificate.

However, an enrollment **not yet eligible for a certificate** can still exist. Having no certificate is not an FK error.

### 7.3. What If the Business Requires Exactly One on **Both Sides**?

Example:

> Every account must have exactly one configuration set; each configuration set belongs to exactly one account. A missing-configuration state must never appear after a transaction completes.

Design options:

1. **Merge into one table** if configuration consists only of attributes needing no separate lifecycle or privileges. When every account must always have values, use `NOT NULL` and valid defaults inside the accounts table itself; this is usually the simplest approach.
2. **Create both in one transaction:** insert both account and configuration; if one step fails, `ROLLBACK`. This handles normal creation flows but **does not stop** another actor from later inserting a lone account or deleting the configuration separately if permitted.
3. **Place stricter DBMS-level rules** when two tables and two-way enforcement are genuinely needed, such as a design with circular FKs and appropriate deferred checks, or custom-designed constraint triggers; this solution is complex and must account for write/delete order, concurrency, and DBMS support.
4. **Distinguish incomplete creation states** from active states: allow a profile not to exist while an account is `DRAFT`, but forbid transitioning to `ACTIVE` without complete data using transaction logic/additional constraints.

**Never claim "`UNIQUE` + `NOT NULL` always guarantees mandatory two-way 1–1."** It only forces **the row on the FK-holding side** to have a target and not share that FK with another row.

## 8. Ownership, Lifecycle, and Data Deletion

1–1 relationships are often tied to **lifecycle dependence**, though 1–1 itself **does not mandate** cascading deletes.

### 8.1. Actions When Deleting the Referenced Side

| Option | Effect When Deleting Parent Row | Business Notes |
| --- | --- | --- |
| `ON DELETE NO ACTION` | Prevents deletion if invalid references remain at check time | Often the default; can combine with deferred constraints per DBMS |
| `ON DELETE RESTRICT` | Rejects deletion of a parent row still referenced | Suitable when child data must be handled first |
| `ON DELETE CASCADE` | Automatically deletes referencing child rows | Suitable for secondary profiles that cannot exist independently |
| `ON DELETE SET NULL` | Sets child row FK to NULL | Only suitable if the link allows absence and the column is compatible |
| `ON DELETE SET DEFAULT` | Sets FK to default value | Default value must be valid under FK and other constraints |

Since `learner_profiles.learner_id` is a PK and **cannot be NULL**, `ON DELETE SET NULL` does not fit that design: deleting the parent would fail trying to set the child's PK to NULL.

Conversely, if using nullable `employees.locker_id`, `ON DELETE SET NULL` can fit when a locker is decommissioned and the employee returns to unassigned status. However, if the business needs assignment history, merely setting NULL loses who previously used which locker; add assignment history instead.

### 8.2. Soft Delete Affects UNIQUE

Many systems add `deleted_at` or `is_deleted` instead of physical deletion. Then ask:

- If a learner had a soft-deleted profile, can a **new active** profile be created?
- If a certificate was revoked, can a **replacement certificate** be issued?
- Can two records referencing the same object coexist if only one is active?

With a table-wide `UNIQUE(learner_id)` constraint, an old row even with `deleted_at` set still occupies the unique slot. That may be right if you want one profile for all time, or wrong if you want **at most one active profile**.

In PostgreSQL, a **unique partial index** can enforce conditional rules. Separate history models into their own structure, as analyzed next.

## 9. 1–1 at **One Point in Time** vs. 1–N History

An easily misunderstood requirement:

> "Each learner has only **one** active membership card."

This does not mean a learner only ever had **one card in their lifetime**. They can replace a card when lost, expired, or reissued. The real relationship is:

- **Across all history:** one learner has **many card issuances** (1–N).
- **At any single point in time:** each learner has **at most one active card**.

Do not put `UNIQUE(learner_id)` across the whole history table if old cards must be kept.

### 9.1. Card Issuance History Table

```sql
CREATE TABLE membership_cards (
    card_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    learner_id BIGINT NOT NULL REFERENCES learners(learner_id),
    card_code TEXT NOT NULL UNIQUE,
    issued_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    revoked_at TIMESTAMPTZ,
    CONSTRAINT card_time_order
        CHECK (revoked_at IS NULL OR revoked_at >= issued_at)
);
```

Each row is **one card issuance** with its own ID. Revoked cards have `revoked_at IS NOT NULL`; active cards under this example's simple convention have `revoked_at IS NULL`.

To prevent a learner from having two unrevoked cards:

```sql
CREATE UNIQUE INDEX ux_one_active_card_per_learner
    ON membership_cards(learner_id)
    WHERE revoked_at IS NULL;
```

The partial unique index guarantees **at most one row** satisfies `revoked_at IS NULL` per `learner_id`. Revoked rows fall outside the checked subset and can be preserved as history.

**Limitation:** `revoked_at IS NULL` is only the example's **status convention**, not yet computing expiration dates, locks from external systems, or complex overlapping validity intervals. If non-overlapping validity intervals must be guaranteed, you may need an interval model and appropriate DBMS constraints (such as an exclusion constraint in PostgreSQL) or additional transaction logic.

### 9.2. Why Is UNIQUE(learner_id, revoked_at) Insufficient?

In PostgreSQL especially, `UNIQUE(learner_id, revoked_at)` by default **allows multiple NULL values**, so **multiple unrevoked cards** can share `revoked_at = NULL` without violating the constraint. That is why a partial unique index with `WHERE revoked_at IS NULL` expresses the "one active card" rule much more clearly.

A **partial unique index** guarantees uniqueness within the filtered subset of rows; it **does not guarantee at least one** active row per learner. Furthermore, partial unique indexes generally cannot serve as normal FK target keys in place of a PK or unconditional `UNIQUE`.

### 9.3. Replacing a Card Without Invalid Business Gaps

When issuing a new card to replace an old one, you can:

1. Inside a transaction, revoke the old card.
2. Create the new card.
3. Commit when both operations succeed.

Consider isolation levels and locking when two concurrent card-replacement requests arrive; the unique index acts as a strong line of defense so two active cards cannot exist for the same learner under the index rule.

For systems requiring **no moment without a card** even within a transaction or between steps, controls and transitional states must be designed more tightly. "At most one" and "always one" are **two different requirements**.

## 10. Querying 1–1 Relationships: INNER JOIN, LEFT JOIN, and Counting

### 10.1. Showing Every Learner, Including Those Without Profiles

```sql
SELECT
    l.learner_id,
    l.full_name,
    l.email,
    p.preferred_language,
    p.bio
FROM learners AS l
LEFT JOIN learner_profiles AS p
  ON p.learner_id = l.learner_id
ORDER BY l.learner_id;
```

When only An has a profile:

| learner_id | full_name | email | preferred_language | bio |
| ---: | --- | --- | --- | --- |
| 1 | An | an@example.com | vi | Đang học SQL |
| 2 | Bình | binh@example.com | NULL | NULL |

`LEFT JOIN` preserves learner Bình even without a `learner_profiles` record. The right-side columns are `NULL` on **unmatched rows**; this differs from an existing profile that happens to have `bio IS NULL`.

If the application only wants learners **who have a profile**, use `INNER JOIN`:

```sql
SELECT l.learner_id, l.full_name, p.bio
FROM learners AS l
JOIN learner_profiles AS p
  ON p.learner_id = l.learner_id;
```

### 10.2. Counting Profiles: Avoiding the COUNT(*) Trap

```sql
SELECT
    COUNT(*) AS learner_count,
    COUNT(p.learner_id) AS learner_with_profile
FROM learners AS l
LEFT JOIN learner_profiles AS p
  ON p.learner_id = l.learner_id;
```

With the sample data before inserting Bình's profile, the result is **2 learners** and **1 with a profile**. `COUNT(*)` counts unmatched learner rows too; `COUNT(p.learner_id)` only counts when the profiles table actually has a record.

To find learners **without a profile**:

```sql
SELECT l.learner_id, l.full_name
FROM learners AS l
LEFT JOIN learner_profiles AS p
  ON p.learner_id = l.learner_id
WHERE p.learner_id IS NULL;
```

Using `p.learner_id IS NULL` is safe here because the primary key of `learner_profiles` cannot be NULL in a real record. Do not use `p.bio IS NULL` to infer a missing profile, since an existing profile may have a `NULL` bio.

### 10.3. Uniqueness Changes the Row Count of a JOIN

When `learner_profiles.learner_id` is a PK, each learner matches at most one profile. Thus:

- `LEFT JOIN` from `learners` to `learner_profiles` produces **exactly one row per learner** in this example.
- `INNER JOIN` produces at most one row per matched learner.
- If `UNIQUE` is omitted on the profile table, one learner could match multiple profiles, multiplying rows and inflating counts/sums.

**Key takeaway:** 1–1 constraints do not just serve write integrity; they also clarify **data grain** when writing SQL `JOIN`s and reports.

## 11. Writing Data, Preventing Duplicates, and Concurrent Access

### 11.1. Checking "No Profile Yet" in the Application Is Not Enough

Suppose two concurrent requests run:

1. `SELECT` to see if learner 1 already has a profile.
2. Both see "not yet."
3. Both `INSERT` a profile for learner 1.

If the DBMS **has no uniqueness constraint**, both may create profiles. This is a *check-then-insert race* bug.

With `learner_profiles.learner_id` as PK (or `UNIQUE` FK), the DBMS prevents both duplicate records from being accepted. The application must catch duplicate-key errors or apply an appropriate update strategy, rather than substituting a prior `SELECT` for constraints.

### 11.2. Upsert Fits When Business Allows Updating the Profile

PostgreSQL supports `INSERT ... ON CONFLICT`:

```sql
INSERT INTO learner_profiles (
    learner_id, preferred_language, timezone_name, bio
)
VALUES (1, 'en', 'Asia/Ho_Chi_Minh', 'Đang học nâng cao')
ON CONFLICT (learner_id) DO UPDATE
SET preferred_language = EXCLUDED.preferred_language,
    timezone_name = EXCLUDED.timezone_name,
    bio = EXCLUDED.bio;
```

This statement **inserts if missing**, or **updates the existing record** on a `learner_id` key conflict. It does not create a second profile.

**Caution:** upsert does not automatically check **whether the caller has permission to edit the profile** or whether new values are allowed to overwrite recently changed data. Authentication, authorization, and where needed, version/concurrency control are required. If the business operation must fail when a profile already exists, do not use upsert, as it hides the "second creation" error.

### 11.3. Creating Main and Secondary Records in the Same Transaction

If registration requires creating the learner and profile together:

```sql
BEGIN;

WITH new_learner AS (
    INSERT INTO learners(learner_id, full_name, email)
    VALUES (3, 'Chi', 'chi@example.com')
    RETURNING learner_id
)
INSERT INTO learner_profiles (
    learner_id, preferred_language, timezone_name
)
SELECT learner_id, 'vi', 'Asia/Ho_Chi_Minh'
FROM new_learner;

COMMIT;
```

The query uses `RETURNING` to pass the **newly inserted** ID into the profile insert, avoiding a separate guess query after writing. Here explicit ID `3` is used to continue after manually inserted IDs `1` and `2`; in real systems, let the DBMS generate IDs and use `RETURNING`, while properly managing sequences if explicit IDs are ever loaded into identity columns. If profile creation fails, the transaction must not partially commit. In PostgreSQL, if an error occurs inside a transaction, you must `ROLLBACK` or handle via savepoints per application policy.

As analyzed in Section 7, **having the application usually write both in one transaction** does not by itself create a mandatory two-way constraint for all future operations.

### 11.4. Updating a 1–1 Assignment Can Face Contention

For example, employee Lan currently has locker 10, and Minh wants to switch to locker 10. While the DBMS enforces `UNIQUE(locker_id)`, Minh cannot hold `locker_id = 10` at the same time Lan is still assigned to it.

The application must structure a workflow that **revokes the old assignment and then grants the new assignment** in an appropriate transaction. Under concurrent operations, check affected row counts, lock relevant rows when needed, and handle uniqueness conflicts. The uniqueness constraint preserves the invariant "no two employees assigned the same locker," while **a business-valid transfer workflow** is an additional responsibility.

## 12. UNIQUE, Composite Keys, and Uniqueness Scope

### 12.1. UNIQUE on a Single FK Differs from Composite UNIQUE

Consider the table:

```sql
CREATE TABLE demo_profiles_by_type (
    profile_id BIGINT PRIMARY KEY,
    learner_id BIGINT NOT NULL REFERENCES learners(learner_id),
    profile_type TEXT NOT NULL,
    UNIQUE (learner_id, profile_type)
);
```

`UNIQUE(learner_id, profile_type)` allows a learner to have:

- One `'PUBLIC'` profile.
- One `'PRIVATE'` profile.

But it forbids **two** `'PUBLIC'` profiles for the same learner.

This is a **one profile per type** rule, **not one profile overall**. If the requirement is "at most one profile per learner overall," you must use `UNIQUE(learner_id)`, or a shared PK on `learner_id`.

### 12.2. Candidate Keys and Business Keys Are Not Arbitrarily Interchangeable

A `completion_certificates` row may have:

- `certificate_id`: technical PK.
- `certificate_code`: published certificate code, requiring `UNIQUE`.
- `enrollment_id`: FK and `UNIQUE` to maintain a 1–1 relationship with enrollment.

The three keys have distinct meanings. `UNIQUE(certificate_code)` does not prove `enrollment_id` is unique. `PRIMARY KEY(certificate_id)` also does not prove an enrollment has only one certificate. Constraints must be placed on **the exact linking column**.

### 12.3. An Intermediate Table with Two UNIQUEs Can Describe Bidirectional 1–1

In some problems, designers need to manage **a pairing relationship** as its own record with an assignment date. For example, each employee has at most one active access card, and each card belongs to at most one employee.

You can start with a pairing table:

```sql
CREATE TABLE demo_pairing (
    pairing_id BIGINT PRIMARY KEY,
    employee_id BIGINT NOT NULL UNIQUE
                REFERENCES employees(employee_id),
    locker_id BIGINT NOT NULL UNIQUE
              REFERENCES lockers(locker_id),
    assigned_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

Here two **independent** `UNIQUE` constraints limit each employee and each locker to at most one pairing. A single `UNIQUE(employee_id, locker_id)` **is not equivalent**: it only forbids duplicating the exact same pair, still allowing one employee to pair with multiple lockers and one locker to pair with multiple employees.

**Consideration:** If assignment history across time must be retained, do not place `UNIQUE(employee_id)` and `UNIQUE(locker_id)` across **all historical records**; design a separate current relationship or conditional constraints.

## 13. Migration: Converting Legacy 1–N Data to 1–1

A legacy system has a `legacy_profiles` table:

```text
profile_id | learner_id | updated_at
-----------+------------+----------------------
11         | 1          | 2026-11-01 10:00:00
12         | 1          | 2026-11-02 11:00:00
13         | 2          | 2026-11-03 09:00:00
```

If new rules state each learner has **one profile**, you cannot simply add `UNIQUE(learner_id)` while two rows for `learner_id = 1` remain and expect the DBMS to know which row to keep.

### 13.1. Finding Duplicate Linking Values

```sql
SELECT learner_id, COUNT(*) AS profile_count
FROM legacy_profiles
WHERE learner_id IS NOT NULL
GROUP BY learner_id
HAVING COUNT(*) > 1
ORDER BY profile_count DESC, learner_id;
```

The result includes `learner_id = 1, profile_count = 2`. You must determine:

- Are the two rows genuinely unintended duplicates?
- Was one row deactivated, or are these two **valid versions**?
- Can the newest version be selected? Is the update timestamp trustworthy?
- Which other tables reference which `profile_id`? Do references need to be migrated?
- Does unmergeable data need to be kept in a history table?

**Do not arbitrarily delete duplicate rows with a single ad-hoc statement** before understanding business rules and references from other tables.

### 13.2. Finding Orphan FKs

If the legacy table did not have an FK:

```sql
SELECT p.profile_id, p.learner_id
FROM legacy_profiles AS p
LEFT JOIN learners AS l
  ON l.learner_id = p.learner_id
WHERE p.learner_id IS NOT NULL
  AND l.learner_id IS NULL;
```

The result shows profiles pointing to nonexistent learners. Handle them before adding an FK that validates all existing data.

**`learner_id IS NULL`** is another question: those records have no link; if the new business rule mandates the link, resolve them and add `NOT NULL`.

### 13.3. Adding Constraints After Cleaning Data

Example on a legacy table that has `learner_id` and has been cleaned:

```sql
ALTER TABLE legacy_profiles
    ALTER COLUMN learner_id SET NOT NULL;

ALTER TABLE legacy_profiles
    ADD CONSTRAINT uq_legacy_profiles_learner
    UNIQUE (learner_id);

ALTER TABLE legacy_profiles
    ADD CONSTRAINT fk_legacy_profiles_learner
    FOREIGN KEY (learner_id)
    REFERENCES learners(learner_id);
```

These statements are **migration examples**, not needed on the `learner_profiles` table that already uses a shared PK in Section 4. On large tables, adding `UNIQUE`/`NOT NULL`/FK can trigger scans, index builds, lock waits, and response-time impact. Plan rollout carefully, test, and consider PostgreSQL's `CONCURRENTLY` index creation or staged constraint validation where appropriate.

During migration, if write processes are still active, duplicate data **can reappear** between cleanup and constraint creation. Coordinate writes, deploy in sequence, and let the DBMS guard at the cutover point.

## 14. Indexes and Performance of One-to-One Relationships

1–1 constraints affect both **query performance** and **write cost**:

- `PRIMARY KEY` and `UNIQUE` in PostgreSQL are backed by corresponding unique indexes. When the FK is also the PK, looking up a profile by `learner_id` is usually efficient.
- An FK **does not automatically create an index on the referencing column on the child side** merely due to `REFERENCES`. However, if the FK column already has `UNIQUE` or PK, the uniqueness-enforcing index is already present.
- On writes, the DBMS must check duplicates and references; indexes consume space and update resources.
- On reads, 1–1 `JOIN`s do not multiply parent-side rows under the modeled relationship, making queries and reports more predictable.
- Additional indexes (e.g., on certificate `issued_at`) should be based on actual filters/sorts, not created just because every table "should have lots of indexes."

Example:

```sql
EXPLAIN
SELECT l.learner_id, l.full_name, p.bio
FROM learners AS l
LEFT JOIN learner_profiles AS p
  ON p.learner_id = l.learner_id
WHERE l.learner_id = 1;
```

`EXPLAIN` shows the estimated plan, and does not by itself prove the entire system is fast. On small tables, PostgreSQL may choose a sequential scan; that is not necessarily an error. Performance evaluation needs data at production-like scale and distribution, using `EXPLAIN ANALYZE` in an appropriate environment when permitted.

## 15. Common Mistakes When Mapping 1–1

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Declaring only `FOREIGN KEY`, without `UNIQUE` | One parent row can have many children | Shared PK or `UNIQUE` on the secondary FK |
| Declaring only `UNIQUE`, without FK | Link ID is unique but can point to a nonexistent object | Combine `UNIQUE` and `FOREIGN KEY` |
| Allowing FK `NULL` when every child must have a parent | Unlinked secondary records exist | Add `NOT NULL` or use the FK as PK |
| Believing `UNIQUE NOT NULL FK` forces every parent to have a child | Parents without secondary rows still exist | Merge tables or use a minimum-participation enforcement mechanism |
| Using `UNIQUE(a,b)` to limit each `a` or `b` to at most one | Still allows `a` or `b` individually to repeat | Place `UNIQUE(a)` and/or `UNIQUE(b)` per business rules |
| Using `UNIQUE(learner_id, revoked_at)` to forbid two `revoked_at NULL` rows | PostgreSQL can still accept multiple NULLs | Partial unique index on active rows |
| Choosing `ON DELETE CASCADE` for data with retention obligations | Loss of important records/history | Review lifecycle, retention, and deletion policies |
| Placing two opposing FKs without lifecycle design | Hard to insert/delete, possible cycles | Pick one side for the FK and define clear rules |
| Using `bio IS NULL` to infer no profile exists | An existing profile can have a NULL bio | Check right-side table PK `IS NULL` |
| Using `SELECT` to check nonexistence before `INSERT` | Two concurrent requests can create duplicates | DBMS-enforced uniqueness constraints |
| Placing `UNIQUE(learner_id)` when multiple historical versions are needed | Cannot store history or replace versions | Separate current from history, or use conditional uniqueness |
| Ignoring legacy data when adding `UNIQUE` | Migration fails or locks table for long periods | Detect duplicates, analyze, clean, and deploy in a controlled way |
| Splitting simple attributes into a 1–1 table without reason | Extra JOINs and complexity with no benefit | Merge into one table if separate lifecycle/privileges are unneeded |
| Assuming unique certificate code guarantees 1–1 with enrollment | One enrollment can still have multiple different certificate codes | `UNIQUE(enrollment_id)` alongside the separate code |
| Omitting whether it is "at most one" or "exactly one" | Schema fails to reflect minimum conditions | Explicitly note `0..1`/`1..1` in both directions |

## 16. Six-Step Process for 1–1 Design

When receiving requirements, follow this sequence:

**Step 1 — Identify the two objects and their identities.** Are A and B two entities with separate lifecycles, or is B just a group of A's attributes? Does B have an independent identifier that must be published?

**Step 2 — Write multiplicity in both directions.** For example: each A has `0..1` B; each B has `1..1` A. Do not stop at "A and B have a one-to-one relationship," as that lacks mandatory/optional details.

**Step 3 — Decide one table or two tables.** If all attributes travel together and B has no separate lifecycle/privileges, consider merging. If splitting, choose which side holds the FK based on lifecycle dependency and query patterns.

**Step 4 — Set constraints to guarantee at most one.** Shared PK if B uses A's identity; or `UNIQUE(FK)` if B has its own PK. Add `NOT NULL` for mandatory links on the FK side and `FOREIGN KEY` to avoid orphan references.

**Step 5 — Define delete, update, and versioning rules.** Do they delete together? Can multiple historical records exist with only one active? If yes, design a temporal model rather than forcing an inappropriate table-wide `UNIQUE`.

**Step 6 — Test counterexamples and concurrency.** Try adding a second B for the same A, adding a B pointing to a nonexistent A, adding an A without B, creating two Bs concurrently, deleting an A with B, and updating the active version. If results violate the rules, revise the DDL or add business mechanisms.

## 17. Practice Exercises

### Exercise 1 — Is an FK Alone Enough?

Given the schema:

```sql
CREATE TABLE people (
    person_id BIGINT PRIMARY KEY
);

CREATE TABLE passports (
    passport_id BIGINT PRIMARY KEY,
    person_id BIGINT NOT NULL REFERENCES people(person_id)
);
```

**Question:** Can a person have two passports in the table? If the exercise rule is "at most one passport per person," what must be added?

**Hint:** Yes, because `UNIQUE(person_id)` is missing. Add a uniqueness constraint on `passports.person_id`; keep the existing FK and `NOT NULL`. In real systems, multiple passports over time might need to be considered, though the exercise assumes one current record per person.

### Exercise 2 — Shared PK and Mandatory Participation

Given `learners` and `learner_profiles` where `learner_profiles.learner_id` is both PK and FK, with no other mechanisms.

**Question:** Can a learner exist without a profile? Can a profile point to a nonexistent learner? Can there be two profiles for the same learner?

**Hint:** A learner **can lack a profile**. A profile cannot point to a nonexistent learner. There cannot be two profiles with the same `learner_id`. This is the `0..1` case from learner to profile.

### Exercise 3 — NULL in UNIQUE

Table `employees` has `locker_id BIGINT UNIQUE REFERENCES lockers(locker_id)`, without `NOT NULL`. In standard PostgreSQL, can two employees both have `locker_id = NULL`?

**Hint:** Yes. Default `UNIQUE` allows multiple NULLs; they represent two unassigned employees. Two employees sharing **the same non-NULL locker ID** is forbidden.

### Exercise 4 — Is Composite UNIQUE Correct?

A developer uses `UNIQUE(learner_id, profile_type)` to express "each learner has only one profile." What is wrong?

**Hint:** That constraint only forbids duplicates **of the same profile type**, still allowing a learner to have both a `PUBLIC` and a `PRIVATE` profile. If truly only one profile overall is allowed, use `UNIQUE(learner_id)` or a shared PK.

### Exercise 5 — Re-issuable Certificates

A center wants to keep history of all **certificate re-issuances**, while the UI shows only **one current certificate** per enrollment.

**Requirement:** Choose multiplicity for history and for current state. Propose a storage approach.

**Hint:** History is 1–N; current is at most 1. Use a multi-row certificate issuance table with status/timestamps and a conditional unique constraint for the current record, or separate current records from the history table. Define effective timestamps and concurrency handling clearly.

### Exercise 6 — Finding Learners Without a Profile

With `learners` and `learner_profiles`, write SQL listing learners without a profile. Why is `p.bio IS NULL` insufficient?

**Hint:**

```sql
SELECT l.learner_id, l.full_name
FROM learners AS l
LEFT JOIN learner_profiles AS p
  ON p.learner_id = l.learner_id
WHERE p.learner_id IS NULL;
```

Because `bio` can be NULL even when a profile row exists; `learner_id` on the profile side is the PK and is non-NULL in real rows.

### Exercise 7 — Two Concurrent Creation Requests

Two concurrent requests try to create a profile for learner 1, both using `SELECT` and seeing "no profile yet" before inserting.

**Question:** Why is checking in the application insufficient? Which mechanism guarantees two profiles cannot both commit?

**Hint:** This is a check-then-insert race condition. A shared PK or `UNIQUE` on the FK enforced by the DBMS prevents both duplicate records from coexisting. The application must handle errors/idempotent paths appropriately.

### Exercise 8 — Mandatory Exactly One on Both Sides

A system wants every account to **have exactly one** configuration record and each configuration to belong to exactly one account. A developer uses `config.account_id UNIQUE NOT NULL REFERENCES accounts(account_id)`.

**Question:** Is every account guaranteed to have a configuration? Name two ways to complete this.

**Hint:** Not yet. The schema only guarantees **if a configuration exists**, it belongs to one account and no second configuration exists for that account. You can merge mandatory configuration into the accounts table, or use transactions creating both alongside stricter mechanisms preventing missing-configuration states across the full lifecycle.

### Exercise 9 — Locker Assignment and UNIQUE on Both Ends

A table `locker_assignments(employee_id, locker_id)` has FKs to `employees` and `lockers`, and only `UNIQUE(employee_id, locker_id)`.

**Question:** Does this guarantee each employee gets at most one locker and each locker gets at most one employee?

**Hint:** No. Pairs `(1,10)` and `(1,20)` are still distinct, as are `(1,10)` and `(2,10)`. For a table storing only current assignments, you need separate `UNIQUE(employee_id)` and `UNIQUE(locker_id)`, in addition to FKs and non-NULL rules if assignments require both entities.

## 18. Summary

Mapping a 1–1 relationship is not just drawing a line on an ER diagram. It is **turning a business rule into constraints that the DBMS can verify**.

Remember four principles:

1. **FKs ensure valid links**, but an FK alone **does not limit how many child rows** reference the same parent row.
2. **Shared PK** or **FK with `UNIQUE`** guarantees each parent row links to **at most one child row**; `NOT NULL` or PK ensures the child-side row does not lack a reference when required by business rules.
3. **"At most one" is not "mandatory exactly one."** To ensure every parent always has a child, additional design (or merging tables) is needed beyond `UNIQUE`.
4. **History can be 1–N even when current state is 1–1.** Do not force a table-wide `UNIQUE` onto valid historical issuances, assignments, or versions.

When designing a database, read multiplicity in **both directions**, check `NULL` behavior, define lifecycle/deletion rules, and test concurrent writes. This mindset connects directly to the core topics of **DATABASE_FUNDAMENTALS**: relational modeling, keys and integrity constraints, normalization, `JOIN` queries, transactions, indexes, and reliable data operations.
