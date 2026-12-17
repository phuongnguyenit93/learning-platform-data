# Mapping Entities and Attributes to Tables and Columns

A training center wants to manage **students**, **courses**, **class offerings**, and **enrollments**. During requirements analysis, we draw an entity–relationship (ER) model: each course has many class offerings, each student can enroll in many classes, and each class can accept many students. However, **how do we translate that model into tables, columns, keys, and constraints in a relational database?**

The answer is not simply "one table per noun." We must consider whether an attribute is single-valued or multivalued, which key identifies each entity, what multiplicity each relationship has, which values are allowed to be missing, and which information should be computed rather than stored redundantly.

This lesson belongs to the **Relational Design** chapter of **DATABASE_FUNDAMENTALS**. Translating an entity model into a relational schema bridges business analysis, table design, SQL, normalization, integrity constraints, transactions, and data querying.

After this lesson, you will be able to:

- Translate an **entity** into a table and a **single-valued attribute** into an appropriate column.
- Distinguish **simple**, **composite**, **multivalued**, **optional**, and **derived** attributes to choose the right storage structure.
- Translate **1–1**, **1–N**, **N–N**, recursive relationships, and weak entities into foreign keys or junction tables.
- Choose `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY`, `NOT NULL`, and `CHECK` based on business rules.
- Read a complete PostgreSQL example, run test queries, identify common mistakes, and build a design checklist.

## 1. From ERD to Relational Schema: What Are We Converting?

An **ER model** (Entity–Relationship) expresses **business objects**, **attributes**, and **relationships between them**. A **relational schema** represents data as structured tables, where each row describes a tuple of values, and keys and constraints keep data valid.

| ER Model Component | Common Implementation in a Relational Schema |
| --- | --- |
| Strong entity | A table with its own primary key. |
| Single-valued attribute | A column in the entity table. |
| Composite attribute | Component columns, if separate lookup/management is needed. |
| Multivalued attribute | A child table or junction table containing each value. |
| Derived attribute | Computed expression/query; sometimes a precomputed column with a synchronization mechanism. |
| 1–N relationship | Usually a foreign key on the N side. |
| 1–1 relationship | A unique foreign key or a primary key that is also a foreign key. |
| N–N relationship | A junction table containing foreign keys to the participating sides. |
| Relationship with its own attributes | A junction table carrying the relationship's attributes as well. |
| Weak entity | A table with an owner foreign key and a partial key identifying rows within the owner's scope. |

These are **common mapping rules**, not the "only formula." One ER model can be translated into multiple physical designs, depending on business rules, queries, and the DBMS.

**Distinguishing three levels of design:**

1. **Conceptual:** Students enroll in classes; classes are opened from courses.
2. **Logical:** `Students(student_id, full_name, ...)`, `ClassOfferings(offering_id, course_id, ...)`, and `Enrollments(student_id, offering_id, ...)` along with constraints.
3. **Physical:** `CREATE TABLE` syntax on PostgreSQL, `BIGINT`, `VARCHAR`, `TIMESTAMPTZ` types, indexes, and storage policies.

Do not let column type choices or DBMS function names obscure the questions of **what an entity represents** and **which data rules must always hold**.

## 2. Running Example: Class Enrollment Platform

Suppose we have agreed on the requirements for the learning version:

- A **student** has an internal ID, full name, email, date of birth, an optional address, and **multiple contact phone numbers**.
- A **course** describes the training content and has a code such as `SQL101`. A course can have **multiple class offerings** opened at different times.
- Each **class offering** belongs to exactly one course, is led by one instructor, has a start timestamp, and has a capacity greater than 0.
- Each **student** can enroll in many classes; each class can have many students.
- Each student–class pair in the **simple version** has at most **one enrollment record**; the record status can change to `cancelled`, but no second re-enrollment record is created.
- A student's email and a course's code are unique within the scope of this example database.
- The number of enrolled students in a class is a **derived** metric computed from enrollments by status.

These are **the assumed decisions for this lesson**, not mandatory rules for all training systems. If **multiple enrollments/cancellations/re-enrollments** must be preserved, the `Enrollments` design will need to change, as analyzed later.

### Sketching Business Relationships

```mermaid
erDiagram
    STUDENTS ||--o{ ENROLLMENTS : "enrolls"
    CLASS_OFFERINGS ||--o{ ENROLLMENTS : "receives"
    COURSES ||--o{ CLASS_OFFERINGS : "opens as"
    INSTRUCTORS ||--o{ CLASS_OFFERINGS : "teaches"
    STUDENTS ||--o{ STUDENT_PHONES : "has"

    STUDENTS {
        bigint student_id PK
        string full_name
        string email UK
        date birth_date
    }
    COURSES {
        bigint course_id PK
        string code UK
        string title
    }
    INSTRUCTORS {
        bigint instructor_id PK
        string full_name
    }
    CLASS_OFFERINGS {
        bigint offering_id PK
        bigint course_id FK
        bigint instructor_id FK
        int capacity
        datetime starts_at
    }
    ENROLLMENTS {
        bigint student_id PK,FK
        bigint offering_id PK,FK
        string status
        datetime enrolled_at
    }
    STUDENT_PHONES {
        bigint student_id PK,FK
        string phone_number PK
        string label
    }
```

The diagram shows **entities**, **relationships**, and several core attributes. Choosing SQL types, constraints, and how to store optional attributes is completed in the next steps.

## 3. Step One: Identify Which Entities Need Their Own Table

An **entity** is a business object or event that can be identified and managed over time. Signs that usually indicate a separate table is needed:

- The object has its own **identifier**: student `student_id`, course `course_id`.
- The object has a **lifecycle**: opening a class, enrolling, cancelling, or completing.
- The object is **referenced in many places**: an instructor is assigned to multiple classes.
- The object has **its own attributes or rules**: the capacity of each class offering, the status of an enrollment.
- The object needs independent **querying, auditing, or history tracking**.

