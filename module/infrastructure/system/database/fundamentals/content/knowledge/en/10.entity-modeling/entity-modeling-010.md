# Inheritance and Specialization in Conceptual Modeling

> **Chapter:** Entity Modeling  
> **Module:** DATABASE_FUNDAMENTALS

In a training platform, **An** both enrolls in a SQL course and teaches a programming course. If the system designs two completely independent entities `Student` and `Instructor`, An's name, email, and identity may be stored redundantly, drift out of sync, or mislead the system into treating them as two separate people.

We can recognize a shared concept: both students and instructors are **people (Person)**, yet each group carries additional attributes and relationships of its own. Modeling this is called **specialization** in the Enhanced Entity–Relationship (**EER**) model. The reverse direction—identifying shared traits across multiple entity types to form a generalized type—is **generalization**.

This lesson focuses on **business meaning in the conceptual model**, then illustrates how to translate it into relational schemas and integrity constraints. This underpins keys, relational/non-relational models, normalization, SQL, transactions, and data operations in the DATABASE_FUNDAMENTALS module.

## Learning Objectives

After this lesson, you will be able to:

1. Explain **supertype**, **subtype**, and the **IS-A** relationship.
2. Distinguish **top-down specialization** from **bottom-up generalization**.
3. Describe what **inheritance of attributes, identity, and relationships** means conceptually.
4. Determine two independent constraint axes: **disjoint vs. overlapping** and **total vs. partial**.
5. Distinguish IS-A relationships from HAS-A relationships, business roles, and changing states.
6. Compare three strategies for mapping an EER hierarchy to the relational model and recognize SQL constraint limits.
7. Build a clearly constrained entity hierarchy from business requirements.

## 1. Why Do We Need Inheritance and Specialization?

Consider the training platform's requirements:

- Users have a **full name** and **email**.
- Students have a **student code** and **enrollment start date**.
- Instructors have an **instructor code** and **specialty**.
- A person can **both study and teach**.
- Course enrollment applies only to people of type **Student**.
- Teaching assignment applies only to people of type **Instructor**.

If personal details live in two independent tables, several issues arise:

| Design Without Hierarchy | Possible Consequences |
|---|---|
| `students` and `instructors` each store full name and email | Same person duplicated and hard to reconcile |
| Student codes and instructor codes lack a shared identifier | Hard to tell that two profiles represent the same person |
| Putting all attributes into one `persons` table without type rules | Many inapplicable null fields; hard to enforce who can do what |
| Relying on a single `role = 'STUDENT'` value | Cannot represent someone who is both student and instructor if only one role is allowed |

The conceptual solution models **what is shared** in `Person` and **what is specialized** in `Student` and `Instructor`, along with rules governing who can belong to one or more subtypes.

The goal is not always minimizing table count. The primary goal is **a model that faithfully reflects entity meaning and identity**.

## 2. Supertype, Subtype, and the IS-A Relationship

### 2.1. Supertype

A **supertype** represents a set of objects sharing common characteristics. In our example:

**`Person`** has:

- `person_id`: identifies each person in the system.
- `full_name`: full name.
- `email`: contact email address.

These details do not depend on whether the person is currently studying or teaching.

### 2.2. Subtype

A **subtype** represents a **subset** of objects belonging to the supertype that possess additional specialized attributes, relationships, or rules.

- **`Student`** is a person with additional `student_code` and `enrolled_at`.
- **`Instructor`** is a person with additional `instructor_code` and `specialty`.

Every `Student` instance **is also a** `Person`, not "associated with a separate accompanying person." Likewise, every `Instructor` is a `Person`.

This can be expressed via set inclusion:

\[
\text{Student} \subseteq \text{Person},\qquad
\text{Instructor} \subseteq \text{Person}.
\]

In conceptual modeling notation, this is an **IS-A** ("is a kind of") relationship:

```mermaid
classDiagram
    class Person {
        +person_id
        +full_name
        +email
    }
    class Student {
        +student_code
        +enrolled_at
    }
    class Instructor {
        +instructor_code
        +specialty
    }
    Person <|-- Student
    Person <|-- Instructor
```

The inheritance arrows express:

- A `Student` **is a** `Person`.
- An `Instructor` **is a** `Person`.
- Shared attributes are defined on `Person`; specialized attributes belong to each subtype.

