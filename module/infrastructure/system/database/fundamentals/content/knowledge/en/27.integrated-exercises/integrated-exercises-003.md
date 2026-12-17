# Converting ER Models into Table Schemas, Keys, and Constraints

Relational database design starts from business requirements, not from creating tables on intuition. Designers must identify what objects need to be stored, their attributes, how those objects relate to one another, and the data rules that must always remain true. Only then should an Entity–Relationship (ER) model be translated into tables, keys, and constraints that the DBMS can enforce.

This practical exercise uses a university course registration system as a running example. Starting from a business description, learners will identify entities, keys, cardinality, and relationship optionality; convert 1–1, 1–N, and N–N relationships into relational schemas; choose primary keys, foreign keys, and unique keys; write DDL; and test both valid and invalid data. Examples use PostgreSQL, though ER design and relational mapping rules apply broadly across relational database management systems.

This lesson belongs to the **Integrated Exercises** chapter of **DATABASE_FUNDAMENTALS**. It combines data modeling, table structures, keys, integrity constraints, normalization, and SQL to help learners complete a deployable and testable design.

## 1. Problem Statement: Course Registration System

A university needs to manage students, instructors, courses, academic terms, course offerings, and student enrollments in those offerings.

Business requirements:

1. Each student has a unique student number, full name, email, and profile creation timestamp.
2. Each instructor has a unique instructor number, full name, and email.
3. Each course has a unique course code, course name, and credit count.
4. Each academic term has a unique term code, start date, and end date.
5. A course can be offered as multiple course sections across different terms.
6. Each course offering belongs to exactly one course, one academic term, and is assigned to one instructor.
7. Within the same course and term, multiple offerings (sections) may exist; a section number distinguishes them.
8. A student may enroll in many course offerings. A course offering may have many students.
9. A student may have at most one enrollment record per course offering. The record stores enrollment timestamp, status, and score if available.
10. Credit count must fall within a valid range; offering capacity must be greater than 0; scores, if present, must fall within the defined grading scale.
11. Students, courses, academic terms, instructors, or course offerings must not be deleted when deletion would erase required enrollment history.

This is a business description. It does not directly prescribe how many tables to create. The design task is to establish a data model that accurately reflects these rules, avoids redundant storage, and protects data under concurrent user operations.

## 2. Step 1 — Identifying Entities and Attributes

An **entity** is an object or concept about which the system needs to store dedicated information. From the requirements above, we identify six core entities:

| Entity | Meaning | Sample Attributes |
| --- | --- | --- |
| `Student` | Student | `student_no`, `full_name`, `email`, `created_at` |
| `Instructor` | Instructor | `instructor_no`, `full_name`, `email` |
| `Course` | Course | `course_code`, `course_name`, `credits` |
| `AcademicTerm` | Academic term | `term_code`, `starts_on`, `ends_on` |
| `CourseOffering` | Course section offered in a term | `course`, `term`, `instructor`, `section_no`, `capacity` |
| `Enrollment` | A student's registration in a course offering | `student`, `offering`, `enrolled_at`, `status`, `score` |

### 2.1. Distinguishing `Course` and `CourseOffering`

A course is a curriculum concept, such as "Database Fundamentals." A course offering is a specific instance of that course opened in a specific academic term, with its own instructor, section number, and capacity.

If `Course` and `CourseOffering` were merged into a single table, the course name and credits would repeat across every term and section. When a course name changes, multiple rows would have to be updated, risking inconsistent data.

Separating the two entities achieves:

- `Course` stores stable course metadata.
- `CourseOffering` stores each individual class opening.
- Multiple offerings reference a single `Course`.
- A `CourseOffering` can change its instructor or capacity without altering the underlying `Course` details.

### 2.2. Attributes and Value Domains

Each attribute requires a data type, value domain, mandatory/optional status, and uniqueness rules.

| Attribute | Conceptual Type | Rules |
| --- | --- | --- |
| `student_no` | Business identifier | Mandatory, unique |
| `full_name` | String | Mandatory |
| `email` | String | Mandatory, unique per system policy |
| `credits` | Integer | Mandatory, between 1 and 10 in this example |
| `starts_on`, `ends_on` | Date | Mandatory, `starts_on` not after `ends_on` |
| `capacity` | Integer | Mandatory, greater than 0 |
| `score` | Decimal number | Optional; if present, between 0 and 10 |
| `status` | Value from a status set | Mandatory, restricted to defined values |

Not every attribute needs to start out as a column. If an attribute can hold multiple independent values, consider splitting it into a linked table. If an attribute is derived from other data, decide whether to persist it or calculate it on query.

## 3. Step 2 — Identifying Relationships, Cardinality, and Optionality

After identifying entities, determine what question each relationship answers and its minimum/maximum participation.

### 3.1. `Course` and `CourseOffering`: 1–N Relationship

A `Course` can be opened as many `CourseOffering`s. Each `CourseOffering` belongs to exactly one `Course`.

- `Course` side: may have 0 to many offerings.
- `CourseOffering` side: must have exactly 1 course.

This is a one-to-many (1–N) relationship.

### 3.2. `AcademicTerm` and `CourseOffering`: 1–N Relationship

An academic term can have many course offerings. Each course offering belongs to exactly one academic term.

- `AcademicTerm` side: may have 0 to many `CourseOffering`s.
- `CourseOffering` side: must belong to exactly 1 `AcademicTerm`.

### 3.3. `Instructor` and `CourseOffering`: 1–N Relationship

An instructor can teach many course offerings. Per the problem requirements, each offering must be assigned exactly one instructor.

- `Instructor` side: may teach 0 to many `CourseOffering`s.
- `CourseOffering` side: must have exactly 1 `Instructor`.

If the business permits an offering without an assigned instructor yet, `instructor_id` can be nullable while awaiting assignment. In that case, document the status and transition rules clearly; never make a column nullable simply to make `INSERT` statements easier.

### 3.4. `Student` and `CourseOffering`: N–N Relationship

A student can enroll in many course offerings. A course offering can have many students.

This is a many-to-many (N–N) relationship. In a relational model, never store a list of `student_id` values inside a `CourseOffering` row, nor create repeating columns like `student_1`, `student_2`, `student_3`.