With the example requirements, there are five core tables:

| Table | Each Row Represents | Why Not Merge Arbitrarily? |
| --- | --- | --- |
| `students` | An identified student. | A student can enroll in multiple classes; name and email should not be copied into every enrollment. |
| `courses` | A curriculum/course. | The `SQL101` content can be opened multiple times. |
| `instructors` | An instructor. | One person can lead multiple classes. |
| `class_offerings` | A specific class opening. | The March class and June class have different schedules, instructors, and capacities despite being the same course. |
| `enrollments` | An enrollment relationship between a student and a class offering. | It has a timestamp, status, and potentially lifecycle rules of the enrollment itself. |

Some "nouns" **do not automatically create tables**:

- **Remaining seats:** can be computed from `capacity` and the count of `active` enrollments.
- **Full name:** can be a single attribute; only split if the business needs separate components.
- **"Enroll" button:** is a UI action, not an entity.
- **Success notification:** is usually the result of an action, unless a notification delivery log must be stored.

The core question is: **what exact single thing does one row in the table represent?** If the answer is vague, the table structure will easily become vague as well.

## 4. Step Two: Convert Single-Valued Attributes into Columns

A **single-valued attribute** is an attribute for which an entity has at most **one value at a time** under the chosen business rules. For example, a student has `student_id`, `full_name`, and `birth_date`.

A starter table:

```sql
-- Illustrative PostgreSQL syntax.
CREATE TABLE students (
    student_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    birth_date DATE
);
```

Explanation:

- `student_id`: technical identifier; large integer type, serving as the primary key.
- `full_name`: required string; maximum length chosen based on product assumptions.
- `email`: required and unique string **according to the comparison rules of the DBMS in use**.
- `birth_date`: optional calendar date, not a UTC instant.

Columns should reflect **semantics**, not merely the type of characters entered:

| Attribute | Usually Appropriate Type | Why? |
| --- | --- | --- |
| Count/capacity | `INTEGER` or equivalent integer type | It is a countable quantity that needs a positive check. |
| Monetary price | `DECIMAL`/`NUMERIC` with appropriate precision | Avoids binary floating-point representation errors in monetary calculations. |
| Date of birth | `DATE` | It is a calendar date, requiring no time or time zone. |
| Enrollment creation timestamp | Timestamp type representing an instant | Needs comparison and event ordering. |
| Phone number | Character string | May contain `+` and leading zeros; no arithmetic is performed on it. |
| Class code or course code | Character string | Even if it contains digits, a code is an identifier, not a measurement. |
| Status | `VARCHAR` with `CHECK`, lookup table, or DBMS-specific enum | Needs to restrict the set of valid values. |

**There is no single uniform set of SQL types across all DBMSs.** You must check syntax, lengths, string comparison behavior, and application mapping according to the deployed DBMS.

## 5. Composite Attributes: Split into Components When Needed

A **composite attribute** can be divided into components with independent meaning. For example, an address consists of street address, ward/commune, city, and country.

If the application only stores a string for display, `address_text` may suffice. However, if you need to **filter students by city**, normalize addresses, or ship by region, a component structure is more useful:

```text
Student
└── Address
    ├── street_address
    ├── ward
    ├── city
    └── country_code
```

These columns can be included:

```sql
-- Illustration of columns added to the students definition.
street_address VARCHAR(200),
ward VARCHAR(100),
city VARCHAR(100),
country_code CHAR(2)
```

This is **a column definition snippet**, not a standalone runnable SQL statement. The complete `CREATE TABLE` schema in Section 12 includes these columns in the actual table.

Further questions to ask:

- Does a student have **one address**, or permanent, contact, and shipping addresses?
- Does the address need **history tracking** when changed?
- Can administrative boundary names change over time?
- Which standard should country codes follow?
- Is it mandatory to enter every component?

**If a student has multiple addresses**, splitting into multiple columns within the same row no longer works well. In that case, consider a child table `student_addresses`, where each row represents one address with an appropriate type and status.

## 6. Multivalued Attributes: Create a Child Table Instead of Stuffing Lists into a Cell

A student can provide **multiple phone numbers**. This is an example of a **multivalued attribute**.

An error-prone design:

```text
students
student_id | full_name | phone_numbers
1          | An        | "090..., 091..., +84..."
```

The `phone_numbers` column holds multiple values in one cell, making it difficult to identify individual numbers, normalize, search, or enforce uniqueness constraints.

If each student has a set of contact numbers, we can convert this into a **child table**:

```sql
CREATE TABLE student_phones (
    student_id BIGINT NOT NULL REFERENCES students(student_id),
    phone_number VARCHAR(25) NOT NULL,
    label VARCHAR(20),
    PRIMARY KEY (student_id, phone_number)
);
```

Example:

| student_id | phone_number | label |
| ---: | --- | --- |
| 1 | +84901234567 | mobile |
| 1 | +842838001234 | work |
| 2 | +84909999888 | mobile |

The key `(student_id, phone_number)` prevents a student from storing **the same number** twice; it does not forbid that number from appearing for another student. If the business requires **one phone number to belong to only one account system-wide**, another uniqueness rule is needed, along with handling households sharing a number.

### When Should a Child Row Have Its Own ID?

You can use:

- **Composite key `(student_id, phone_number)`:** suitable when a number appears only once in a student's list and the number is treated as part of the association's identity.
- **Dedicated `phone_id`:** suitable when a contact number record has a lifecycle, is referenced by other objects, or needs verification and number-change history management.