**Note:** the Mermaid class diagram only illustrates the hierarchy. It **does not automatically express** constraints like "can someone belong to both subtypes at once?" or "must every Person belong to a subtype?" Those rules must be documented explicitly in the next sections.

### 2.3. What Does Conceptual Inheritance Mean?

In EER, a subtype instance **inherits** from its supertype:

1. **Identity:** An in `Student` and An in `Person` are **the same object**. The parent identifier links everything to the shared person.
2. **Shared attributes:** As a student, An still has a full name and email like every `Person`.
3. **Shared relationships:** if `Person` has a "has contact profile" relationship, students and instructors participate in it as persons.
4. **Shared constraints:** if every person must have a valid identifier, subtypes cannot bypass that condition.

Subtypes can also have **specialized relationships**. For example, `Student` enrolls in `Course`; `Instructor` teaches `Course`. One cannot assume someone who is merely a `Person` can enroll or teach without meeting the conditions of the respective subtype.

This is **conceptual data inheritance**; it does not prescribe object-oriented class inheritance, methods, or polymorphism in application code. When translating to SQL, you must **choose an implementation strategy**, as relational databases do not auto-generate subtype tables from EER diagrams.

## 3. Specialization and Generalization

### 3.1. Specialization: General to Specific

This is **top-down** thinking:

1. Start with the general entity `Person`.
2. Identify subgroups with distinct attributes and rules.
3. Create subtypes `Student` and `Instructor`.
4. Specify **membership criteria** and **hierarchy constraints**.

For instance, qualifying as `Student` need not mean "has already enrolled in at least one course." The platform might allow creating a student profile before the first enrollment. Therefore, agree explicitly: **what events make a person become a student, and when do they cease being one?**

### 3.2. Generalization: Specific to General

This is **bottom-up** thinking:

1. The system initially only has `Student` with full name and email.
2. Later `Instructor` is added, also with full name and email.
3. Designers notice both can represent the same person and share common attributes.
4. Factor the shared portion up into `Person`, leaving specialized portions in the two subtypes.

Generalization avoids defining the same concept twice, especially as systems expand or integrate multiple features.

| Criterion | Specialization | Generalization |
|---|---|---|
| Reasoning direction | `Person` → `Student`, `Instructor` | `Student`, `Instructor` → `Person` |
| Starting point | One general entity group | Multiple known entity groups |
| Immediate goal | Split out specialized attributes/rules | Factor out common attributes/rules |
| Can yield the same result? | Yes | Yes |

The two approaches are not mutually exclusive. During a project, a team may work top-down from general requirements to subtypes, then generalize again when duplicate attributes surface.

## 4. Two Key Constraint Dimensions of Specialization

An IS-A hierarchy is incomplete without answering two questions:

1. **Can subtypes overlap?**
2. **Must every supertype instance belong to at least one subtype?**

These are the **disjointness/overlapping constraint** and the **total/partial participation constraint**. The two dimensions are **independent**.

### 4.1. Disjoint vs. Overlapping

**Disjoint:** a supertype instance can belong to **at most one** subtype in the specialization group.

For example, suppose a business rule states **one payment transaction** uses **exactly one** method: `CardPayment` **or** `BankTransferPayment`. Under that assumed rule, a `Payment` record cannot belong to both subtypes simultaneously.

**Overlapping:** a single supertype instance is allowed to belong to **multiple subtypes**.

For example, a `Person` can simultaneously be a `Student` and an `Instructor`. Here, `Student` and `Instructor` are **overlapping**, because the same `person_id` can appear in both subsets.

In short:

- **Disjoint:** `Student ∩ Instructor = ∅` *if* the business forbids students from also being instructors.
- **Overlapping:** `Student ∩ Instructor` *may* be non-empty *if* the business permits both roles at once.

In this lesson, requirements allow An to both study and teach, so we must choose **overlapping** for the `Person` hierarchy. Picking disjoint merely because "student and instructor are two different roles" would make the model wrong.

### 4.2. Total vs. Partial

**Total specialization:** **every** supertype instance must belong to **at least one** subtype in the group.

Illustrative example: every `Payment` must be either `CardPayment` or `BankTransferPayment`; no payment record may exist without a method.

**Partial specialization:** an instance can belong to the supertype while **belonging to no subtype** in the group.

For example, the system holds `Person` records for contacts or newly registered accounts; a person might **be neither a student nor an instructor yet**. Thus `Person` → `Student`, `Instructor` is **partial**.

These two constraints are commonly annotated in EER notation:

- **`d`**: disjoint; **`o`**: overlapping.
- **Double line** from supertype to subtype circle: total; **single line**: partial, in common EER notations.

**Notation varies across tools and textbooks**; diagrams should include written definitions to prevent misinterpretation.

### 4.3. Four-Way Combination Matrix

| Overlap & Participation | Meaning |
|---|---|
| **Disjoint + Total** | Exactly one subtype: every `Payment` is strictly `CardPayment` or `BankTransferPayment` in a two-method payment model |
| **Disjoint + Partial** | Zero or one subtype: `Vehicle` can be `Car` or `Truck`, yet other unspecialized vehicle types may exist |
| **Overlapping + Total** | At least one subtype, possibly many: every `Contributor` must be `Author` or `Reviewer`, and one person may be both |
| **Overlapping + Partial** | Zero, one, or many subtypes: `Person` can be `Student`, `Instructor`, both, or neither yet |

The matrix describes **permitted states**; examples reflect assumed domain rules rather than universal truths. Another system might design Payment across multiple funding sources or allow split payments across methods—requiring model changes rather than mechanically applying the table above.

### 4.4. Valid State Table for the Person Example

Assuming `Person` uses **overlapping + partial**:

| Person Exists | In Student? | In Instructor? | Valid? |
|---|---|---|---|
| Yes | No | No | Yes — person with no role yet |
| Yes | Yes | No | Yes — studies only |
| Yes | No | Yes | Yes — teaches only |
| Yes | Yes | Yes | Yes — both studies and teaches |
| No | Yes | No | No — a subtype cannot exist without its supertype |

If the business changes to **total**, the "no role yet" row becomes invalid. If it changes to **disjoint**, the "both" row becomes invalid. Both changes impact design constraints and existing stored data.

## 5. Membership Rules: Predicate-Defined or User-Defined?

Not every subtype is determined the same way.

### Predicate / Attribute-Defined Specialization

A subtype can be determined by an attribute value when the condition is clear enough. For example, suppose `Payment` has `payment_method`:

- `payment_method = 'CARD'` → `CardPayment`.
- `payment_method = 'BANK_TRANSFER'` → `BankTransferPayment`.

The type-determining column is often called a **discriminator**. When its values are mutually exclusive and every row must have one of them, this maps closely to **disjoint + total**.

However, a single-valued discriminator **is insufficient** to express a person belonging to both `Student` and `Instructor` simultaneously. When overlap is needed, use multiple conditions/relationships or another model.

### User-Defined Specialization

A person becomes an instructor by passing an approval workflow, not merely due to `email` or age. Here, subtype membership is determined by an explicit **business decision**, typically carrying timestamp, approver, and status.

In both cases, document clearly:

- Condition to **enter** the subtype.
- Condition to **leave** the subtype.
- Whether **membership history** must be retained or only current membership.
- Who can assign/revoke membership and how rules affect linked relationships.

Do not assume **having a non-`NULL` `student_code` column** automatically means a person is an active student if separate approval steps exist.

## 6. Inheriting Relationships and Business Constraints

Beyond specialized attributes, a subtype can participate in **specialized relationships**.

```mermaid
flowchart TD
    P["Person: person_id, full_name, email"]
    S["Student: student_code, enrolled_at"]
    I["Instructor: instructor_code, specialty"]
    C["Course"]
    P -->|"IS-A"| S
    P -->|"IS-A"| I
    S -->|"ENROLLS_IN"| C
    I -->|"TEACHES"| C
```

This flowchart uses arrows labeled `IS-A` for visual clarity, not to depict cardinality. Specify relationship rules separately, such as:

- Students can enroll in many courses; each course can have many students.
- Instructors can teach many courses; a course may have one or more instructors per business rules.
- Someone who is not an `Instructor` cannot be assigned to teach, even if they have a `Person` record.
- A `Student` can become an `Instructor` without creating a second `Person`.

**Inheriting shared relationships:** if `Person` relates to `ContactAddress`, subtypes of `Person` conceptually inherit participation in that relationship. Conversely, a relationship **specific to `Student`** does not automatically apply to all `Person`s.

### Distinguishing IS-A from HAS-A

| Descriptive Sentence | Appropriate Relationship Type | Explanation |
|---|---|---|
| "A student **is a** person." | **IS-A** | `Student` is a subtype of `Person` |
| "A course **has** many lessons." | **HAS-A / association** | `Course` is not a kind of `Lesson` |
| "A student **enrolls in** many courses." | **Business relationship** | `Student` is not a `Course` |
| "An employee **has** an access badge." | **Association / ownership** | A badge is not a subtype of employee |