Instead, create an associative entity `Enrollment`:

- Each `Enrollment` references exactly one `Student`.
- Each `Enrollment` references exactly one `CourseOffering`.
- A `Student` may have many `Enrollment`s.
- A `CourseOffering` may have many `Enrollment`s.

`Enrollment` also carries its own attributes such as enrollment timestamp, status, and score. Therefore, it is an associative entity rather than just an attributeless junction table.

### 3.5. Problem ERD

The diagram below shows the core entities and relationships:

```mermaid
erDiagram
    STUDENT {
        bigint student_id PK
        varchar student_no UK
        varchar full_name
        varchar email UK
    }
    INSTRUCTOR {
        bigint instructor_id PK
        varchar instructor_no UK
        varchar full_name
        varchar email UK
    }
    COURSE {
        bigint course_id PK
        varchar course_code UK
        varchar course_name
        smallint credits
    }
    ACADEMIC_TERM {
        bigint term_id PK
        varchar term_code UK
        date starts_on
        date ends_on
    }
    COURSE_OFFERING {
        bigint offering_id PK
        bigint course_id FK
        bigint term_id FK
        bigint instructor_id FK
        varchar section_no
        integer capacity
    }
    ENROLLMENT {
        bigint offering_id PK,FK
        bigint student_id PK,FK
        timestamptz enrolled_at
        varchar status
        numeric score
    }

    COURSE ||--o{ COURSE_OFFERING : "opened as"
    ACADEMIC_TERM ||--o{ COURSE_OFFERING : "scheduled in"
    INSTRUCTOR ||--o{ COURSE_OFFERING : "assigned to"
    STUDENT ||--o{ ENROLLMENT : "enrolls in"
    COURSE_OFFERING ||--o{ ENROLLMENT : "receives"
```

The double-bar symbol represents exactly one; the circle with crow's foot represents zero or many. Read from both sides to avoid mistakes:

- Each `Enrollment` links to exactly one `Student`; a `Student` may have `0..N` `Enrollment`s.
- Each `Enrollment` links to exactly one `CourseOffering`; a `CourseOffering` may have `0..N` `Enrollment`s.

An ERD is a conceptual model. Before writing DDL, review optionality, keys, and rules that relationship lines alone cannot express.

## 4. Step 3 — Choosing Keys for Each Entity

A **key** is an attribute or set of attributes used to identify rows and establish relationships.

Concepts to distinguish:

- **Superkey:** A set of attributes that uniquely identifies a row; may contain redundant attributes.
- **Candidate key:** A minimal superkey from which no attribute can be removed while preserving uniqueness.
- **Primary key (PK):** The candidate key chosen as the main identifier.
- **Alternate key:** Any other candidate key not chosen as the PK.
- **Foreign key (FK):** An attribute or set of attributes referencing a key in another table.
- **Composite key:** A key made up of multiple attributes.

### 4.1. Natural Keys vs. Surrogate Keys

Certain business attributes can uniquely identify an entity:

- `student_no` identifies `Student`.
- `instructor_no` identifies `Instructor`.
- `course_code` identifies `Course`.
- `term_code` identifies `AcademicTerm`.

These are natural or business keys. They are meaningful to users, though they can occasionally change due to policy updates, system migrations, or data entry errors.

This exercise chooses auto-incrementing surrogate keys as PKs while preserving business codes via `UNIQUE` constraints:

| Table | Primary Key | Business Candidate Key |
| --- | --- | --- |
| `students` | `student_id` | `student_no` |
| `instructors` | `instructor_id` | `instructor_no` |
| `courses` | `course_id` | `course_code` |
| `academic_terms` | `term_id` | `term_code` |
| `course_offerings` | `offering_id` | `(course_id, term_id, section_no)` |
| `enrollments` | `(offering_id, student_id)` | Student – offering pair |

This keeps referenced keys short and stable while the database protects business codes with `UNIQUE`.

There is no rule saying every table must have an auto-incrementing ID. If a junction table derives its entire identity from its parent key pair and that pair is a natural identifier, a composite primary key can be more appropriate.

### 4.2. Primary Keys Must Be Stable

A good PK should:

- Have a value for every row.
- Be unique.
- Never change during the record's lifecycle if possible.
- Have a reasonable number of columns.
- Be convenient for FKs and joins.

Do not choose people's names, phone numbers, or street addresses as PKs when those values can change or are not guaranteed unique.

### 4.3. Why Does `Enrollment` Use a Composite Key?

A student may have only one enrollment record for a given course offering. Thus, the pair `(offering_id, student_id)` uniquely identifies an `Enrollment`.

The composite key both expresses the business rule and prevents duplicate registrations. If an auto-incrementing `enrollment_id` were used instead, `UNIQUE(offering_id, student_id)` would still be required; otherwise, the surrogate key alone wouldn't enforce the "one enrollment per student per section" rule.

If future business requirements allow storing multiple enrollment attempts or re-enrollment history for the same student–offering pair, you can switch to `enrollment_id` plus a conditional `UNIQUE` rule on active records. That is a model change, not merely a PK type swap.

## 5. Step 4 — Rules for Mapping ER to Relational Tables

Basic mapping rules:

### 5.1. Strong Entities Become Tables

Each strong entity normally becomes a table. Simple attributes become columns; the selected key becomes the PK.

Examples:

- `Student` → `students`
- `Course` → `courses`
- `Instructor` → `instructors`
- `AcademicTerm` → `academic_terms`

### 5.2. 1–N Relationships: Place FK on the N Side

For the `Course` 1–N `CourseOffering` relationship, place `course_id` as an FK in `course_offerings`.

Similarly:

- `term_id` in `course_offerings` references `academic_terms`.
- `instructor_id` in `course_offerings` references `instructors`.

Do not put an array of `offering_id`s inside `courses`. Relationships are represented via FKs on the many side.

### 5.3. 1–1 Relationships: FK with `UNIQUE`

For a one-to-one relationship, place the FK in one of the two tables and add `UNIQUE` so each parent row is referenced at most once.

For example, suppose each `Student` has at most one `StudentProfile`:

```sql
CREATE TABLE student_profiles (
    student_id BIGINT PRIMARY KEY
        REFERENCES students(student_id),
    date_of_birth DATE,
    address TEXT
);
```