If multivalued data consists of **records with their own meaning** (date added, verification, priority, status), a separate table expresses this much better than trying to create `phone_1`, `phone_2`, `phone_3`. Do not fix the number of columns to an arbitrary limit not guaranteed by the business.

## 7. Derived Attributes: When Not to Store a Column?

A **derived attribute** can be calculated from other data, for example:

- `age` calculated from `birth_date` and a reference date.
- `active_enrollment_count` calculated as the count of enrollments with status `active`.
- `remaining_seats` calculated from `capacity - active_enrollment_count`.
- `order_total` can be calculated from line items, taxes, and discounts per rules.

If both `birth_date` and `age` are stored in the table, age will **become stale** over time without anyone modifying the data. For typical problems, storing the birth date and **computing age when needed** is safer.

Query to count active enrollments:

```sql
SELECT o.offering_id,
       o.capacity,
       COUNT(e.student_id) AS active_count,
       o.capacity - COUNT(e.student_id) AS remaining_seats
FROM class_offerings AS o
LEFT JOIN enrollments AS e
       ON e.offering_id = o.offering_id
      AND e.status = 'active'
GROUP BY o.offering_id, o.capacity
ORDER BY o.offering_id;
```

Placing `e.status = 'active'` inside `ON` preserves classes that have no enrollments yet. `COUNT(e.student_id)` returns 0 when there are no matching rows because `student_id` is non-`NULL` in real enrollment records.

**Important boundary:** this query is for **displaying seat counts**, and does not by itself prevent two people from concurrently taking the last seat. The "do not exceed capacity" rule requires an appropriate **transaction/concurrency control strategy**.

There are cases where precomputed data should be stored for performance, but then you must define the **source of truth**, atomic update mechanism, reconciliation, and recovery when drift occurs. "Derived" does not mean "must never be stored."

## 8. Step Three: Choose Primary Keys and Uniqueness Rules

A relational table should have a clear way to identify each row.

### 8.1. Candidate Keys, Primary Keys, and Business Keys

- **Candidate key:** a minimal set of attributes sufficient to distinguish each row according to business rules.
- **Primary key (`PRIMARY KEY`):** one candidate key chosen as the main identifier; PK columns cannot be `NULL`.
- **Alternate key:** a candidate key other than the PK, usually enforced with `UNIQUE` along with `NOT NULL` when needed.
- **Surrogate key:** an identifier such as `student_id` or `offering_id` generated for stable referencing.
- **Natural/business key:** an attribute such as `course.code` if the organization confirms that this code is unique.

Example `courses`:

```sql
CREATE TABLE courses (
    course_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code VARCHAR(30) NOT NULL UNIQUE,
    title VARCHAR(200) NOT NULL
);
```

`course_id` is used for relationships; `code` protects the business code. Changing a course code may not require changing `course_id` in referencing tables.

### 8.2. Uniqueness Scope Determines the Column Set

`UNIQUE(code)` means the code cannot duplicate across **the entire table**. If the platform serves multiple training centers and each center can use the same `SQL101` code, you may need:

```sql
UNIQUE (organization_id, code)
```

This constraint only forbids duplicating the **organization–code pair**, not the same code across different organizations. At the same time, you must protect FKs by tenant and access control, not just place `UNIQUE`.

### 8.3. Do Not Arbitrarily Use Name or Email as PK

Names can collide; emails can change and vary in letter casing; business codes can be reused. A stable PK helps avoid cascading updates across relationships.

However, a technical ID **does not eliminate** the need for business duplicate control. If two student records represent the same account but get two `student_id` values, the PK remains valid while data quality is wrong. Entity identification rules must be confirmed and enforced separately.

## 9. Step Four: Convert One-to-Many (1–N) Relationships into Foreign Keys

A `Course` can have **many `ClassOffering` records**, while each class offering belongs to **exactly one course**.

Typical mapping:

```text
courses (1)  ─────────  (0..N) class_offerings
course_id PK             course_id FK NOT NULL
```

**Place the foreign key on the N side:**

```sql
CREATE TABLE class_offerings (
    offering_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    course_id BIGINT NOT NULL REFERENCES courses(course_id),
    starts_at TIMESTAMPTZ NOT NULL,
    capacity INTEGER NOT NULL CHECK (capacity > 0)
);
```

In the full example, `class_offerings` also needs `instructor_id` and `status`; the SQL above only illustrates mapping **one 1–N relationship**, not creating this table twice.

With FK `course_id NOT NULL`:

- A class offering **must** have a course.
- Many class offerings are allowed to share the same `course_id`.
- A course **may have no classes yet**; placing an FK on the child table does not force a parent to have children.
- If the course does not exist, the DBMS rejects creating a class referencing it when FK enforcement is active.

**Do not put `UNIQUE(course_id)` on `class_offerings`** if a course can open multiple classes: that constraint would turn the relationship into at most one class per course.

### Optional Relationships

If a child record **is allowed to have no parent record** according to business rules, the FK may allow `NULL`. For example, a task not yet assigned to an employee. However, do not casually allow `NULL` if the requirement states "every class must belong to exactly one course."

**`NULL` and FK** are two separate concerns: the FK ensures the referenced parent exists **when a reference value is present**, while `NOT NULL` ensures **the relationship is mandatorily present**.

## 10. Step Five: Convert One-to-One (1–1) Relationships

For example, a student can have **at most one extended profile**, and each profile belongs to only one student.

There are two common approaches:

### 10.1. Foreign Key Is Also the Primary Key

```sql
CREATE TABLE student_profiles (
    student_id BIGINT PRIMARY KEY
        REFERENCES students(student_id),
    biography TEXT,
    preferred_language VARCHAR(10)
);
```

`student_id` is both PK and FK, so there cannot be two `student_profiles` with the same student ID. The relationship is:

```text
One students         → has 0 or 1 student_profiles
One student_profiles → belongs to exactly 1 students
```