**Language test:** if "X is a kind of Y" fails for individual instances, do not create an inheritance hierarchy just to reuse a few columns.

## 7. When Should You Not Create a Subtype?

Not every business grouping warrants an inheritance hierarchy.

### Status May Simply Be an Attribute

`Order` has statuses `DRAFT`, `CONFIRMED`, `CANCELLED`. If those statuses merely describe **the lifecycle of the same order** without major differences in attributes or relationships, a `status` column with domain checks suffices. Creating three subtypes `DraftOrder`, `ConfirmedOrder`, `CancelledOrder` can turn simple state transitions into unnecessary cross-table record migrations.

Still, if each stage carries vastly different business semantics and constraints, the team may consider hierarchies or workflow tables. **There is no rigid formula**; evaluate changes in identity, attributes, and relationships.

### Roles May Be Relational Data

If an account can hold dozens of dynamically managed roles, using:

```text
USERS(user_id, ...)
ROLES(role_id, role_code, ...)
USER_ROLES(user_id, role_id, assigned_at, ...)
```

is usually far more flexible than creating a subtype for each permission role. **Authorization roles** change often and require dynamic configuration, unlike conceptual subtypes with dedicated attributes, relationships, and structural integrity rules.

In our `Student` and `Instructor` example, each group has distinct codes, attributes, and relationships, making subtypes sensible. That does not mean every user login role should become a subtype.

### Classification Segments Do Not Equal Inheritance

Labels like "VIP customer," "active learner," or "high-revenue user" are often **computed results** or reporting segments that shift over time. Represent them with queries, tag tables, or attributes if they lack dedicated inherited structure and constraints.

## 8. Mapping an EER Hierarchy to the Relational Model

Conceptual models describe what is **true** about the domain. Relational/SQL models decide **how to store it**. Several common strategies exist, each with different expressiveness and trade-offs.

### 8.1. Strategy A: Supertype Table + Subtype Tables (Table per Type)

Use `persons` for shared attributes, and `students` and `instructors` for specialized attributes. Each subtype table shares **the same `person_id` key** as the supertype:

```text
persons(person_id PK, full_name, email)
students(person_id PK/FK -> persons.person_id,
         student_code UNIQUE, enrolled_at)
instructors(person_id PK/FK -> persons.person_id,
            instructor_code UNIQUE, specialty)
```

PostgreSQL example:

```sql
CREATE TABLE persons (
    person_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name VARCHAR(150) NOT NULL
              CHECK (BTRIM(full_name) <> ''),
    email VARCHAR(200) NOT NULL UNIQUE
);

CREATE TABLE students (
    person_id BIGINT PRIMARY KEY REFERENCES persons(person_id),
    student_code VARCHAR(24) NOT NULL UNIQUE,
    enrolled_at DATE NOT NULL DEFAULT CURRENT_DATE
);

CREATE TABLE instructors (
    person_id BIGINT PRIMARY KEY REFERENCES persons(person_id),
    instructor_code VARCHAR(24) NOT NULL UNIQUE,
    specialty VARCHAR(150) NOT NULL
);
```

In this design, `students.person_id` is both **primary key** and **foreign key** referencing `persons.person_id`; same for `instructors.person_id`. Therefore:

- No `Student` or `Instructor` row can exist **without a matching Person**.
- Each `Person` has at most one `Student` row and one `Instructor` row.
- The same `person_id` **can appear in both subtype tables** → supports **overlapping**.
- A `Person` can **appear in neither subtype table** → supports **partial**.

Thus this table structure naturally models **overlapping + partial**, matching our initial requirements.

**Watch out for limitations:** foreign keys from subtypes to supertype **do not automatically enforce total** (every Person must appear in at least one subtype) or **disjoint** (cannot appear in both tables). If the business requires either, add appropriate mechanisms.

### 8.2. Inserting a Person Who Is Both Student and Instructor

Example using a transaction and capturing `person_id` from the DBMS instead of guessing auto-generated keys:

```sql
BEGIN;

WITH new_person AS (
    INSERT INTO persons (full_name, email)
    VALUES ('An Nguyễn', 'an@example.test')
    RETURNING person_id
)
INSERT INTO students (person_id, student_code)
SELECT person_id, 'HV001'
FROM new_person;

INSERT INTO instructors (person_id, instructor_code, specialty)
SELECT person_id, 'GV001', 'Databases'
FROM persons
WHERE email = 'an@example.test';

COMMIT;
```

