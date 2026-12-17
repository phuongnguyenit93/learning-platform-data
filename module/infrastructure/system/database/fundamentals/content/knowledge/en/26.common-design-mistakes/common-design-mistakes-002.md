# Designing an Overly Wide Table or Splitting Tables Without Justification

When designing a database for a course management system, a `students` table might start with student ID, full name, and email. Over time, new requirements keep arriving: avatar, address, emergency contact details, notification preferences, payment profile, verification documents, support notes, and activity history. If every attribute is added to the same table, the table can become wide, hard to manage, and full of rarely used columns. Yet if every few columns are split into a separate table without a clear business or access reason, queries must perform more `JOIN`s and the application has to coordinate more operations.

**Table boundaries should reflect the domain model, data dependencies, and how the system uses the data.** A wide table is not automatically wrong; a multi-table design is not automatically good. Decisions should be based on entities, relationships, optionality, lifecycle, access permissions, data size, and observed query patterns.

This lesson belongs to the **Common Design Mistakes** chapter of the **DATABASE_FUNDAMENTALS** module. The content uses relational SQL and PostgreSQL examples for illustration. The objective is to recognize both extremes—cramming everything into an overly wide table and splitting tables arbitrarily without justification—and thereby choose a structure that balances correctness, maintainability, and performance.

After this lesson, you can:

- Recognize signs of an overly wide table and understand why column count alone is insufficient to draw conclusions.
- Distinguish splitting tables by entity/relationship, vertical partitioning, and horizontal partitioning.
- Use functional dependencies, keys, and relationship cardinality to define data boundaries.
- Evaluate optional columns, repeating attribute groups, large data, and sensitive data.
- Understand the costs of `JOIN`s, synchronized writes, indexes, and multi-table queries.
- Identify misuse of JSON, the EAV model, and over-normalization.
- Design appropriate core tables, profile tables, child tables, and junction tables.
- Make decisions based on actual queries and measurements rather than intuition.

## 1. Two Extremes in Table Design

### 1.1. Cramming Everything Into One Table

A single table might hold identity details, contact details, preferences, payment data, and rarely used attributes:

```sql
CREATE TABLE students (
    student_id BIGINT PRIMARY KEY,
    full_name VARCHAR(200) NOT NULL,
    email VARCHAR(320) NOT NULL,
    phone VARCHAR(30),
    birth_date DATE,
    street_address TEXT,
    city VARCHAR(100),
    emergency_contact_name VARCHAR(200),
    emergency_contact_phone VARCHAR(30),
    avatar_data BYTEA,
    notification_email BOOLEAN,
    notification_sms BOOLEAN,
    payment_provider VARCHAR(50),
    payment_customer_ref VARCHAR(200),
    identity_document_data BYTEA,
    support_notes TEXT,
    marketing_segment VARCHAR(100),
    legacy_code VARCHAR(100)
);
```

This table might be valid early on, but if it keeps growing without rules, issues can emerge:

- Many columns are used by only a small fraction of rows.
- Attribute groups belonging to different workflows and access permissions are mixed together.
- Large data increases read or update costs when queries do not need it.
- Changing one data group can trigger migrations, permission reviews, and testing across the entire table.
- One-to-many relationships may end up represented as repeating columns like `phone_1`, `phone_2`, `phone_3`.
- It becomes hard to determine the source of truth when multiple services update different subsets of columns.

This does not mean every table with many columns must be split. If the columns describe the same entity, are frequently accessed together, and share the same lifecycle, keeping them in one table can be simple and efficient.

### 1.2. Splitting Tables Arbitrarily

Another design splits tables by column count or out of a desire to keep tables "compact":

```sql
CREATE TABLE student_names (
    student_id BIGINT PRIMARY KEY,
    full_name VARCHAR(200) NOT NULL
);

CREATE TABLE student_emails (
    student_id BIGINT PRIMARY KEY,
    email VARCHAR(320) NOT NULL
);

CREATE TABLE student_phones (
    student_id BIGINT PRIMARY KEY,
    phone VARCHAR(30)
);

CREATE TABLE student_birthdays (
    student_id BIGINT PRIMARY KEY,
    birth_date DATE
);
```

If these attributes are always read together, every request may need to `JOIN` multiple tables. The application also has to perform multiple write operations and ensure they share a transaction when atomicity is required.

Splitting tables without business boundaries causes additional friction:

- A student may lack a corresponding row in an auxiliary table; queries must handle missing rows.
- Updating a name might require checking multiple flows and multiple tables.
- Foreign keys, permissions, and migrations multiply.
- Simple queries become verbose and error-prone.
- One-to-one tables may be nothing more than arbitrary slices of the same entity.

## 2. Is a Wide Table Actually a Problem?