**Nothing in the PK/FK above forces every student to have an extended profile.** Enforcing a **mandatory relationship on both sides** requires additional business mechanisms or appropriate constraints; it cannot be automatically inferred from saying "1–1 relationship."

### 10.2. Foreign Key with `UNIQUE`

A table with its own PK can still declare `student_id BIGINT NOT NULL UNIQUE REFERENCES students(student_id)`. This ensures at most one child row per student, though the child row's identity is separate from `student_id`.

Which approach to choose depends on lifecycle and referencing needs. Do not split into a 1–1 table just because "every group of columns needs its own table"; splitting may be reasonable when extended data is rarely used, has different access permissions, or has a different lifecycle.

## 11. Step Six: Convert Many-to-Many (N–N) Relationships into a Junction Table

A student can join many classes; a class can have many students. This is an **N–N** relationship:

```text
students (N)  <──── Enroll ────> (N) class_offerings
```

It cannot be fully represented by a single FK inside `students` or `class_offerings` while preserving multiplicity. The standard relational solution is a **junction table `enrollments`**.

```sql
CREATE TABLE enrollments (
    student_id BIGINT NOT NULL REFERENCES students(student_id),
    offering_id BIGINT NOT NULL
        REFERENCES class_offerings(offering_id),
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status VARCHAR(12) NOT NULL DEFAULT 'active',
    PRIMARY KEY (student_id, offering_id),
    CHECK (status IN ('active', 'cancelled'))
);
```

Each `enrollments` row represents **a student–class pair**, along with attributes of **the enrollment relationship itself**.

Example:

| student_id | offering_id | status |
| ---: | ---: | --- |
| 1 | 100 | active |
| 1 | 200 | active |
| 2 | 100 | cancelled |

- Student 1 takes two classes.
- Class 100 has two enrollment records, one active and one cancelled.
- The pair `(1, 100)` cannot be inserted twice due to the composite PK.

**The composite key defines a business rule:** each student–class pair has at most one enrollment record **over all time**. When cancelled, that row's status changes; a second `enrollments` row with the same pair cannot be created to store a re-enrollment.

### What If Multiple Enrollments in the Same Class Are Needed?

Choose another model, for example:

```sql
-- Alternative model, DO NOT run alongside the enrollments table above.
CREATE TABLE enrollment_attempts (
    enrollment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_id BIGINT NOT NULL REFERENCES students(student_id),
    offering_id BIGINT NOT NULL
        REFERENCES class_offerings(offering_id),
    status VARCHAR(12) NOT NULL
        CHECK (status IN ('active', 'cancelled')),
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- PostgreSQL: allows only one active record per student-offering pair.
CREATE UNIQUE INDEX uq_active_enrollment_attempt
ON enrollment_attempts (student_id, offering_id)
WHERE status = 'active';
```

This design keeps multiple historical cancellations while allowing only one `active` attempt at a time. `enrollment_attempts` is an **alternative approach** to the simple example; you do not need to use both models to store the same business flow.

This clearly demonstrates that **converting an N–N relationship into a junction table is not the end of design**. You must decide whether each junction row represents **current state** or **a historical event/participation attempt**.

## 12. Complete PostgreSQL Schema for the Student–Class Example

The `CREATE TABLE` examples in earlier sections only served to explain individual rules. Below is the **complete version to run in an empty database**, unifying the chosen entities and relationships for the simple model.

```sql
-- 1. Students: single-valued, composite, and optional attributes.
CREATE TABLE students (
    student_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    birth_date DATE,
    street_address VARCHAR(200),
    ward VARCHAR(100),
    city VARCHAR(100),
    country_code CHAR(2)
);

-- 2. Courses: business code + technical identifier.
CREATE TABLE courses (
    course_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code VARCHAR(30) NOT NULL UNIQUE,
    title VARCHAR(200) NOT NULL
);

-- 3. Instructors.
CREATE TABLE instructors (
    instructor_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL
);

-- 4. Each class offering references one course and one instructor.
CREATE TABLE class_offerings (
    offering_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    course_id BIGINT NOT NULL REFERENCES courses(course_id),
    instructor_id BIGINT NOT NULL
        REFERENCES instructors(instructor_id),
    starts_at TIMESTAMPTZ NOT NULL,
    capacity INTEGER NOT NULL CHECK (capacity > 0),
    status VARCHAR(12) NOT NULL DEFAULT 'draft'
        CHECK (status IN ('draft', 'open', 'closed'))
);

-- 5. Student-class relationship with its own attributes.
CREATE TABLE enrollments (
    student_id BIGINT NOT NULL REFERENCES students(student_id),
    offering_id BIGINT NOT NULL
        REFERENCES class_offerings(offering_id),
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status VARCHAR(12) NOT NULL DEFAULT 'active'
        CHECK (status IN ('active', 'cancelled')),
    PRIMARY KEY (student_id, offering_id)
);

-- 6. Multivalued attribute: multiple phone numbers per student.
CREATE TABLE student_phones (
    student_id BIGINT NOT NULL REFERENCES students(student_id),
    phone_number VARCHAR(25) NOT NULL,
    label VARCHAR(20),
    PRIMARY KEY (student_id, phone_number)
);
```

This schema protects:

1. No two students share the same `student_id`, no two courses share the same `course_id`, and no two classes share the same `offering_id`.
2. Student emails and course codes do not collide **according to the column's comparison rules**.
3. Each class offering must reference an existing course and instructor.
4. `capacity` must be greater than 0.
5. Each enrollment must belong to an existing student and class.
6. No two enrollment rows exist for the same `(student_id, offering_id)` pair.
7. Phone numbers are multiple rows in a child table, not a list stuffed into a single column.