Result: **one person** shares the same `person_id` across `persons`, `students`, and `instructors`. Inserting two subtypes does not create two separate people.

In a real system, check permissions, verify eligibility for each role, and handle conflicts if email or subtype codes already exist. `UNIQUE(email)` here is an illustrative assumption; real emails may change or follow different uniqueness rules.

### 8.3. Querying Inherited Attributes and Roles

Listing students with their full names:

```sql
SELECT
    p.person_id,
    p.full_name,
    p.email,
    s.student_code,
    s.enrolled_at
FROM students AS s
JOIN persons AS p ON p.person_id = s.person_id
ORDER BY s.student_code;
```

Determining whether a person belongs to both subtypes:

```sql
SELECT
    p.person_id,
    p.full_name,
    (s.person_id IS NOT NULL) AS is_student,
    (i.person_id IS NOT NULL) AS is_instructor
FROM persons AS p
LEFT JOIN students AS s ON s.person_id = p.person_id
LEFT JOIN instructors AS i ON i.person_id = p.person_id;
```

These booleans are **derived from subtype row existence**, rather than independent flags that must be kept in sync manually. For An, both flags are `TRUE`. A `Person` with no subtypes yet gets `FALSE` for both.

### 8.4. Subtype-Only Relationships

Suppose only instructors can be assigned to teach courses, and only students can enroll:

```sql
CREATE TABLE courses (
    course_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    instructor_person_id BIGINT REFERENCES instructors(person_id)
);

CREATE TABLE enrollments (
    student_person_id BIGINT NOT NULL REFERENCES students(person_id),
    course_id BIGINT NOT NULL REFERENCES courses(course_id),
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (student_person_id, course_id)
);
```

Here:

- `courses.instructor_person_id` must reference an **`Instructor`** row, not merely a `Person`.
- `enrollments.student_person_id` must reference a **`Student`** row.
- Someone who is both student and instructor can teach one course and enroll in another via **two separate relationships**, yet share the same `person_id`.
- `instructor_person_id` allows `NULL` in this example to represent an unassigned course. If the business requires every course to always have an instructor, tighten constraints and adjust course creation timing.

This shows how **conceptual subtype relationships map to targeted foreign keys** in the relational model.

## 9. Two Other Mapping Strategies and Their Trade-Offs

### 9.1. Strategy B: Single Table for the Entire Hierarchy

When a hierarchy is **disjoint + total**, all types can live in one table with a discriminator column and specialized columns.

Illustrative example: a `Payment` must use **exactly one** of two methods, card or bank transfer:

```sql
CREATE TABLE payments (
    payment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    amount_vnd NUMERIC(18,0) NOT NULL CHECK (amount_vnd >= 0),
    method VARCHAR(12) NOT NULL
           CHECK (method IN ('CARD', 'BANK')),
    card_last4 VARCHAR(4),
    bank_reference VARCHAR(64),

    CONSTRAINT ck_payment_method_fields CHECK (
        (
            method = 'CARD'
            AND card_last4 IS NOT NULL
            AND card_last4 ~ '^[0-9]{4}$'
            AND bank_reference IS NULL
        )
        OR
        (
            method = 'BANK'
            AND bank_reference IS NOT NULL
            AND BTRIM(bank_reference) <> ''
            AND card_last4 IS NULL
        )
    )
);
```

With this structure:

- `method` is required and accepts only one of the two methods → models **disjoint + total** for supported methods.
- `CHECK` correlates fields: card payments have `card_last4`; bank transfers have `bank_reference`.
- Inapplicable columns stay `NULL` for the opposite branch.
- `card_last4` is only the **last four digits** for display/reference, **not** a full card number; never store sensitive payment credentials merely to illustrate a hierarchy.

This avoids joins when reading base fields, and **total + disjoint** constraints are straightforward with two types. However, as subtype count and specialized columns grow, the table accumulates sparse `NULL` columns, lengthy `CHECK`s, and harder schema evolution.

**Not every subtype set fits a single `method` column.** With overlapping `Person`, someone who both studies and teaches will not fit a single-valued `person_type` restricted to `STUDENT` or `INSTRUCTOR`.

### 9.2. Strategy C: Table per Concrete Type