Here, `student_id` is both PK and FK. Each profile belongs to exactly one student, and each student has at most one profile. However, this schema does not automatically force every student to have a profile. If the business requires every student to always have a profile, handle creating both rows in the same transaction or consider merging the attributes into `students`.

If `profile_id` is used as a separate PK, `UNIQUE(student_id)` is still required to maintain the maximum of one profile per student.

### 5.4. N–N Relationships: Create an Associative Table

The `Student` N–N `CourseOffering` relationship becomes the `enrollments` table with two FKs:

- `offering_id` → `course_offerings.offering_id`
- `student_id` → `students.student_id`

If there are no extra attributes, a junction table might contain only the two FKs and a composite PK. In this lesson, `Enrollment` also has `enrolled_at`, `status`, and `score`, so it should be treated as a full business entity.

### 5.5. Recursive Relationships

An entity can link to itself. For example, a course may require another course as a prerequisite. This is a `Course` N–N `Course` relationship and requires an associative table with two FKs both referencing `courses`.

The extension in Section 14 illustrates how to implement this.

### 5.6. Multivalued Attributes

If a student has multiple phone numbers, avoid creating columns `phone_1`, `phone_2`, `phone_3`. Create a `student_phones` table with one row per phone number and an FK to `students`.

If the attribute carries metadata—such as phone type, verification date, or primary indicator—those fields belong in `student_phones`.

## 6. Step 5 — Defining PK, FK, `UNIQUE`, `NOT NULL`, and `CHECK`

After mapping tables, assign appropriate constraints to each column.

### 6.1. Primary Key

Every table needs a PK to identify rows. A PK automatically guarantees uniqueness and `NOT NULL`.

### 6.2. Foreign Key

An FK ensures referenced values exist in the parent table, or are `NULL` if the FK column permits `NULL`.

In this problem:

- `course_offerings.course_id` must reference `courses`.
- `course_offerings.term_id` must reference `academic_terms`.
- `course_offerings.instructor_id` must reference `instructors`.
- `enrollments.offering_id` must reference `course_offerings`.
- `enrollments.student_id` must reference `students`.

### 6.3. `NOT NULL`

Use `NOT NULL` for data that is mandatory per business rules. For instance, student name, student number, and email cannot be missing in this model.

A `NOT NULL` FK means every child row must have a parent row. A nullable FK means a child row may exist before being attached to a parent row. Choose based on optionality in the ERD.

### 6.4. `UNIQUE`

`UNIQUE` protects candidate keys and non-duplication rules:

- `student_no` is unique.
- `instructor_no` is unique.
- `course_code` is unique.
- `term_code` is unique.
- `course + term + section_no` is unique.
- `student + offering` pair is unique in `enrollments`.

In PostgreSQL, `UNIQUE` by default allows multiple rows containing `NULL` in the constrained column. If an attribute must be both present and unique, combine `UNIQUE` with `NOT NULL`; never treat `UNIQUE` as a substitute for `NOT NULL`.

Do not rely solely on a `SELECT` check in the application for duplicates. Two concurrent requests can both pass the `SELECT` and then both `INSERT`. `UNIQUE` in the DBMS is the authoritative safeguard.

### 6.5. `CHECK`

`CHECK` enforces value domains or relationships among columns in the same row:

- `credits BETWEEN 1 AND 10`.
- `starts_on <= ends_on`.
- `capacity > 0`.
- `status` belongs to the valid set of statuses.
- `score` lies within the grading scale.

In PostgreSQL, `CHECK` only rejects rows when the expression evaluates to `FALSE`; if it evaluates to `NULL`/`UNKNOWN`, the row is accepted. For mandatory columns, pair `CHECK` with `NOT NULL`.

### 6.6. Rules That Cannot Rely on `CHECK` Alone

Some rules span multiple rows—for example, ensuring enrolled student count does not exceed section capacity. `CHECK` cannot safely aggregate across other `Enrollment` rows. That rule requires transactions, appropriate locking, or a different data model.

## 7. Step 6 — Creating the Complete SQL Schema

The DDL below implements the core model using PostgreSQL syntax.

### 7.1. `students` Table

```sql
CREATE TABLE students (
    student_id BIGINT GENERATED ALWAYS AS IDENTITY,
    student_no VARCHAR(20) NOT NULL,
    full_name  VARCHAR(150) NOT NULL,
    email      VARCHAR(254) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT pk_students PRIMARY KEY (student_id),
    CONSTRAINT uq_students_student_no UNIQUE (student_no),
    CONSTRAINT uq_students_email UNIQUE (email)
);
```

`student_id` is a surrogate key. `student_no` and `email` are business values that must be unique. `created_at` is populated automatically by the database if `INSERT` omits it.

Note: `UNIQUE(email)` in PostgreSQL compares strings according to the column's collation and data type comparison rules. If business rules require case-insensitive email uniqueness, normalize the value or use an appropriate type/index, such as `citext` or a unique index on `lower(email)`. Do not assume every system automatically treats `"A@example.edu"` and `"a@example.edu"` as identical.

### 7.2. `instructors` Table

```sql
CREATE TABLE instructors (
    instructor_id BIGINT GENERATED ALWAYS AS IDENTITY,
    instructor_no VARCHAR(20) NOT NULL,
    full_name     VARCHAR(150) NOT NULL,
    email         VARCHAR(254) NOT NULL,

    CONSTRAINT pk_instructors PRIMARY KEY (instructor_id),
    CONSTRAINT uq_instructors_no UNIQUE (instructor_no),
    CONSTRAINT uq_instructors_email UNIQUE (email)
);
```

### 7.3. `courses` Table

```sql
CREATE TABLE courses (
    course_id   BIGINT GENERATED ALWAYS AS IDENTITY,
    course_code VARCHAR(20) NOT NULL,
    course_name VARCHAR(200) NOT NULL,
    credits     SMALLINT NOT NULL,

    CONSTRAINT pk_courses PRIMARY KEY (course_id),
    CONSTRAINT uq_courses_code UNIQUE (course_code),
    CONSTRAINT ck_courses_credits CHECK (credits BETWEEN 1 AND 10)
);
```