**Not yet guaranteed by this DDL alone:** that a class only accepts enrollments when `status = 'open'`, that the `active` count does not exceed capacity, whether an email is valid under custom rules, or what policy governs cancellation and re-enrollment. Rules that span multiple rows or depend on changing states require additional business/transactional design.

### Foreign Keys When Deleting Records

In the DDL above, FKs do not specify `ON DELETE CASCADE`; default policy and exact check timing depend on the DBMS. In real deployment, you must decide:

- Should a student be deletable if they already have enrollment history?
- Should deleting a course also delete its class offerings and enrollments?
- Is **soft delete** or hiding content needed instead of physical deletion?
- Which data must be retained for retention, security, or audit requirements?

Do not choose `CASCADE` everywhere just so `DELETE` statements are less likely to be blocked. **Referential constraints also serve to protect meaningful history**.

## 13. Testing the Design with Concrete Data and Queries

After creating the tables, load a small dataset to verify the rules. Because PostgreSQL in the example auto-generates IDs, look up IDs via known business attributes rather than assuming IDs are always 1, 2, 3.

```sql
INSERT INTO students (full_name, email, city, country_code)
VALUES ('An', 'an@example.edu', 'Hà Nội', 'VN'),
       ('Bình', 'binh@example.edu', 'Đà Nẵng', 'VN');

INSERT INTO courses (code, title)
VALUES ('SQL101', 'SQL cơ bản');

INSERT INTO instructors (full_name)
VALUES ('Giảng viên Minh');
```

Create a class offering for course `SQL101`:

```sql
INSERT INTO class_offerings (
    course_id, instructor_id, starts_at, capacity, status
)
SELECT c.course_id,
       i.instructor_id,
       TIMESTAMPTZ '2026-04-10 09:00:00+07:00',
       25,
       'open'
FROM courses AS c
CROSS JOIN instructors AS i
WHERE c.code = 'SQL101'
  AND i.full_name = 'Giảng viên Minh';
```

In the illustrative dataset there is only **one instructor** with that name. In a real system, **person names are not necessarily unique**; you should select the instructor by a reliable key/identifier. When `INSERT ... SELECT` finds no matching source rows, it may insert zero rows, so the application should check the inserted row count.

Enroll student An in the created `SQL101` class:

```sql
INSERT INTO enrollments (student_id, offering_id)
SELECT s.student_id, o.offering_id
FROM students AS s
JOIN class_offerings AS o ON o.status = 'open'
JOIN courses AS c ON c.course_id = o.course_id
WHERE s.email = 'an@example.edu'
  AND c.code = 'SQL101';
```

**Practice note:** this query could insert multiple rows if course `SQL101` has **multiple open classes**. It only works as an illustration when we know there is exactly one matching class; in a real application, the student must pick a specific **`offering_id`**. Do not use a course code to infer a unique class offering.

A query joining the tables:

```sql
SELECT s.full_name AS student_name,
       c.code AS course_code,
       o.starts_at,
       e.status AS enrollment_status
FROM enrollments AS e
JOIN students AS s
    ON s.student_id = e.student_id
JOIN class_offerings AS o
    ON o.offering_id = e.offering_id
JOIN courses AS c
    ON c.course_id = o.course_id
ORDER BY o.starts_at, s.full_name;
```

The query reconstructs information that was **normalized across multiple tables**, without copying student names or course titles into every enrollment row.

### Three Important Constraint Tests

- **Duplicate primary key:** inserting the same `(student_id, offering_id)` again is rejected.
- **Nonexistent foreign key:** inserting an enrollment with a `student_id` not in `students` is rejected.
- **Invalid value domain:** creating a class with `capacity = 0` is rejected due to `CHECK (capacity > 0)`.

The DBMS enforces rules on applicable write operations. The application must catch errors and report them according to business logic; pre-checking with `SELECT` does not replace constraints under concurrent requests.

## 14. Weak Entities and Owner-Dependent Identifying Keys

A **weak entity** is partially identified through an owner entity. For example, an **order line item** is commonly identified by:

```text
order_id  = order identifier
line_no   = line sequence number within the order
```

`line_no = 1` can exist in thousands of orders; however, the pair `(order_id, line_no)` must be unique.

```sql
CREATE TABLE orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ordered_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL REFERENCES orders(order_id),
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_name VARCHAR(200) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, line_no)
);
```

In this example:

- `order_items` depends on the order for identification.
- The key `(order_id, line_no)` is a **composite key**.
- `ON DELETE CASCADE` can be used if the business truly requires deleting an order to delete all its lines; however, for historical orders, you may need to block deletion or use other archival mechanisms.

**Do not equate every child table with a weak entity.** An entity with its own `surrogate key` and an FK to another entity can exist under an ownership relationship while still being independently identified. The choice depends on how the business defines identity and lifecycle.

## 15. Recursive Relationships: A Table Referencing Itself

An employee can have **one direct manager**, while a manager can manage **many employees**. This is a 1–N **recursive (self-referential) relationship**.

```sql
CREATE TABLE employees (
    employee_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    manager_id BIGINT REFERENCES employees(employee_id),
    CONSTRAINT ck_not_own_manager
        CHECK (manager_id IS NULL OR manager_id <> employee_id)
);
```

The `manager_id` column is an FK pointing back to `employees.employee_id`. The top-level head may have `manager_id IS NULL`.

Query to retrieve manager names:

```sql
SELECT e.full_name AS employee_name,
       m.full_name AS manager_name
FROM employees AS e
LEFT JOIN employees AS m
    ON m.employee_id = e.manager_id;
```

`CHECK (manager_id <> employee_id)` only prevents an employee from **managing themselves**. It **does not automatically prevent longer cycles** such as A manages B, B manages C, C manages A. If the business requires the management structure to be an acyclic tree, additional checks are needed.