Each subtype table can include both shared and specialized fields:

```text
students(person_id, full_name, email, student_code, enrolled_at)
instructors(person_id, full_name, email, instructor_code, specialty)
```

The advantage is reading one subtype without joining a parent table. However:

- Shared attributes like email and full name get **duplicated**.
- Someone who both studies and teaches needs a mechanism to **synchronize shared identity**.
- It is hard to enforce uniqueness **across all subtypes** using per-table `UNIQUE` alone.
- Querying all `Person`s requires `UNION` plus deduplication strategies, especially when subtypes overlap.
- Adding a shared attribute requires altering multiple tables.

This strategy is easier to justify when the hierarchy is **disjoint** and there is no need to store or query the supertype as an independent entity. For `Person` with overlapping + partial, it is **not a favorable starting point**.

### 9.3. High-Level Comparison

| Strategy | Key Advantage | Limitations to Watch |
|---|---|---|
| **Supertype + Subtype tables** | Preserves shared identity and clean specialized attributes; supports overlapping and partial | Reading full subtype details usually needs a `JOIN`; total/disjoint require extra enforcement |
| **Single table for hierarchy** | Simple queries; discriminator checks easy for disjoint + total | Many sparse nullable fields, complex `CHECK`s, awkward for overlapping types |
| **Separate table per concrete type** | Convenient single-subtype reads; no parent–child `JOIN` | Shared data duplicated; hard to enforce shared identity/keys across tables |

There is no universally optimal choice. Evaluate **subtype semantics**, **read/write patterns**, **constraints**, **data scale**, **evolvability**, and **specific DBMS capabilities** before deciding.

## 10. Enforcing Disjoint and Total in the Database

A common mistake is **drawing an accurate EER diagram without enforcing its invariants in storage**.

### With the Supertype + Subtype Tables Pattern

- **Subtype must have parent:** enforced directly by the subtype's foreign key.
- **Overlapping permitted:** the same `person_id` can exist in both subtype tables.
- **Mandatory disjoint:** simple parent–child FKs **do not forbid** the same key appearing in multiple subtype tables.
- **Mandatory total:** FKs from subtypes to parent **do not force** every parent row to have at least one subtype row.

To enforce **disjoint**, systems can place a discriminator on the parent table paired with composite constraints, triggers, or an alternative storage pattern. Handle **type transitions** carefully—for example, moving an instance from subtype A to B.

To enforce **total** across multiple subtype tables, watch out for intermediate states during creation: typically the parent row must be inserted **before** the child row. Checking "every parent has a child" immediately after each individual `INSERT` would block creating valid records inside a transaction. You may need **end-of-transaction** checks, a single-table discriminator design, or controlled write procedures inside a transaction blocking unguarded direct writes.

**Do not claim a standard single-row `CHECK` in PostgreSQL can enforce row counts across two subtype tables.** Row `CHECK` constraints are not cross-table query tools. Trigger/deferred-constraint or service-layer strategies must still handle concurrency, direct DB writes, and edge cases.

### Violation Detection Queries (Not Prevention Mechanisms)

In a `persons`, `students`, `instructors` hierarchy, this query finds people **not yet in any subtype**:

```sql
SELECT p.person_id, p.full_name
FROM persons AS p
LEFT JOIN students AS s ON s.person_id = p.person_id
LEFT JOIN instructors AS i ON i.person_id = p.person_id
WHERE s.person_id IS NULL
  AND i.person_id IS NULL;
```

Under a **partial** hierarchy, these rows are completely valid. Under a **total** hierarchy, they represent rule violations to investigate. A `SELECT` itself does not stop future transactions from inserting bad data.

To find people **belonging to both subtypes** (a violation only if the design is disjoint):

```sql
SELECT p.person_id, p.full_name
FROM persons AS p
JOIN students AS s ON s.person_id = p.person_id
JOIN instructors AS i ON i.person_id = p.person_id;
```

In this lesson's **overlapping** model, this query finds valid dual-role users like An and **does not indicate an error**.

### Transactions and Type Transitions

Suppose a person starts as a student and is later approved as an instructor:

- Under **overlapping**, insert an `instructors` row for **the same `person_id`** without deleting `students`.
- Under **disjoint**, transitioning must satisfy non-overlap; changing types requires a safe transaction.
- If the person has course enrollments, grade history, or teaching assignments, deleting a subtype row may be blocked by foreign keys. Decide how to **preserve history** and role end dates rather than simply deleting rows.