Credits use `SMALLINT` because the value domain is small. `CHECK` enforces the business domain. `NOT NULL` prevents unknown values from slipping through SQL's three-valued logic.

### 7.4. `academic_terms` Table

```sql
CREATE TABLE academic_terms (
    term_id   BIGINT GENERATED ALWAYS AS IDENTITY,
    term_code VARCHAR(30) NOT NULL,
    starts_on DATE NOT NULL,
    ends_on   DATE NOT NULL,

    CONSTRAINT pk_academic_terms PRIMARY KEY (term_id),
    CONSTRAINT uq_academic_terms_code UNIQUE (term_code),
    CONSTRAINT ck_academic_terms_dates CHECK (starts_on <= ends_on)
);
```

`CHECK` compares two columns within the same row. Since both columns are `NOT NULL`, the expression can never evaluate to `UNKNOWN` due to a missing date.

### 7.5. `course_offerings` Table

```sql
CREATE TABLE course_offerings (
    offering_id   BIGINT GENERATED ALWAYS AS IDENTITY,
    course_id     BIGINT NOT NULL,
    term_id       BIGINT NOT NULL,
    instructor_id BIGINT NOT NULL,
    section_no    VARCHAR(10) NOT NULL,
    capacity      INTEGER NOT NULL,
    room          VARCHAR(50),

    CONSTRAINT pk_course_offerings PRIMARY KEY (offering_id),

    CONSTRAINT fk_offerings_course
        FOREIGN KEY (course_id)
        REFERENCES courses(course_id)
        ON DELETE RESTRICT,

    CONSTRAINT fk_offerings_term
        FOREIGN KEY (term_id)
        REFERENCES academic_terms(term_id)
        ON DELETE RESTRICT,

    CONSTRAINT fk_offerings_instructor
        FOREIGN KEY (instructor_id)
        REFERENCES instructors(instructor_id)
        ON DELETE RESTRICT,

    CONSTRAINT uq_offering_course_term_section
        UNIQUE (course_id, term_id, section_no),

    CONSTRAINT ck_offerings_capacity CHECK (capacity > 0)
);
```

All FKs are `NOT NULL` because requirements state each course offering must have exactly one course, one term, and one instructor. `room` permits `NULL` if room assignment is pending or not applicable for online sections.

The composite `UNIQUE` prevents opening two sections with the same course, term, and section number. There is no need to create three separate constraints; uniqueness applies to the combination.

### 7.6. `enrollments` Table

```sql
CREATE TABLE enrollments (
    offering_id BIGINT NOT NULL,
    student_id  BIGINT NOT NULL,
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status      VARCHAR(20) NOT NULL DEFAULT 'enrolled',
    score       NUMERIC(4, 2),

    CONSTRAINT pk_enrollments
        PRIMARY KEY (offering_id, student_id),

    CONSTRAINT fk_enrollments_offering
        FOREIGN KEY (offering_id)
        REFERENCES course_offerings(offering_id)
        ON DELETE RESTRICT,

    CONSTRAINT fk_enrollments_student
        FOREIGN KEY (student_id)
        REFERENCES students(student_id)
        ON DELETE RESTRICT,

    CONSTRAINT ck_enrollments_status
        CHECK (status IN ('enrolled', 'completed', 'cancelled')),

    CONSTRAINT ck_enrollments_score
        CHECK (score IS NULL OR score BETWEEN 0 AND 10)
);
```

The composite PK ensures a student has at most one enrollment row per course offering. The two FKs ensure the student and course offering exist. `score` allows `NULL` before grades are entered; when present, it must be between 0 and 10.

In this model, a cancelled enrollment is retained and no extra row is created for the same student–offering pair. If the student re-enrolls, the workflow can update the existing row's status after checking business rules. If tracking multiple independent registration attempts is needed, design the keys and history tables to match that requirement.

## 8. Step 7 — Adding Indexes for Access Paths

PKs and `UNIQUE` constraints are typically backed by indexes in the DBMS. However, PostgreSQL does not automatically create an index on the referencing column side of every foreign key.

The `enrollments` PK ordered as `(offering_id, student_id)` efficiently supports querying the roster of a course offering by `offering_id`. If you frequently look up all classes a specific student has enrolled in, consider an index starting with `student_id`:

```sql
CREATE INDEX ix_enrollments_student
ON enrollments (student_id);

CREATE INDEX ix_offerings_instructor
ON course_offerings (instructor_id);

CREATE INDEX ix_offerings_term
ON course_offerings (term_id);
```

An index is not an integrity constraint. It serves queries and incurs storage and `INSERT`/`UPDATE`/`DELETE` overhead. Create indexes based on actual workloads and query plans, not out of habit on every column.

## 9. Step 8 — Validating the Model with Sample Data

Suppose the system needs to create two students, one instructor, one course, one term, and one course offering.

### 9.1. Inserting Reference Data

```sql
INSERT INTO students (student_no, full_name, email)
VALUES
    ('SV001', 'Nguyen An', 'an@example.edu'),
    ('SV002', 'Tran Binh', 'binh@example.edu');

INSERT INTO instructors (instructor_no, full_name, email)
VALUES ('GV001', 'Le Minh', 'minh@example.edu');

INSERT INTO courses (course_code, course_name, credits)
VALUES ('DB101', 'Database Fundamentals', 3);

INSERT INTO academic_terms (term_code, starts_on, ends_on)
VALUES ('2026-FALL', DATE '2026-09-01', DATE '2026-12-31');
```

### 9.2. Opening a Course Offering via Key Lookup

```sql
INSERT INTO course_offerings (
    course_id, term_id, instructor_id, section_no, capacity, room
)
SELECT
    c.course_id,
    t.term_id,
    i.instructor_id,
    'A',
    30,
    'B201'
FROM courses c
CROSS JOIN academic_terms t
CROSS JOIN instructors i
WHERE c.course_code = 'DB101'
  AND t.term_code = '2026-FALL'
  AND i.instructor_no = 'GV001';
```

All business code columns have `UNIQUE` constraints, so each lookup condition returns at most one row. In real applications, you can use `INSERT ... RETURNING` or repositories to capture generated IDs rather than looking them up by code.

### 9.3. Enrolling Students in the Offering