There is no universal column-count threshold that defines an overly wide table. An 80-column table can be reasonable if those columns describe one stable entity and are commonly used together. A table with only 15 columns can still be poorly designed if it mixes multiple entities, multiple lifecycles, or attribute groups lacking proper dependency relationships.

Consider the following indicators:

| Indicator | Question to Ask |
| --- | --- |
| Many `NULL` columns in most rows | Do the columns truly belong to every record or are they an optional entity? |
| Multiple independent column groups | Do the groups have different lifecycles, ownership, or updaters? |
| Numbered repeating columns | Is this a one-to-many relationship forced into a single row? |
| Large, rarely read columns | Should large or infrequently accessed data be separated? |
| One table updated by many workflows | Are multiple aggregates or business boundaries mixed together? |
| Queries typically use only a small subset | Can this be improved with projections, indexes, or vertical partitioning? |
| Small changes impact many modules | Is the schema overly coupled? |
| Columns have different access permissions | Is splitting needed for access control and sensitive data? |

A single indicator is not enough to decide. For instance, optional columns do not necessarily need splitting; `NULL` can be the right representation for a genuinely optional attribute. Both semantics and usage patterns must be examined.

## 3. Starting from Entities and Functional Dependencies

A relational table usually describes one entity type or a meaningful business relationship. Each row represents an instance, the key identifies the row, and the attributes depend on the key according to data rules.

For example:

- `student_id` identifies a student.
- `course_id` identifies a course.
- `enrollment_id` identifies an enrollment.
- A student can have many enrollments.
- An enrollment belongs to one student and one course.

A **functional dependency** $X \rightarrow Y$ means that the value of $X$ uniquely determines the value of $Y$ in the relation under consideration.

If `student_id` determines `full_name` and `email`, we can write:

```text
student_id → full_name, email
```

If `enrollment_id` determines `student_id`, `course_id`, and `enrolled_at`:

```text
enrollment_id → student_id, course_id, enrolled_at
```

These dependencies help determine which attribute belongs to which entity. If `course_title` is placed in the `enrollment` table and `course_title` depends on `course_id` rather than directly on `enrollment_id`, the course name may be repeated across many enrollments. This signals that the model needs review.

### Questions to Ask Before Splitting

1. Which key determines this group of columns?
2. Do the columns describe the same object in the business domain?
3. Do they share the same lifecycle?
4. Are they created, updated, and deleted together?
5. Do they share the same permission and retention policies?
6. Do common queries typically need them together?

If the answers show that a group of columns has its own identity, lifecycle, or relationship, splitting the table is better justified.

## 4. Splitting by Entity vs. Vertical Partitioning

These two approaches can produce similar SQL schemas, yet their objectives differ.

### Splitting by Entity or Relationship

Split when the data represents a distinct object or relationship:

- `Student` and `Enrollment`.
- `Course` and `Lesson`.
- `Student` and `EmergencyContact`.
- `Student` and `PaymentMethod`.
- `Course` and `Instructor` via a junction table.

Each table has its own keys and business rules.

### Vertical Partitioning

Splits a subset of columns of the same entity into multiple tables, typically sharing the same primary key:

- The main table keeps frequently accessed attributes.
- The auxiliary table holds large, infrequently accessed, or sensitive data.
- Both tables link one-to-one via the same key.

Example:

```sql
CREATE TABLE students (
    student_id BIGINT PRIMARY KEY,
    full_name VARCHAR(200) NOT NULL,
    email VARCHAR(320) NOT NULL UNIQUE
);

CREATE TABLE student_private_profiles (
    student_id BIGINT PRIMARY KEY
        REFERENCES students(student_id),
    birth_date DATE,
    identity_document_ref VARCHAR(200),
    emergency_contact_name VARCHAR(200),
    emergency_contact_phone VARCHAR(30)
);
```

Vertical partitioning can help restrict permissions or avoid reading rarely used columns on main query paths. However, if every query needs both tables, the `JOIN` and management overhead may outweigh the benefits.

## 5. Horizontal Partitioning Is Not Column Splitting

**Horizontal partitioning** splits the rows of the same table into partitions based on a criterion such as time, region, or key value. All partitions keep the same column structure.

For example, an `audit_events` table can be partitioned by month:

```sql
CREATE TABLE audit_events (
    event_id BIGINT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB
) PARTITION BY RANGE (occurred_at);
```

This is row-level partitioning, not splitting a wide table into smaller tables by column groups.

Partitioning typically aims to manage large data volumes, query pruning, retention, and maintenance. It does not by itself fix an incorrect entity model or improper functional dependencies.

## 6. When Should Columns Stay in the Same Table?

Keeping columns in the same table is usually appropriate when:

- The columns describe the same entity.
- They are created and updated together.
- They share the same lifecycle and retention rules.
- Most business queries need them together.
- They share the same sensitivity level and access permissions.
- Splitting would create a one-to-one relationship with no clear benefit.
- Row size and performance still meet requirements.

Example `courses` table:

```sql
CREATE TABLE courses (
    course_id BIGINT PRIMARY KEY,
    course_code VARCHAR(30) NOT NULL UNIQUE,
    title VARCHAR(250) NOT NULL,
    description TEXT,
    duration_minutes INTEGER NOT NULL,
    is_published BOOLEAN NOT NULL DEFAULT FALSE
);
```

All the columns above describe a course. If the application usually displays code, title, description, and duration together, keeping them in one table is reasonable.

You should not split `course_code`, `title`, and `duration_minutes` into three separate tables just to reduce column count.

## 7. When Should You Split Into Separate Tables?

Splitting tables is justified when one or more of the following conditions hold:

### 7.1. It Is a Separate Entity

A student has multiple contact addresses. Each address may have its own type, verification status, and update timestamp. This is a one-to-many relationship, so use a child table:

```sql
CREATE TABLE student_contacts (
    contact_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_id BIGINT NOT NULL
        REFERENCES students(student_id),
    contact_type VARCHAR(30) NOT NULL,
    contact_value VARCHAR(320) NOT NULL,
    is_verified BOOLEAN NOT NULL DEFAULT FALSE
);
```

Do not add `phone_1`, `phone_2`, `phone_3` to the `students` table if the number of contacts can vary.

### 7.2. Data Has Its Own Lifecycle

A `payment_method` can be added, verified, disabled, or deleted independently of the student. It has its own identity and state, so it is not just a few columns on `student`.

### 7.3. Data Has Different Access Permissions

Identity information or sensitive data may require separate roles and auditing. Splitting tables helps grant object-level permissions more clearly, though join permissions, views, and other access paths must still be checked.

### 7.4. Data Is Large or Infrequently Accessed

Images, documents, or large payloads can be stored outside the database while keeping only the URI/object key, checksum, size, and metadata in the table. If still stored in the database, large column groups can be split off from frequently queried tables.

### 7.5. Attribute Group Has Its Own Rules

A column group may have distinct constraints, validation, and update workflows. Splitting helps express those boundaries through keys, constraints, and permissions.

However, "different application modules" does not automatically mean different tables. Boundaries should be based on data and transactions, not simply on source code folder organization.

## 8. One-to-One, One-to-Many, and Many-to-Many Relationships

Cardinality is a primary basis for deciding table structure.

### One-to-One (1:1)

Each row in A corresponds to at most one row in B. For example, a student has at most one verification profile.

```sql
CREATE TABLE student_verification (
    student_id BIGINT PRIMARY KEY
        REFERENCES students(student_id),
    verified_at TIMESTAMPTZ,
    verification_status VARCHAR(30) NOT NULL
);
```

Making the primary key also the foreign key guarantees each `student_id` appears at most once in the auxiliary table.

Use 1:1 when the data truly has a distinct lifecycle, permissions, or access pattern. If the auxiliary data is always present, very small, and always accessed with the main table, keeping them together may be preferable.

### One-to-Many (1:N)

A student has many contacts or many enrollments. Place the foreign key on the "many" side:

```sql
CREATE TABLE enrollments (
    enrollment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_id BIGINT NOT NULL REFERENCES students(student_id),
    course_id BIGINT NOT NULL REFERENCES courses(course_id),
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Do not use repeating columns to simulate this relationship.

### Many-to-Many (N:N)

A course has many instructors and an instructor can teach many courses. Use a junction table:

```sql
CREATE TABLE course_instructors (
    course_id BIGINT NOT NULL REFERENCES courses(course_id),
    instructor_id BIGINT NOT NULL REFERENCES instructors(instructor_id),
    assigned_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (course_id, instructor_id)
);
```

The junction table can hold attributes of the relationship itself, such as instructor role or assignment time.

## 9. Optional Columns and `NULL` Values

Many `NULL` columns can be a sign that a table mixes different data types, yet `NULL` by itself is not a design flaw.

For example, `birth_date` might genuinely be unknown or not required; this column still belongs to `student` if it describes the student and shares the same lifecycle.

Distinguish between:

- **Not applicable:** the attribute has no meaning for that record type.
- **Unknown:** the attribute has meaning, but its value is not yet known.
- **Not provided:** the user has not entered it.
- **Deleted or hidden:** data once existed but is no longer disclosed.
- **Sync error:** data should exist but has not been written yet.

If one column has multiple distinct `NULL` meanings, the application may need explicit statuses or a separate model rather than relying solely on `NULL`.

### When Should Optional Column Groups Be Split?

Suppose most students do not have corporate details, while a subset of corporate students need a tax code, company name, and representative. If these attributes only apply to corporate students, you can model a subtype:

```sql
CREATE TABLE student_business_profiles (
    student_id BIGINT PRIMARY KEY REFERENCES students(student_id),
    company_name VARCHAR(250) NOT NULL,
    tax_code VARCHAR(50) NOT NULL,
    representative_name VARCHAR(200)
);
```

A separate table expresses that only some students have a corporate profile. It also lets you enforce `NOT NULL` constraints for attributes required within that subtype.

## 10. Repeating Column Groups Signal a Relationship Needs Modeling

A design like:

```sql
CREATE TABLE students (
    student_id BIGINT PRIMARY KEY,
    phone_1 VARCHAR(30),
    phone_2 VARCHAR(30),
    phone_3 VARCHAR(30)
);
```

has limitations:

- Phone count is arbitrarily capped.
- Adding a fourth number requires changing both schema and application.
- Hard to search, verify, or flag individual numbers.
- Hard to store phone type, verification time, and status.
- Can create many `NULL` values.

A one-to-many relational design is clearer:

```sql
CREATE TABLE student_phones (
    phone_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_id BIGINT NOT NULL REFERENCES students(student_id),
    phone_number VARCHAR(30) NOT NULL,
    phone_type VARCHAR(20) NOT NULL,
    is_primary BOOLEAN NOT NULL DEFAULT FALSE,
    verified_at TIMESTAMPTZ
);
```

If only one primary number is allowed per student, you can use a partial unique index in PostgreSQL:

```sql
CREATE UNIQUE INDEX one_primary_phone_per_student
ON student_phones(student_id)
WHERE is_primary;
```

This is a data-level rule; do not rely solely on the UI to prevent two primary numbers.

## 11. Large Data and Infrequently Accessed Column Groups

A table might contain large attributes such as images, document contents, JSON payloads, or long notes. If most queries only need name and email, always loading large data is unnecessary.

Large content can be placed in object storage while the database stores only references:

```sql
CREATE TABLE student_documents (
    document_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_id BIGINT NOT NULL REFERENCES students(student_id),
    object_key TEXT NOT NULL,
    media_type VARCHAR(100) NOT NULL,
    byte_size BIGINT NOT NULL,
    checksum_sha256 CHAR(64) NOT NULL,
    uploaded_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Or if blobs must stay in the database, you can split out a table so basic profile queries do not retrieve blobs.

Benefits to weigh:

- Reduces data transferred for common queries.
- Allows separate permissions on sensitive content.
- Allows separate retention management.
- Reduces cache pressure for frequent queries.

Trade-offs:

- Requires an additional `JOIN` or another query.
- Consistency between metadata and object storage must be managed.
- Orphaned files or broken references must be handled.
- If most requests always need the blob, splitting may offer no benefit.

### PostgreSQL TOAST

PostgreSQL uses TOAST to store certain large values out-of-line from the main tuple when needed. Therefore, not every large `TEXT` or `BYTEA` column keeps the entire value directly inside the heap page. Still, queries can incur costs to read, decompress, transfer, and manage large values. Vertical partitioning is a modeling/access decision, not the only way to handle large data.

## 12. Functional Dependencies and Update Anomalies

A key reason to normalize is to avoid anomalies when inserting, updating, or deleting data.

For example, an enrollment table storing course information as well:

```sql
CREATE TABLE enrollment_flat (
    enrollment_id BIGINT PRIMARY KEY,
    student_id BIGINT NOT NULL,
    student_name VARCHAR(200) NOT NULL,
    course_id BIGINT NOT NULL,
    course_title VARCHAR(250) NOT NULL,
    enrolled_at TIMESTAMPTZ NOT NULL
);
```

If `course_id` determines `course_title`, the course title is repeated on every enrollment. When the course title changes, multiple rows must be updated. If one row is missed, the data becomes inconsistent.

Split into entities:

```sql
CREATE TABLE courses (
    course_id BIGINT PRIMARY KEY,
    course_title VARCHAR(250) NOT NULL
);

CREATE TABLE enrollments (
    enrollment_id BIGINT PRIMARY KEY,
    student_id BIGINT NOT NULL REFERENCES students(student_id),
    course_id BIGINT NOT NULL REFERENCES courses(course_id),
    enrolled_at TIMESTAMPTZ NOT NULL
);
```

The course title is stored in one place. Queries needing the title will `JOIN` by key.

### Split Tables to Resolve Dependencies, Not to Minimize Column Count

Normalization aims to represent data accurately and reduce harmful redundancy. The goal is not to make every table have only 2–3 columns.

## 13. Over-Normalization

A design can split into too many small tables without yielding corresponding benefits.

Examples:

- `student_first_name` and `student_last_name` in two separate tables.
- Every boolean attribute stored as a row in an attributes table.
- Every configuration value given its own table despite having no independent lifecycle or relationship.
- 1:1 tables created merely to reduce column count, then always joined in every query.

Consequences:

- More `JOIN`s.
- More foreign keys and constraints.
- Writing one entity may require multiple statements.
- More complex transactions.
- Harder to understand the model and debug.
- Higher migration and testing costs.
- Can make it harder for the optimizer to pick good plans when queries join many tables.

There is no maximum `JOIN` count that applies to every system. A query joining several well-designed tables can be fast and maintainable; a query with few joins can still be slow if indexes are missing or filtering is poor.

## 14. The EAV Model and When Not to Use It

**EAV (Entity-Attribute-Value)** stores attributes as rows rather than columns:

```sql
CREATE TABLE student_attributes (
    student_id BIGINT NOT NULL REFERENCES students(student_id),
    attribute_name VARCHAR(100) NOT NULL,
    attribute_value TEXT,
    PRIMARY KEY (student_id, attribute_name)
);
```

For example, a student might have `attribute_name` rows such as `preferred_language`, `shirt_size`, or `industry`.

This model is flexible when the attribute set genuinely varies by configuration or is user-defined. However, if used for core business data, it creates difficulties:

- Hard to enforce separate data types per attribute.
- Hard to apply `NOT NULL`, `CHECK`, and `FOREIGN KEY` per field.
- Querying multiple attributes requires self-joins or pivoting.
- Hard to search, sort, and aggregate according to data type.
- Renaming an attribute can affect historical data.
- Complex uniqueness constraints and inter-attribute dependencies.

If fields are stable and queried frequently, ordinary relational columns are usually clearer.

Limited EAV can be used for customizable metadata, but there should be an attribute definition registry, data types, validation, and appropriate indexes. Do not use EAV to dodge schema design.

## 15. JSON Is Not the Default Solution for Wide Tables

`JSON` or `JSONB` is useful for semi-structured data, extensible attributes, or payloads with varying schemas. However, dumping all optional columns into a single JSON column does not solve design issues by itself.

Example:

```sql
CREATE TABLE students (
    student_id BIGINT PRIMARY KEY,
    full_name VARCHAR(200) NOT NULL,
    email VARCHAR(320) NOT NULL,
    preferences JSONB NOT NULL DEFAULT '{}'::jsonb
);
```

This can be reasonable for UI preferences that are rarely queried relationally. However, if `course_id`, payment status, foreign keys, or data requiring critical constraints are stored inside JSON, the database cannot easily guarantee integrity the way relational columns do.

Use JSON when:

- The structure genuinely varies.
- The data is usually read/written as a single unit.
- There is no need to join individual attributes as independent entities.
- Schema validation exists at an appropriate layer.
- An indexing plan exists for required JSON queries.

Prefer relational columns when data needs foreign keys, `UNIQUE`, `CHECK`, filtering, `JOIN`, sorting, or frequent reporting.

## 16. Splitting Tables and Data Integrity

When splitting tables, keep business rules enforced with constraints rather than relying solely on application code.

### Primary Key and Foreign Key

```sql
CREATE TABLE student_profiles (
    student_id BIGINT PRIMARY KEY
        REFERENCES students(student_id)
        ON DELETE CASCADE,
    biography TEXT,
    preferred_language VARCHAR(20)
);
```

The primary key ensures each student has at most one profile. The foreign key ensures the profile references an existing student.

Consider `ON DELETE` behavior carefully:

- `CASCADE` deletes child data when the parent is deleted.
- `RESTRICT` / `NO ACTION` prevents deleting the parent while referencing data remains.
- `SET NULL` keeps child rows but clears the reference if the column allows `NULL`.

Do not choose `CASCADE` merely for convenience. Deleting a student could wipe out data required by audit or legal policies.

### Unique Constraints and `CHECK`

```sql
CREATE TABLE student_preferences (
    student_id BIGINT PRIMARY KEY REFERENCES students(student_id),
    preferred_language VARCHAR(10) NOT NULL,
    weekly_digest BOOLEAN NOT NULL DEFAULT TRUE,
    CHECK (preferred_language <> '')
);
```

Constraints should live close to the data they protect. Splitting tables does not mean dropping constraints that existed in the old model.

## 17. Transactions When Writing Across Multiple Tables

When a business operation updates multiple tables, determine whether they must succeed together.

Example creating a student and profile:

```sql
BEGIN;

INSERT INTO students (student_id, full_name, email)
VALUES (1001, 'Nguyen An', 'an@example.test');

INSERT INTO student_profiles (student_id, biography)
VALUES (1001, 'Learner profile');

COMMIT;
```

If the second statement fails, the application must roll back to avoid leaving a partial state if business rules require both records to exist together.

However, not all related data must sit inside a single end-to-end transaction. If a data group has an independent lifecycle, it can be created later through a separate workflow with incomplete state represented explicitly.

When splitting tables, determine:

- Which operations must be atomic?
- Can updates happen asynchronously?
- Is an outbox/event needed to synchronize other services?
- If one step fails, how are retries or compensation handled?
- Which invariants must be guaranteed immediately inside the database?

## 18. Are `JOIN`s Expensive?

`JOIN`s are not inherently bad. Relational DBMSs are built to combine data by keys. With proper indexes and reasonable cardinality, `JOIN`s can be very efficient.

Example:

```sql
SELECT
    s.student_id,
    s.full_name,
    p.preferred_language
FROM students AS s
LEFT JOIN student_preferences AS p
    ON p.student_id = s.student_id
WHERE s.student_id = 1001;
```

Evaluate:

- Row counts on each side.
- Whether the `JOIN` condition uses appropriate keys/indexes.
- Whether filters are selective.
- Whether too many columns or rows are returned.
- Whether the `JOIN` repeats across many hot queries.
- Whether the optimizer picks an appropriate nested loop, hash join, or merge join.

Do not split or merge tables just because you heard `JOIN`s are slow. Measure query plans and realistic workloads.

## 19. Query Projection Instead of `SELECT *`

A wide table makes `SELECT *` prone to fetching more data than needed.

Example:

```sql
SELECT *
FROM students
WHERE student_id = 1001;
```

This query may pull long notes, profile data, or blobs even when the screen only needs name and email.

Select only the required columns:

```sql
SELECT student_id, full_name, email
FROM students
WHERE student_id = 1001;
```

Explicit projection helps:

- Reduce network data transfer.
- Reduce decoding and data-type mapping overhead.
- Avoid accidentally loading sensitive data.
- Reduce coupling to newly added columns.
- Enable covering/index-only access when supported by the DBMS and query plan.

Still, projection is no substitute for proper schema design. If data has its own lifecycle or permissions, splitting tables may still be necessary.

## 20. Access Permissions and Sensitive Data

One table may mix public information with sensitive information:

- Public display name and avatar.
- Birth date, identity documents.
- Support notes.
- Emergency contact information.
- Payment customer references.

If every service needing a student's name has read access to the entire table, sensitive data may be exposed unnecessarily.

Splitting sensitive tables or using views/roles can narrow permission scope:

```sql
CREATE VIEW public_student_directory AS
SELECT student_id, full_name
FROM students;
```

The directory role is granted `SELECT` only on the view; services needing private profiles receive separate permissions per policy.

Splitting tables alone does not guarantee security. You must check owner privileges, view permissions, function permissions, role memberships, and other access paths. For row-level filtering, Row-Level Security or additional control layers may be needed.

## 21. Lifecycle and Change Frequency

Attributes may belong to the same entity yet change at different cadences.

For example:

- `full_name` changes rarely.
- `notification_preferences` changes frequently.
- `student_activity` updates continuously.
- `verification_documents` has its own verification and retention lifecycle.

If these groups are updated by different workflows, splitting tables can clarify ownership and prevent unrelated write streams from contending on the same row.

However, if splitting solely because one column updates frequently, check first:

- Is there actually significant row-lock contention?
- Are hot queries impacted?
- Does splitting make transactions more complex?
- Will duplicate values have to be kept in sync?
- Is there a simpler fix using indexes, batching, or query tuning?

A measurable reason beats an assumption.

## 22. Splitting Tables Can Increase Write Cost

Whereas previously a single `UPDATE` modified three columns in one row, after splitting into three tables the application may have to run three `UPDATE`s. When business rules require all to succeed together, they must share a transaction.

This can increase:

- Number of round trips between application and database.
- Number of constraint checks.
- Number of locks and deadlock opportunities.
- Transaction management overhead.
- Number of indexes to update.
- Complexity of error handling and retries.

Conversely, splitting independent column groups can reduce contention on the same row or reduce the amount of data read. Both the read path and write path must be measured rather than optimizing one-sidedly.

## 23. A Balanced Design for a Course System

The schema can be organized around the following entities and data groups:

```mermaid
erDiagram
    STUDENTS ||--o| STUDENT_PROFILES : has
    STUDENTS ||--o{ STUDENT_PHONES : has
    STUDENTS ||--o{ ENROLLMENTS : makes
    COURSES ||--o{ ENROLLMENTS : receives
    STUDENTS ||--o{ STUDENT_DOCUMENTS : uploads
    COURSES ||--o{ COURSE_INSTRUCTORS : assigned
    INSTRUCTORS ||--o{ COURSE_INSTRUCTORS : teaches
```

Each table serves a purpose:

| Table | Contents | Reason for Existence |
| --- | --- | --- |
| `students` | ID, name, email, basic status. | Core entity, frequently accessed. |
| `student_profiles` | Biography, preferred language. | Optional attribute group, may have separate lifecycle. |
| `student_phones` | Multiple contact numbers, type, verification. | One-to-many relationship. |
| `student_documents` | Metadata and document references. | Multiple documents, separate permissions/retention. |
| `courses` | Course code, title, and attributes. | Course entity. |
| `enrollments` | Student-course relationship and enrollment status. | Relationship with its own attributes. |
| `course_instructors` | Instructor assignments. | Many-to-many relationship that may carry its own attributes. |

Not every system needs these exact tables. If profiles are tiny, always read alongside `student`, and have no separate permission/lifecycle requirements, keeping them together may be sensible. The model is a starting point for discussion, not a rigid template.

## 24. Decision Process for Whether to Split a Table

Before creating a new table, answer in sequence:

1. **Identify meaning:** Do the columns describe the same entity or a different entity?
2. **Identify keys:** Which key do the attributes depend on?
3. **Identify cardinality:** One-to-one, one-to-many, or many-to-many?
4. **Examine optionality:** Are the columns genuinely not applicable to many rows, or just not yet populated?
5. **Examine lifecycle:** Is the data group created, updated, retained, or deleted independently?
6. **Examine permissions:** Does the data group have different access policies?
7. **Examine size:** Are there large or rarely accessed columns that should be separated?
8. **Examine queries:** Are the columns read together or on separate access paths?
9. **Measure performance:** Do `JOIN`s, row width, I/O, caching, or locks create real issues?
10. **Assess cost:** How many extra operations, constraints, indexes, and complexity does another table add?
11. **Choose design:** Keep together, split by entity, vertical partition, or horizontal partition.
12. **Verify integrity:** Do keys, FKs, `UNIQUE`, `CHECK`, and transactions enforce business rules?

### Quick Decision Table

| Scenario | Design Approach to Consider |
| --- | --- |
| Columns describe one entity and are usually read together | Keep in one table. |
| One object has multiple values of the same type | Create a one-to-many child table. |
| Two entity types have a many-to-many relationship | Create a junction table. |
| An optional column group has a separate lifecycle/permissions | Consider a 1:1 auxiliary table or subtype. |
| Large, rarely accessed columns | Consider external storage or vertical partitioning. |
| Data with varying structure and few relationships | Consider controlled JSON/metadata. |
| Only wanting to reduce column count with no other reason | Insufficient justification to split. |
| Only wanting to avoid `JOIN`s by duplicating data | Evaluate redundancy and update anomaly risks first. |

## 25. Testing and Evaluating After Changing the Model

After splitting or merging tables, test both correctness and operational cost.

### Data Testing

- Do entity counts match before and after?
- Are there orphaned rows due to missing FKs?
- Were records duplicated during conversion?
- Are `NULL`s interpreted accurately?
- Do default values and constraints preserve their meaning?
- Was any data truncated or did precision get lost?

### Query Testing

- Before/after query plans.
- Query latency by percentile.
- Rows scanned and rows returned.
- Number of `JOIN`s and join types.
- Buffer hits/reads, I/O, and bytes transferred.
- Are indexes used appropriately?

### Write and Operational Testing

- Did transaction duration increase?
- Are there new deadlocks or lock waits?
- Does the application handle errors across multiple statements?
- Can migrations and backfills be re-run safely?
- Are access permissions correct after splitting tables?
- Have reports, ETL pipelines, and background jobs been updated?

Do not conclude a design is better simply because the schema looks neater. Verify correctness and measure representative workloads.

## 26. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Putting every attribute into one table | Mixes entities, lifecycles, and permissions; many rarely used columns. | Identify entities, relationships, and access groups. |
| Treating a high column count as an inherent error | Unnecessary table splitting. | Evaluate semantics, queries, and measurements. |
| Splitting every few columns into a separate table | `JOIN`s and transactions increase with no benefit. | Split only along clear data boundaries. |
| Using `phone_1`, `phone_2`, `phone_3` | Caps quantity and complicates relational queries. | Create a one-to-many child table. |
| Storing course title in every enrollment | Redundancy and update anomalies. | Separate `Course` and `Enrollment` by functional dependency. |
| Creating 1:1 tables just to cut column count | Constant `JOIN`s and added complexity. | Keep together unless lifecycle, permission, or access justifies splitting. |
| Putting sensitive data in public tables | Hard to restrict permissions. | Split sensitive groups or use appropriate views/roles. |
| Using EAV for all attributes | Loses explicit data types and constraints. | Use relational columns for core data; limit EAV to suited metadata. |
| Putting everything into JSON | Hard to enforce FKs, `UNIQUE`, reporting, and typed queries. | Choose JSON for genuinely semi-structured data. |
| Splitting tables without FKs | Can create orphaned rows. | Use PK/FK and review delete behavior. |
| Splitting tables without transactions | Can leave partial state. | Define atomic boundaries and rollback behavior. |
| Duplicating data to avoid `JOIN`s | Data can drift out of sync. | Denormalize only intentionally with sync rules. |
| Choosing partitioning to fix a flawed model | Does not solve dependencies or entity boundaries. | Distinguish row-level partitioning from vertical partitioning. |
| Optimizing by intuition | Can slow down both reads and writes. | Use query plans, metrics, and representative workloads. |
| Failing to update reports/ETL after splitting | Legacy consumers fail or use incomplete data. | Inventory dependencies and migrate in phases. |

## 27. Self-Check Exercises

### Exercise 1 — Wide Table

A `students` table has 60 columns, all describing student information and frequently accessed together. Is it strictly necessary to split the table?

**Hint:** No. Column count is insufficient to conclude. Look at dependencies, lifecycles, permissions, and query patterns.

### Exercise 2 — One-to-One Table

Verification document details exist for only some students and only the moderation department is allowed access. Is there justification to split the table?

**Hint:** Yes. An optional, sensitive data group with distinct access permissions can be a valid reason for a 1:1 table.

### Exercise 3 — Repeating Columns

A table stores `phone_1`, `phone_2`, `phone_3`. Why is this a sign of poor modeling?

**Hint:** A student has a one-to-many relationship with phone numbers. A child table allows flexible counts and per-number types/statuses.

### Exercise 4 — Functional Dependency

In the `enrollments` table, `course_id` determines `course_title`. Why can storing `course_title` on every enrollment row cause update anomalies?

**Hint:** When the course title changes, many rows must be updated. If one row is missed, the same `course_id` ends up with different titles.

### Exercise 5 — `JOIN`

A `student_profile` table was split out, yet every query reading `student` joins `profile`. Should the decision be revisited?

**Hint:** Yes. If there is no benefit in lifecycle, permissions, size, or access patterns, keeping them together may be simpler. Measure the workload.

### Exercise 6 — `NULL`

An `emergency_contact_phone` column is `NULL` for 90% of students. Is that enough reason to split the table?

**Hint:** Not yet. It may be a valid optional attribute. Check whether there are multiple contacts, a separate lifecycle, or distinct permissions.

### Exercise 7 — EAV

Why should you avoid storing all business attributes in an `entity_attribute_value` table?

**Hint:** Hard to enforce data types, constraints, FKs, queries, and reporting. EAV is better suited for controlled customizable metadata.

### Exercise 8 — JSON

A `preferences` field holds UI options that vary by product and rarely need `JOIN`s. Could JSON be appropriate?

**Hint:** Possibly, if backed by appropriate validation and indexing. Business attributes needing FKs or critical constraints should stay as relational columns.

### Exercise 9 — Many-to-Many

An instructor teaches many courses and each course has many instructors. How should this be modeled?

**Hint:** Create a `course_instructors` junction table with two foreign keys and a composite primary key or surrogate key plus `UNIQUE`.

### Exercise 10 — Large Data

The `students` table contains large image blobs, while listing screens only need name and email. What options exist?

**Hint:** Store images in object storage and keep metadata/references; or split out a blob table keyed by student ID if storing in the database is required.

### Exercise 11 — Vertical and Horizontal Partitioning

Is moving a group of profile columns to another table horizontal partitioning?

**Hint:** No. That is vertical partitioning. Horizontal partitioning divides rows by key or value range.

### Exercise 12 — Transactions

An operation creates a student and a profile split across two tables. When is a single transaction needed?

**Hint:** When business rules require both records to exist together or fail together. If the profile can be created asynchronously, explicit statuses and compensation flows are needed.

### Exercise 13 — Access Permissions

Does splitting a sensitive data table automatically ensure only the moderation department can read it?

**Hint:** No. Proper permissions must be granted on tables, views, and roles, and indirect access paths must be audited.

### Exercise 14 — Performance Evaluation

After splitting tables, column count drops by half, yet p95 latency rises. What should be checked?

**Hint:** Query plans, `JOIN`s, indexes, number of round trips, transactions, locks, and data transfer volume. A slimmer schema does not automatically mean faster execution.

---

**Takeaway:** A table should reflect meaningful entities and data dependencies. Keeping attributes with shared lifecycles and common co-access in one table is a sound choice; split tables when there are separate entities/relationships, optional or sensitive data groups, large data, or independent access patterns. Avoid both extremes: stuffing everything into one table and splitting arbitrarily. Rely on keys, functional dependencies, cardinality, constraints, access permissions, and workload measurements to decide.