Multi-connection systems must test **two concurrent transactions granting or switching subtypes**. A `SELECT` check followed by `INSERT` does not guarantee mutual exclusion without proper constraints or concurrency control.

## 11. Multi-Level Inheritance and Multiple Supertypes

### Multi-Level Hierarchies

A subtype can itself be further specialized, for example:

```mermaid
classDiagram
    class Person
    class Employee
    class TeachingAssistant
    class ResearchAssistant
    Person <|-- Employee
    Employee <|-- TeachingAssistant
    Employee <|-- ResearchAssistant
```

A `TeachingAssistant` is an `Employee` and also a `Person`. Conceptually, deeper subtypes inherit shared attributes and relationships up through all ancestor levels.

However, you still must specify whether `TeachingAssistant` and `ResearchAssistant` **can overlap**, and whether every `Employee` must be one of the two. Never infer those two constraints solely from diagram depth.

### Multiple Supertypes and Cross-Classification

Some EER variants allow a subtype to have **multiple supertypes** or define a type as the intersection of multiple entity sets. For example, an "enrolled teaching fellow" might relate to both `Student` and `Instructor` if defined by the business.

Yet **multiple inheritance** can cause conflicts when supertypes define attributes with the same name but different meanings, different identifiers, or incompatible rules. In the relational model, define **the shared identifier**, referencing keys, and intersection membership rules explicitly; never assume a DBMS implements inheritance semantics like an object-oriented language.

For beginners, favor **one clear parent identifier and transparent subtype rules**, adding complexity only when genuinely required by the domain.

## 12. From Conceptual Model to Application Design and Operations

### Schema and Data Evolution

If the platform later adds a `Mentor` subtype:

1. Clarify whether a mentor is a **`Person`** and whether they can simultaneously be a student/instructor.
2. Define specialized attributes and relationships of mentors to courses or learners.
3. Update overlapping/total rules of **the specialization group**.
4. Map the new subtype to an appropriate table or storage structure.
5. Migrate, backfill, or reconcile legacy data; update queries and UIs.
6. Test historical data, permissions, and concurrent updates.

If adding only an access-control role with no distinct attributes or structure, a roles table may fit better than extending the inheritance hierarchy.

### Connection to Normalization and Keys

Keeping `full_name` and `email` in `persons` avoids repeating shared person info in `students` and `instructors` under the supertype–subtype strategy. Primary key `person_id` preserves **shared identity**, while `student_code` and `instructor_code` are **business identifiers** that can carry `UNIQUE` constraints.

Yet normalization does not replace real-world identity verification. If the app creates two `persons` rows for the same human, the hierarchy still holds two separate technical records. Deduplication and profile-merge policies are needed when duplicates occur.

### Connection to SQL and Performance

Hierarchy schemas affect `JOIN`s, subtype access paths, and index design. Supertype–subtype tables require extra joins to fetch an instructor's full name, yet cleanly share attributes and constraints.

Indexes speed up lookups where appropriate; **indexes do not automatically enforce all total/disjoint rules**. Benchmark realistic queries like "list students," "find instructors," "people holding both roles," and "check teaching/learning history."

### Connection to Data Warehouses

In a data warehouse, reports often ask who **was once** an instructor even if they stopped teaching. Storing only current subtype membership cannot answer historical point-in-time questions.

When historical reporting is required, consider `valid_from`, `valid_to`, or role-assignment event tables tracking subtype membership over time. Distinguish:

- **Person identity** across time.
- **Role / subtype membership** at each point in time.
- **Analytical dimension row versions** (if the warehouse uses slowly changing dimensions).

Do not equate a historical dimension table's surrogate key with the real-world entity's unique identifier without clarifying scope.

## 13. Common Modeling Mistakes