```sql
INSERT INTO enrollments (offering_id, student_id, status)
SELECT o.offering_id, s.student_id, 'enrolled'
FROM course_offerings o
JOIN courses c ON c.course_id = o.course_id
JOIN academic_terms t ON t.term_id = o.term_id
CROSS JOIN students s
WHERE c.course_code = 'DB101'
  AND t.term_code = '2026-FALL'
  AND o.section_no = 'A'
  AND s.student_no IN ('SV001', 'SV002');
```

If this exact `INSERT` runs again, the composite PK prevents creating duplicate enrollments. The application must decide whether to use `ON CONFLICT` for idempotency or return an "already enrolled" message; never silently swallow all errors.

### 9.4. Querying the Class Roster and Students

```sql
SELECT
    c.course_code,
    c.course_name,
    t.term_code,
    o.section_no,
    s.student_no,
    s.full_name,
    e.status,
    e.score
FROM enrollments e
JOIN students s ON s.student_id = e.student_id
JOIN course_offerings o ON o.offering_id = e.offering_id
JOIN courses c ON c.course_id = o.course_id
JOIN academic_terms t ON t.term_id = o.term_id
WHERE c.course_code = 'DB101'
  AND t.term_code = '2026-FALL'
ORDER BY s.student_no;
```

The query demonstrates how FKs support joining tables without duplicating course names, student names, or term details inside `enrollments`.

## 10. Step 9 — Testing Constraint Violations

A design is only meaningful if the DBMS rejects violating data.

The following tests should run individually or inside test transactions that roll back. In PostgreSQL, after a SQL error inside a transaction, the transaction enters an aborted state until rolled back or rolled back to a savepoint.

### 10.1. Duplicate Student Number

```sql
INSERT INTO students (student_no, full_name, email)
VALUES ('SV001', 'Another Student', 'another@example.edu');
```

Expected result: rejected due to `uq_students_student_no`.

### 10.2. Duplicate Email

```sql
INSERT INTO students (student_no, full_name, email)
VALUES ('SV003', 'New Student', 'an@example.edu');
```

Expected result: rejected due to `uq_students_email`.

### 10.3. Out-of-Range Credits

```sql
INSERT INTO courses (course_code, course_name, credits)
VALUES ('DB999', 'Invalid Course', 0);
```

Expected result: rejected due to `ck_courses_credits`.

### 10.4. Invalid Term Dates

```sql
INSERT INTO academic_terms (term_code, starts_on, ends_on)
VALUES ('BAD-TERM', DATE '2026-12-31', DATE '2026-09-01');
```

Expected result: rejected due to `ck_academic_terms_dates`.

### 10.5. Offering Referencing Non-Existent Course

```sql
INSERT INTO course_offerings (
    course_id, term_id, instructor_id, section_no, capacity
)
SELECT 999999, t.term_id, i.instructor_id, 'X', 20
FROM academic_terms t
CROSS JOIN instructors i
WHERE t.term_code = '2026-FALL'
  AND i.instructor_no = 'GV001';
```

Expected result: rejected by the course FK, assuming ID 999999 does not exist.

### 10.6. Duplicate Student and Offering Enrollment

```sql
INSERT INTO enrollments (offering_id, student_id)
SELECT o.offering_id, s.student_id
FROM course_offerings o
JOIN courses c ON c.course_id = o.course_id
JOIN academic_terms t ON t.term_id = o.term_id
CROSS JOIN students s
WHERE c.course_code = 'DB101'
  AND t.term_code = '2026-FALL'
  AND o.section_no = 'A'
  AND s.student_no = 'SV001';
```

If this pair already exists, the expected result is that the composite PK rejects the duplicate row.

### 10.7. Out-of-Scale Score

```sql
UPDATE enrollments
SET score = 11
WHERE student_id = (
    SELECT student_id FROM students WHERE student_no = 'SV001'
);
```

Expected result: rejected due to the score `CHECK`. If the `UPDATE` matches multiple `Enrollment` rows for the student, every affected row must satisfy the constraint; a single violating row causes the statement to fail.

### 10.8. Deleting a Referenced Parent Row

```sql
DELETE FROM students
WHERE student_no = 'SV001';
```

Expected result: rejected by the FK because `Enrollment` rows still reference this student. To close a record, update a status or use an archiving workflow per data policy.

## 11. Step 10 — Enforcing Capacity Rules Under Concurrent Requests

The constraint `CHECK (capacity > 0)` only ensures capacity is positive. It does not ensure the number of enrolled students stays within `capacity`, because that rule requires counting multiple rows in `enrollments`.

One straightforward implementation is locking the course offering row in a transaction before counting and inserting the enrollment:

```sql
BEGIN;

-- Lock the course offering row so concurrent registrations for the same section serialize.
SELECT capacity
FROM course_offerings
WHERE offering_id = 100
FOR UPDATE;

-- After acquiring the lock, check the count of enrollments occupying seats.
SELECT COUNT(*)
FROM enrollments
WHERE offering_id = 100
  AND status = 'enrolled';

-- If enrolled count is less than capacity, INSERT Enrollment.
-- If already full, ROLLBACK and return a class-full message.

COMMIT;
```

This is an illustrative skeleton; the application must read `capacity` and `count`, compare them, and then decide whether to `INSERT` or `ROLLBACK` within the same transaction. Every write path creating enrollments for that offering must follow the same parent-row locking protocol. If a batch job or another service bypasses the lock, the capacity invariant can be broken.

If `SELECT ... FOR UPDATE` returns no row, `offering_id` does not exist and the transaction must abort. In a production system, the application must also handle `INSERT` errors—such as a student already being enrolled—by rolling back the transaction so partial changes are not held.

Another approach is storing an `enrolled_count` column and performing an atomic conditional update. That approach can be faster, but it introduces derived data that must remain synchronized; if updating the counter and `Enrollment` do not happen in the same transaction, the count can drift. Only add a counter once a concrete performance need is measured and a reconciliation plan is in place.

Key point: not every business rule is a simple constraint. Distinguish single-row constraints, uniqueness/referential constraints, and invariants that require transactions or locks.

## 12. Step 11 — Checking Normalization and Avoiding Redundant Data

A properly normalized relational schema minimizes anomalies during `INSERT`, `UPDATE`, and `DELETE`.