Recursive relationships can also be N–N, such as "course A is a prerequisite for course B," using a junction table `course_prerequisites(course_id, prerequisite_course_id)` along with rules to prevent self-references and cycles as needed.

## 16. Ternary Relationships and Multi-Role Relationships

Not every relationship has only two sides.

Suppose the business records that **instructor X teaches subject Y to class Z**, and one person can teach the same subject across multiple classes. This may be an event linking **three entities**: instructor, subject, and class.

A junction table could be:

```text
teaching_assignments(
    instructor_id,
    course_id,
    class_id,
    assigned_at,
    role
)
```

Check the meaning of **one row**:

- Can multiple instructors be assigned to the same subject/class?
- Can an instructor be reassigned in different phases?
- Is the key `(instructor_id, course_id, class_id)`, or is `assignment_id` needed to preserve history?
- Does `class_id` already imply `course_id`? If so, storing both could introduce inconsistent redundancy.

**Do not automatically replace a ternary relationship with three binary relationships.** Pairs alone may fail to determine exactly **which triple participates together in a single event**.

Similarly, a table can reference the same entity in **multiple roles**: a document has `created_by_user_id` and `approved_by_user_id`, both FKs to `users.user_id` but carrying different meanings. Name FKs/columns by role so readers do not confuse the links.

## 17. Inheritance and Subtypes: Do Not Duplicate Shared Attributes

In a conceptual model, there may be a general **Person** type and two roles, **Student** and **Instructor**. If the same person can both study and teach, rigidly splitting into two unrelated tables can lead to duplicated identities.

Three common mapping strategies:

| Strategy | Structure | Advantages | Trade-offs |
| --- | --- | --- | --- |
| **Single table with discriminator column** | `people` holds attributes of all subtypes and `person_type`. | Simple queries, fewer `JOIN`s. | Many optional columns, and subtype-specific constraints can become complex. |
| **Parent table + child tables with shared PK/FK** | `people(person_id, ...)` and `instructors(person_id PK/FK, ...)`, `students(person_id PK/FK, ...)`. | Separates shared and specific attributes; can allow one person to hold multiple roles. | Queries need `JOIN`s, and inter-subtype constraints must be defined. |
| **Separate table per subtype** | `students`, `instructors` each hold shared attributes too. | Simple when objects are truly independent. | Easy to duplicate data or hard to maintain shared identity if one person holds multiple roles. |

Parent–child table example:

```sql
CREATE TABLE people (
    person_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL
);

CREATE TABLE student_details (
    person_id BIGINT PRIMARY KEY REFERENCES people(person_id),
    enrollment_number VARCHAR(30) NOT NULL UNIQUE
);

CREATE TABLE instructor_details (
    person_id BIGINT PRIMARY KEY REFERENCES people(person_id),
    specialization VARCHAR(200)
);
```

A `person_id` can exist in **both child tables** if the business allows someone to be both a student and an instructor. If subtypes must be **mutually exclusive**, additional constraints/logic are needed; PK/FK alone does not prevent an ID from appearing in both tables.

**This is an alternative design to `students`/`instructors` in Section 12**, not statements to run directly alongside the same schema. Choose a strategy based on confirmed requirements.

## 18. Optionality, `NULL`, Defaults, and Integrity Conditions

When converting attributes into columns, decide **whether missing values are valid**.

| Situation | Common Representation | Business Question |
| --- | --- | --- |
| Student name is required | `full_name ... NOT NULL` | Are empty strings or whitespace-only strings acceptable? |
| Birth date may be unknown | `birth_date DATE` allowing `NULL` | Does `NULL` mean not yet provided or not applicable? |
| Class capacity must be positive | `capacity INTEGER NOT NULL CHECK (capacity > 0)` | Are there unlimited-seat classes? |
| Course code must not duplicate | `code ... NOT NULL UNIQUE` | What is the uniqueness scope and case sensitivity? |
| Default status is draft | `status ... NOT NULL DEFAULT 'draft'` | Is creating a class directly in `open` status allowed? |

### Commonly Overlooked Limitations

- `CHECK (capacity > 0)` **is not enough to forbid `NULL`**; `NOT NULL` is needed if capacity is mandatory.
- `DEFAULT 'draft'` normally applies when **the column is omitted** in an insert statement, not when the application explicitly writes `NULL`.
- `UNIQUE` handles `NULL` differently across DBMSs/versions; if a field must always be present, use `NOT NULL`.
- `VARCHAR(120) NOT NULL` does not necessarily reject empty strings or whitespace-only strings.
- FK constraints prevent nonexistent references, **not who is allowed to view/edit** the referenced record.

Column design must reflect **confirmed invariants**, not rely on the assumption that "the application will always validate properly."

## 19. Normalization: Checking Whether One Fact Is Stored Redundantly

A sign of poor design is a column that depends on **another entity** but is copied into every row.

Example of a poor enrollment table:

| student_id | student_name | offering_id | course_title | instructor_name |
| ---: | --- | ---: | --- | --- |
| 1 | An | 100 | SQL cơ bản | Minh |
| 2 | Bình | 100 | SQL cơ bản | Minh |
| 1 | An | 200 | Cơ sở dữ liệu | Lan |

Here:

- `student_name` depends on `student_id`.
- `course_title` belongs to the course, shared across multiple class offerings.
- `instructor_name` belongs to the instructor entity, not the enrollment itself.

Storing this information redundantly increases the risk of:

1. **Update anomalies:** renaming an instructor but only updating some rows.
2. **Insertion anomalies:** opening a new class before having students might require creating a dummy enrollment row.
3. **Deletion anomalies:** deleting the last enrollment could erase course/class information.

Splitting into tables by entity and linking via keys reduces these anomalies. This is the intuition behind **normalization**, after which specific normal forms (1NF, 2NF, 3NF, and higher) can be checked based on functional dependencies.