| Misconception | Accurate Understanding |
|---|---|
| "A Student has a Person, so the relationship must be HAS-A." | When the same object is viewed under two types, `Student IS-A Person`; HAS-A is for one object **owning/containing** another. |
| "A subtype is just a child table with an FK." | A subtype is primarily a **subset concept** with inheritance semantics; table+FK is one implementation technique. |
| "All subtypes are mutually exclusive." | Subtypes can be **overlapping**, such as someone who both studies and teaches. |
| "Every Person must be either a Student or an Instructor." | True only when the business chooses **total**. This example chooses **partial**. |
| "An FK from subtype → supertype enforces total participation." | That FK only forbids **orphan subtype rows**, not parent rows lacking subtypes. |
| "Two subtype tables with their own PKs prove it is the same person." | A shared identifier and explicit references are needed; two separate codes do not establish shared identity. |
| "A single `person_type` column works for any hierarchy." | A single-valued column cannot naturally represent simultaneous membership in multiple overlapping subtypes. |
| "Every status needs its own subtype." | Simple lifecycle states usually belong in a constrained status column. |
| "Any differing attribute calls for a subtype." | Evaluate membership rules, dedicated relationships, stability, and operational cost; an optional extension table may suffice. |
| "EER diagrams automatically enforce rules in the DBMS." | Constraints must be mapped and tested in implementation, especially total/disjoint rules. |
| "Deleting a subtype deletes the entire person." | Depends on data policy and FKs; ending a role need not delete `Person` or history. |

## 14. Self-Check

**Question 1.** One person both studies and teaches. Should `Person → Student, Instructor` be **disjoint** or **overlapping**? Why?

**Question 2.** If the system allows new users to have a `Person` profile before studying or teaching, is specialization **total** or **partial**?

**Question 3.** In EER, what kind of relationship is "A student is a person"? What kind is "A course has many lessons"?

**Question 4.** Distinguish **specialization** and **generalization** by direction of reasoning.

**Question 5.** What does subtype `Student` inherit from `Person` in the example? Where does `student_code` belong?

**Question 6.** Given three tables `persons`, `students`, and `instructors` sharing `person_id`, what do subtype-to-supertype FKs enforce? Do they automatically enforce **total** and **disjoint**?

**Question 7.** How can you detect a `Person` belonging to both subtypes in the supertype–subtype table design? In an overlapping model, is this an error?

**Question 8.** A system uses `person_type` allowing only `STUDENT` or `INSTRUCTOR`. What happens when An both studies and teaches? Suggest how to fix the model.

**Question 9.** Suppose every payment must belong to exactly one of card or bank transfer. Which combination of constraints is this?

**Question 10.** When a student is appointed as an instructor while continuing to study, should you insert a new `Person` row or add an `Instructor` record for the same identifier? Why?

**Question 11.** Why might an `Order → DraftOrder, CompletedOrder` hierarchy be unnecessary in many systems?

**Question 12.** If you need to know who was an instructor last year, why might inspecting only the current `instructors` table be insufficient?

### Suggested Answers

1. **Overlapping**, because the same `Person` can hold both roles simultaneously.
2. **Partial**, because a `Person` can exist without belonging to any subtype.
3. `Student IS-A Person`; `Course HAS-A / contains Lesson`, not inheritance.
4. **Specialization:** general to specific. **Generalization:** specific types abstracted into a shared general type.
5. Inherits **identity, shared attributes, and shared relationships** of `Person`. `student_code` is a specialized attribute of `Student`.
6. FKs enforce **every subtype row has an existing Person**. They **do not** enforce every Person has a subtype (**total**) and **do not** forbid one Person belonging to two subtypes (**disjoint**).
7. `JOIN students` with `instructors` on `person_id`. Under **overlapping**, matching rows are **valid**.
8. A single-valued column cannot hold two roles. Use supertype–subtype tables with two subtype rows, or a multi-role structure suited to the domain.
9. **Disjoint + total**: every Payment belongs to exactly one subtype.
10. Add an `Instructor` row for **the same `person_id`** to preserve shared identity and avoid duplicating personal details.
11. If those are just **lifecycle statuses** with minimal structural differences, a `status` column and transition rules are simpler.
12. The role may have ended; time-bounded validity or change history is needed to reconstruct past states.

## Key Takeaways

- **IS-A** means "a subtype is a kind of supertype"; subtypes **inherit identity, shared attributes, and shared relationships**.
- **Specialization** moves from general to specific; **generalization** extracts commonalities from specific types into a general type.
- Both **disjoint/overlapping** and **total/partial** dimensions must be decided explicitly from business rules.
- `Person → Student, Instructor` in our example is **overlapping + partial**: a person may study, teach, do both, or neither yet.
- When mapping to SQL, **supertype + subtype tables sharing primary key** preserves unified identity cleanly; however, **total/disjoint** rules may require additional enforcement.
- Never confuse **inheritance** with ownership, authorization roles, or lifecycle statuses; model according to entity meaning, integrity rules, and how data changes over time.