### 12.1. Do Not Store Multi-Valued Lists in One Column

Poor design:

```text
course_offerings(
    offering_id,
    course_code,
    student_ids = "SV001,SV002,SV003"
)
```

This storage style makes FK checks difficult, searching for a student slow, counting hard, and duplicate prevention fragile. Use the `enrollments` table with one row per student–offering pair.

### 12.2. Do Not Duplicate Course Info in Course Offerings

Do not store `course_name` and `credits` inside each `course_offering` if they are attributes of `Course`. When a course name changes, offering rows might not be updated uniformly.

`CourseOffering` holds only `course_id`. When displaying the course name, `JOIN` to `courses`.

### 12.3. Do Not Duplicate Student Info in Enrollments

Do not repeat `full_name`, `email`, or `student_no` inside every `Enrollment` when those belong to `Student`. This avoids update anomalies when a student changes their email or name.

### 12.4. Checking Against 1NF, 2NF, and 3NF

The first three normal forms verify whether table decomposition eliminates repeating structures and improper dependencies:

- **1NF:** Every cell contains a single value from its column's domain; do not store a list of students in one cell and do not create repeating column groups like `phone_1`, `phone_2`.
- **2NF:** The table is in 1NF and every non-key attribute is fully functionally dependent on the entire candidate key. In `Enrollment` with composite key `(offering_id, student_id)`, `status` and `score` describe that specific student–section registration; the student's name depends only on `student_id`, so it belongs in `students`.
- **3NF:** The table is in 2NF and no non-key attribute depends transitively on a key through another non-key attribute. `course_name` depends on `course_id`, not directly on `offering_id` as an attribute specific to the section; therefore, the course name lives in `courses`.

Normalization is a tool for analyzing data dependencies, not a mechanical dogma banning all duplication. Historical snapshots or derived data can be stored intentionally when supported by clear requirements and synchronization mechanisms.

### 12.5. Functional Dependencies in the Model

Key functional dependencies:

- `student_id → student_no, full_name, email, created_at`
- `course_id → course_code, course_name, credits`
- `offering_id → course_id, term_id, instructor_id, section_no, capacity`
- `(offering_id, student_id) → enrolled_at, status, score`

Attributes are placed in the table whose key determines them. In `Enrollment`, status and score depend on both student and offering, so they belong in the associative table.

### 12.6. When Is Storing Redundant Data Permitted?

Some systems store snapshots of course names or unit prices at transaction time to preserve history. Intentional duplication requires clear rules: at what point in time is the historical value captured, who writes it, and is it immutable afterward?

Do not confuse intentional historical snapshots with uncontrolled data copying.

## 13. Step 12 — Reviewing the Schema with a Verification Matrix

After writing DDL, verify each business requirement against its table and constraint.

| Requirement | Table/Column | Protection Mechanism |
| --- | --- | --- |
| Unique student number | `students.student_no` | `NOT NULL` + `UNIQUE` |
| Mandatory, non-duplicate student email | `students.email` | `NOT NULL` + `UNIQUE` |
| Course has unique code | `courses.course_code` | `NOT NULL` + `UNIQUE` |
| Credits within valid domain | `courses.credits` | `NOT NULL` + `CHECK` |
| Start date not after end date | `academic_terms` | `NOT NULL` + `CHECK` |
| Offering belongs to one course | `course_offerings.course_id` | `NOT NULL` + `FK` |
| Offering belongs to one term | `course_offerings.term_id` | `NOT NULL` + `FK` |
| Offering has one instructor | `course_offerings.instructor_id` | `NOT NULL` + `FK` |
| Unique section number per course/term | `course_offerings` | Composite `UNIQUE` |
| Student enrolls at most once per offering | `enrollments` | Composite `PK` |
| Enrollment references valid student and offering | `enrollments` | Two `FK`s |
| Status within permitted set | `enrollments.status` | `NOT NULL` + `CHECK` |
| Score, if present, within 0–10 | `enrollments.score` | `CHECK` |
| Cannot delete parent rows with enrollment history | `FK` | `ON DELETE RESTRICT` |
| Positive capacity | `course_offerings.capacity` | `NOT NULL` + `CHECK` |
| Enrolled count does not exceed capacity | Multiple `Enrollment` rows | Transaction/locking or synchronization mechanism |

If a requirement lacks a column or protection mechanism, revisit the ERD or DDL. If a constraint corresponds to no requirement, check whether it is a real rule or an unverified assumption added by the designer.

## 14. Extension — Course Prerequisites (Recursive N–N Relationship)

A course may require one or more prerequisite courses. A single course may also serve as a prerequisite for many other courses.

This is an N–N relationship between `Course` and `Course` itself. Create the `course_prerequisites` table:

```sql
CREATE TABLE course_prerequisites (
    course_id BIGINT NOT NULL,
    prerequisite_course_id BIGINT NOT NULL,

    CONSTRAINT pk_course_prerequisites
        PRIMARY KEY (course_id, prerequisite_course_id),

    CONSTRAINT fk_prereq_course
        FOREIGN KEY (course_id)
        REFERENCES courses(course_id)
        ON DELETE RESTRICT,

    CONSTRAINT fk_prereq_required_course
        FOREIGN KEY (prerequisite_course_id)
        REFERENCES courses(course_id)
        ON DELETE RESTRICT,

    CONSTRAINT ck_course_not_own_prerequisite
        CHECK (course_id <> prerequisite_course_id)
);
```

Both FKs reference `courses`, yet carry distinct meanings:

- `course_id` is the target course to be taken.
- `prerequisite_course_id` is the course that must be completed beforehand.

The composite PK prevents declaring the same prerequisite twice for a single course. `CHECK` prevents a course from being its own prerequisite.

However, this `CHECK` does not prevent multi-hop cycles, such as A requiring B, B requiring C, and C requiring A. Cycle detection requires graph traversal, such as recursive queries, paired with concurrency control so two concurrent transactions cannot insert two edges that together introduce a cycle.

## 15. Design Choices to Discuss

Not every design decision has a single answer. Designers must document business assumptions clearly.

### 15.1. Auto-Incrementing PK vs. Business Key?