### Do Not Mechanically Apply "Never Copy Data"

Some data needs to be **captured at transaction time**: unit price on an order line, product name shown on an invoice, confirmed shipping address. If you only `JOIN` to current information and that information changes, history may no longer be accurate.

The key rule is: **is the duplicated data the same fact that must stay synchronized, or two facts at two different points in time?** Storing a point-in-time snapshot can be a valid business requirement, provided it is clearly documented.

## 20. Foreign Key Design and Multi-Tenant Cases

An application serving a single center can use a table-wide unique `course.code`. When scaling to serve multiple centers, each center may use its own `SQL101` code.

Then consider the pattern:

```sql
-- Illustration of a per-organization design.
UNIQUE (organization_id, code)
```

This means the code is unique **within each organization**, not across the entire system.

If a child table contains both `organization_id` and `course_id`, an FK on `course_id` alone could allow a child row "belonging to organization A" to point to a course belonging to organization B. A **composite FK** to a qualifying key in the parent table protects the right boundary:

```sql
FOREIGN KEY (organization_id, course_id)
    REFERENCES courses (organization_id, course_id)
```

For this statement to be valid, the parent table must have an appropriate primary key/unique key on the referenced columns as required by the DBMS.

**Distinction:** composite foreign keys protect **referential consistency**; tenant-level access checks still require reliable authorization mechanisms, potentially combined with row-level security if supported and properly configured in the DBMS.

## 21. Indexes and Queries: Consequences of Key and Column Choices

Converting an ERD to tables does not stop at DDL. You need to know how the application will query the data.

Typical queries:

- Find a student by email.
- Find class offerings for course `SQL101`.
- List enrollments of a student.
- Count `active` people in a class.
- Fetch class offerings starting after a timestamp.

In PostgreSQL, declaring `PRIMARY KEY` and `UNIQUE` normally creates index structures supporting the constraints. However, **foreign keys in child tables are not automatically indexed across all DBMSs**. For a query listing classes by `course_id`, you might consider:

```sql
CREATE INDEX idx_class_offerings_course_id
    ON class_offerings(course_id);
```

With PK `(student_id, offering_id)`, an index in this key order is usually useful when querying from **one student** to classes. Querying from **one class** to find all students may need a separate index:

```sql
CREATE INDEX idx_enrollments_offering_status
    ON enrollments(offering_id, status);
```

These indexes are **options to measure**, not "mandatory" in every application. Indexes carry storage, write, and maintenance costs. Once you have representative data and queries, use `EXPLAIN`/equivalent tools to inspect execution plans.

**Certain constraints ensure correctness, whereas indexes primarily support performance.** Do not turn a broken business structure into a "fast" structure lacking integrity checks.

## 22. Common Mistakes When Converting ERD to Tables

| Error-Prone Design | Consequence | Principled Fix |
| --- | --- | --- |
| Using one `courses` table for both courses and each class opening. | Cannot represent multiple openings with separate schedules/instructors/capacities. | Separate `courses` and `class_offerings` when the business distinguishes them. |
| Putting multiple phone numbers in one string or creating `phone1`, `phone2`, `phone3`. | Hard to add a fourth number, validate each number, or search. | Use a `student_phones` table when the business allows multiple values. |
| Placing `UNIQUE(course_id)` on class offerings when one course can open multiple classes. | Blocks valid 1–N data. | FK on the N side; only add `UNIQUE` if the relationship is truly 1–1. |
| Omitting the junction table for an N–N relationship. | Forced to store an ID list in one column or lose enrollment info. | Create `enrollments` with FKs to both sides and relationship attributes. |
| Using a fixed composite PK when the business requires multiple re-enrollments. | Cannot store history of multiple events. | Use a dedicated key/history schema and constraints for current state. |
| Storing remaining seats without a synchronization mechanism. | Value becomes wrong under concurrent enrollments/cancellations. | Compute from source data or manage counters in an appropriate transaction. |
| Using full name as primary key. | Duplicate names or name changes break references. | Choose a stable ID; set separate business uniqueness rules if needed. |
| Allowing FK `NULL` despite a mandatory relationship. | Class offering without a course, enrollment without a student. | Combine FK with `NOT NULL`. |
| Checking uniqueness only in the UI before inserting. | Two concurrent requests can still create duplicates. | Enforce PK/`UNIQUE` in the DBMS and handle conflict errors. |
| Putting multiple roles of one person into unrelated records. | Easy to have duplicate profiles for the same person. | Consider parent–child entities or role tables if a shared identity is needed. |
| Forgetting historical requirements of attributes. | Cannot reconstruct state at a prior point in time. | Design event/history/snapshot models per business requirements. |
| Choosing `FLOAT` for monetary calculations. | Binary representation rounding error can skew totals. | Use `DECIMAL`/`NUMERIC` and explicit rounding rules. |
| Assuming `CHECK` on `capacity` prevents over-enrollment. | Cross-row rules and concurrency are not protected. | Design safe write operations and transactions. |

## 23. Process for Converting Entities to a Relational Schema

A practical, verifiable process:

1. **Read goals and scope carefully:** which requirements does the table serve? What is out of scope?
2. **List identifiable entities:** distinguish objects, events, and computed results.
3. **Write the grain of each table:** does each row represent a student, a class offering, or an enrollment?
4. **Classify attributes:** single-valued, composite, multivalued, derived, optional.
5. **Choose columns and types:** choose by data meaning, precision, `NULL` rules, and value ranges.
6. **Choose primary/candidate keys:** check whether they can change or collide.
7. **Map relationships by multiplicity:** 1–N → FK on N side; N–N → junction table; 1–1 → unique FK/PK–FK when appropriate.
8. **Place constraints:** `NOT NULL`, `CHECK`, `UNIQUE`, `FOREIGN KEY`, and deletion policies.
9. **Handle special cases:** recursive relationships, weak entities, inheritance, multiple roles, and history requirements.
10. **Check normalization:** is information duplicated in a way that causes update anomalies?
11. **Check cross-row business rules:** seat limits, state transitions, and concurrent access.
12. **Write test SQL:** create sample data, perform `JOIN`s, counts, filters, and constraint checks.
13. **Review indexes and access control:** optimize for real queries, protect data boundaries.
14. **Trace back to the ERD:** every important requirement must have a corresponding storage location and verification rule.

### Pre-Finalization Checklist

- [ ] Every table has a clearly described **meaning of one row**.
- [ ] Every entity has a **stable primary key** or clear identification strategy.
- [ ] Do not stuff **multiple independent values** into one column just for input convenience.
- [ ] **Derived** attributes are computed or have a synchronization mechanism when stored.
- [ ] 1–N relationships place FKs on the right side and have `NOT NULL` if mandatory.
- [ ] N–N relationships have a junction table and keys matching the relationship's **lifecycle**.
- [ ] Uniqueness rules explicitly state **scope** and handle case-sensitivity/`NULL`.
- [ ] FK constraints reflect the right entities and the right tenant if multi-tenant.
- [ ] Historical data and deletion policies are discussed.
- [ ] Tests cover **duplicates, missing data, invalid references, and concurrency**.
- [ ] The schema is verified on the actual DBMS, not relying on syntax from another product.

## 24. Self-Check Exercises

**Exercise 1 — Composite attribute.** A customer has an address with street number, street, city, and country. When should it be split into columns?

**Hint:** When you need to query/filter, validate, or manage individual components separately. If a customer has **multiple addresses**, a separate child table may be needed instead of just splitting columns for one address.

**Exercise 2 — Multivalued attribute.** Each student is allowed to enter up to five phone numbers. Should we create `phone_1` through `phone_5`?

**Hint:** Usually use a child table with an FK to the student. The five-number limit is a business rule needing an appropriate checking mechanism, and does not have to be turned into five fixed columns.

**Exercise 3 — Derived attribute.** A class offering has `capacity = 20` and 17 `active` enrollments. What is `remaining_seats`, and does it need to be stored as a column?

**Hint:** It equals **3** under the example rules. It can be computed from source data; if a counter is stored for performance, it must be safely synchronized with enroll/cancel operations.

**Exercise 4 — 1–N relationship.** A department has many instructors; each instructor belongs to one department. Where should the FK go?

**Hint:** On the `instructors` table (**N** side), e.g., `department_id NOT NULL REFERENCES departments(department_id)` if every instructor must belong to a department.

**Exercise 5 — N–N relationship.** A student can attend many classes and a class has many students. Should we use a `class_ids = '1,2,3'` column in `students`?

**Hint:** Do not do that in a standard relational design. Use `enrollments` with two FKs and attributes such as `status`, `enrolled_at`.

**Exercise 6 — 1–1 relationship.** Each student has at most one supplementary profile, though they may not have created one yet. How do we prevent two profiles for one student?

**Hint:** Use `student_profiles.student_id` as both PK and FK, or an FK with `UNIQUE NOT NULL`. That structure does not force every student to have a profile.

**Exercise 7 — Weak entity.** In each order, `line_no` starts at 1. Can two different orders both have `line_no = 1`?

**Hint:** **Yes.** The appropriate key is `(order_id, line_no)` if line numbers are only unique within each order.

**Exercise 8 — Keys and history.** A student cancels and then re-enrolls in the same class; the system must keep both attempts. Is `PRIMARY KEY(student_id, offering_id)` still enough?

**Hint:** **No**, if each attempt is an independent record. You need a separate ID for the enrollment attempt or an event/history model, along with a rule preventing two simultaneously active attempts.

**Exercise 9 — SQL and `NULL`.** The `capacity` column is declared `CHECK (capacity > 0)` without `NOT NULL`. Can `NULL` be inserted?

**Hint:** In standard SQL, **yes**. `CHECK` normally only rejects `FALSE` conditions; comparing with `NULL` evaluates to `UNKNOWN`. Add `NOT NULL` if a value is mandatory.

**Exercise 10 — Modeling events.** The system needs to know who changed the assigned instructor and when. Is a single current `instructor_id` column enough?

**Hint:** Not enough to reconstruct **change history**. You need a time-based assignment model or an event/audit table recording the actor and timestamp, depending on requirements.

**Exercise 11 — Checking cross-organization references.** The `class_offerings` table has `organization_id = 10` while `course_id` belongs to organization 20. Does an FK on `course_id` alone catch the organization boundary violation?

**Hint:** No, if `course_id` exists. A composite FK on `(organization_id, course_id)` to a matching key in the parent table may be needed, combined with tenant authorization.

**Exercise 12 — Valid SQL, broken business rule.** A class has `capacity = 1`. Two concurrent requests both count 0 enrollments and then insert successfully. Is adding `CHECK(capacity > 0)` enough?

**Hint:** **Not yet.** You need a concurrency control/transactional mechanism ensuring valid enrollments do not exceed the limit. A single-row `CHECK` does not control the number of rows in `enrollments`.

---

**Remember:** Converting an ERD into a relational schema means turning **business semantics** into **verifiable table structures and constraints**. Entities usually become tables; single-valued attributes become columns; multivalued attributes need separate rows; 1–N relationships become FKs on the N side, while N–N relationships become junction tables. However, **keys, `NULL` values, history, multiplicity, uniqueness rules, and concurrency** must be decided according to actual system behavior. A good design makes writing data accurate and enables querying and evolving features later without breaking agreed-upon semantics.