- Auto-incrementing IDs are short, stable, and convenient for FKs.
- Business codes are human-readable but subject to change.
- Keeping both is often practical: surrogate ID as PK, business code protected by `UNIQUE`.

If a business code is guaranteed immutable and stable, using it as a PK can be considered. Evaluate the impact of code changes as well as index/FK size.

### 15.2. Composite Key vs. Surrogate Key for `Enrollment`?

- A composite PK directly expresses "one student, one section, once."
- `enrollment_id` makes referencing an enrollment record from external systems easier.
- If choosing `enrollment_id`, add `UNIQUE(offering_id, student_id)` to maintain the current rule.
- If multiple historical registration attempts are needed, add `attempt_no` or a proper history model rather than arbitrarily dropping the constraint.

### 15.3. Should `ON DELETE CASCADE` Be Used?

In academic systems, enrollment history often needs long-term retention. Therefore, the example uses `RESTRICT` to block deleting referenced parent rows.

`CASCADE` fits when child data truly depends on the parent lifecycle and deleting both together is permitted—for example, temporary scratch detail rows without historical value. Never use cascade just to bypass FK handling.

### 15.4. Should `score` Be Stored in `Enrollment`?

Final score depends on student and course offering, so it can live in `Enrollment`. If a class breaks grades down into midterms, finals, and assignments, separate `Assessment` and `AssessmentResult` tables can represent each grade component cleanly.

Do not create columns `score_1`, `score_2`, `score_3` when the number of grade components can vary. Model repeating structures as separate entities.

## 16. Independent Practice Exercises

Try completing the following tasks before reviewing the solutions:

1. Draw an ERD for the course registration system from the business description.
2. Specify cardinality and optionality at both ends of every relationship.
3. Choose PKs and candidate keys for the six core entities.
4. Explain why `Student`–`CourseOffering` requires an `Enrollment` table.
5. Write DDL for `students`, `courses`, `course_offerings`, and `enrollments`.
6. Add `UNIQUE` to prevent opening two sections with the same course, term, and section number.
7. Add `CHECK` constraints for `credits`, `capacity`, and `score`.
8. Attempt to `INSERT` an `Enrollment` referencing a non-existent `student_id`.
9. Attempt to `INSERT` a duplicate `(offering_id, student_id)` pair.
10. Explain how to prevent enrollments from exceeding capacity under two concurrent requests.
11. Design the prerequisite relationship and prevent a course from being its own prerequisite.
12. Propose how to preserve history when a student cancels and later re-enrolls.

## 17. Solutions and Explanations

### Exercise 1 — ERD

Six core entities: `Student`, `Instructor`, `Course`, `AcademicTerm`, `CourseOffering`, and `Enrollment`. 1–N relationships: `Course`–`CourseOffering`, `AcademicTerm`–`CourseOffering`, `Instructor`–`CourseOffering`. The `Student`–`CourseOffering` relationship is N–N and resolved via `Enrollment`.

### Exercise 2 — Cardinality and Optionality

- One `Course` may have `0..N` `CourseOffering`s; each `CourseOffering` has exactly 1 `Course`.
- One `AcademicTerm` may have `0..N` `CourseOffering`s; each `CourseOffering` belongs to exactly 1 `AcademicTerm`.
- One `Instructor` may teach `0..N` `CourseOffering`s; each `CourseOffering` has exactly 1 `Instructor` per problem assumptions.
- One `Student` may have `0..N` `Enrollment`s; each `Enrollment` has exactly 1 `Student`.
- One `CourseOffering` may have `0..N` `Enrollment`s; each `Enrollment` has exactly 1 `CourseOffering`.

### Exercise 3 — Keys

- `students`: PK `student_id`; candidate keys `student_no` and `email`.
- `instructors`: PK `instructor_id`; candidate keys `instructor_no` and `email`.
- `courses`: PK `course_id`; candidate key `course_code`.
- `academic_terms`: PK `term_id`; candidate key `term_code`.
- `course_offerings`: PK `offering_id`; candidate key `(course_id, term_id, section_no)`.
- `enrollments`: composite PK `(offering_id, student_id)`.

Candidate keys must be unique and minimal. Do not include unnecessary columns in composite keys.

### Exercise 4 — Why Is `Enrollment` Needed?

`Student` and `CourseOffering` have an N–N relationship. The `Enrollment` table turns this into two 1–N relationships while storing `enrolled_at`, `status`, and `score`. The composite PK prevents the same student from holding two records for one section under the current model.

### Exercise 5 — DDL

You may use the DDL from Section 7. Key items to verify: FKs on `CourseOffering` and `Enrollment` must be `NOT NULL` per mandatory rules; business codes need `UNIQUE`; value domains need `CHECK`.

### Exercise 6 — Composite `UNIQUE`

```sql
ALTER TABLE course_offerings
ADD CONSTRAINT uq_offering_course_term_section
UNIQUE (course_id, term_id, section_no);
```

If the constraint was already declared in `CREATE TABLE`, do not rerun this `ALTER`. This illustrates adding a constraint to an existing schema.

### Exercise 7 — `CHECK`

```sql
ALTER TABLE courses
ADD CONSTRAINT ck_courses_credits
CHECK (credits BETWEEN 1 AND 10);

ALTER TABLE course_offerings
ADD CONSTRAINT ck_offerings_capacity
CHECK (capacity > 0);

ALTER TABLE enrollments
ADD CONSTRAINT ck_enrollments_score
CHECK (score IS NULL OR score BETWEEN 0 AND 10);
```

If these constraints already exist from Section 7 DDL, omit adding them again.

### Exercise 8 — Violating FK

```sql
INSERT INTO enrollments (offering_id, student_id)
VALUES (100, 999999);
```

If `student_id` `999999` does not exist, the DBMS rejects it via FK. In PostgreSQL, this error typically carries SQLSTATE `23503` (foreign key violation).

### Exercise 9 — Duplicate Enrollment

Execute twice with the same `offering_id` and `student_id`. The second attempt is rejected by the composite PK. PostgreSQL typically returns SQLSTATE `23505` (unique violation).

### Exercise 10 — Enforcing Capacity

Use a transaction that locks the `course_offerings` row with `SELECT ... FOR UPDATE`, counts active `Enrollment` rows occupying seats, and inserts if capacity remains. Every write path must obey the same protocol. `SERIALIZABLE` or an atomic counter can also work if properly designed with retry handling.

### Exercise 11 — Prerequisites

Use `course_prerequisites` with two FKs referencing `courses`, a composite PK, and `CHECK (course_id <> prerequisite_course_id)`. Preventing multi-edge cycles requires graph traversal checks and concurrency control; a simple `CHECK` is insufficient.

### Exercise 12 — Enrollment History

If only one current record per student–offering pair is needed, keep the composite PK and transition `status` between `cancelled` and `enrolled` per workflow rules. If multiple independent attempts are needed, add `enrollment_id` and `attempt_no` or a history model; unique constraints must reflect the updated rule.

## 18. Verifying the Schema After Deployment

After running migrations, do not trust DDL files or ORM annotations blindly. Verify that constraints actually exist inside the database.

In PostgreSQL, inspect constraints on a table via the system catalog:

```sql
SELECT
    conname,
    contype,
    convalidated
FROM pg_constraint
WHERE conrelid = 'public.enrollments'::regclass
ORDER BY conname;
```

Common `contype` values: `p` is primary key, `u` is unique, `f` is foreign key, and `c` is check constraint. The schema name in this example is `public`; replace it with your actual schema.

Then run integration tests:

- Valid data inserts cleanly.
- Data violating PK/UNIQUE/FK/NOT NULL/CHECK is rejected.
- `DELETE` on referenced parent rows obeys `ON DELETE`.
- Two concurrent requests do not create duplicate enrollments.
- Failed transactions roll back cleanly.
- Business `JOIN` queries return expected results.
- Migrations run cleanly on both empty schemas and schemas with legacy data.

## 19. Common Mistakes When Converting ER to Tables

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Ignoring cardinality | FK placed on wrong side or missing junction table | Document 1–1, 1–N, N–N before writing DDL |
| Not defining optionality | Wrong nullability or missing `NOT NULL` | Determine minimum participation at each end |
| Storing a list of IDs in one column | Hard to join, enforce FKs, and prevent duplicates | Create a junction or child table |
| Putting `Course` data into `CourseOffering` | Repeated course names/credits and update anomalies | Separate entities and link via FK |
| Choosing email/name as PK | Keys can change, cascading FK updates | Use stable keys; keep business codes via `UNIQUE` |
| Using auto-incrementing IDs without business `UNIQUE` | Duplicate codes despite distinct PKs | Add candidate key constraints |
| Having an FK that accidentally permits `NULL` | Child rows lack parent rows | Add `NOT NULL` if the relationship is mandatory |
| Using `CHECK` instead of `FK` | Fails to ensure parent row exists | Declare a `FOREIGN KEY` |
| Thinking `CHECK` rejects all `NULL`s | `UNKNOWN` values still pass | Combine with `NOT NULL` |
| Checking duplicates in application code | Race conditions produce duplicate rows | Enforce `UNIQUE` in the DBMS |
| Using `CASCADE` arbitrarily | Loss of historical data | Choose delete behavior per business rules |
| Thinking `CHECK` can count other rows | Fails to protect multi-row invariants | Use transactions, locking, or dedicated designs |
| Creating too many indexes | Wastes storage and slows writes | Choose indexes based on workload |
| Checking only the ERD without testing DDL | Constraints may not be deployed properly | Run integration tests against the DBMS |

## 20. Design Completion Checklist

**Business Model**

- [ ] Requirements read and translated into an entity list.
- [ ] Every entity has clear attributes and value domains.
- [ ] 1–1, 1–N, and N–N relationships identified.
- [ ] Cardinality and optionality recorded on both sides.
- [ ] N–N relationships have associative entities/junction tables.
- [ ] Multivalued attributes are not stuffed as comma lists into one column.
- [ ] ERD accurately reflects business assumptions.

**Keys and Schema**

- [ ] Every table has a stable primary key.
- [ ] Business candidate keys are protected by `UNIQUE`.
- [ ] Composite keys accurately reflect identification rules where appropriate.
- [ ] FKs are placed on the many side of 1–N relationships.
- [ ] 1–1 relationships have `UNIQUE` on the FK or use the FK as PK.
- [ ] Mandatory FK columns are `NOT NULL`.
- [ ] Tables do not repeat attributes belonging to other entities without a snapshot rationale.
- [ ] Functional dependencies and normalization have been reviewed.

**Constraints and Testing**

- [ ] PK, FK, `UNIQUE`, `NOT NULL`, and `CHECK` match requirements.
- [ ] `ON DELETE`/`ON UPDATE` behaviors have been decided.
- [ ] `NULL` semantics are correctly understood per DBMS.
- [ ] Multi-row invariants have transaction/locking or appropriate mechanisms.
- [ ] Indexes are selected according to queries and workload.
- [ ] Valid and invalid data have been tested.
- [ ] Concurrency has been tested for rules prone to race conditions.
- [ ] Constraints have been verified in the catalog post-migration.
- [ ] Integration tests run against a real DBMS or compatible environment.

## 21. Summary

Converting ER models into table schemas is the process of turning business rules into data structures that can be stored, queried, and protected.

1. **Start from entities, attributes, and relationships.** Do not create tables before understanding cardinality and optionality.
2. **Map each relationship type properly.** 1–N relationships place FKs on the N side; N–N relationships need associative tables; 1–1 relationships normally need FKs with `UNIQUE`.
3. **Choose keys for stable identification.** PKs identify rows; `UNIQUE` protects candidate keys and non-duplication rules; FKs enforce relationships.
4. **Use `NOT NULL` and `CHECK` for value domains.** Remember that `CHECK` in PostgreSQL can accept `UNKNOWN`/`NULL`.
5. **Not every invariant is a simple constraint.** Capacity limits and other multi-row conditions require transactions, locking, or appropriate designs.
6. **Normalize to prevent duplication and anomalies.** Only persist duplicated values for controlled historical or performance reasons.
7. **Test the schema on the DBMS.** DDL, migrations, valid data, invalid data, and concurrent operations must all be verified.

When a design is complete, the ERD explains the business model, the relational schema expresses that model as tables and keys, and constraints enable the DBMS to protect data rules across every write path.
