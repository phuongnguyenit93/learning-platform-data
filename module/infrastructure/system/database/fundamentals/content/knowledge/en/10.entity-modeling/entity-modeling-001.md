# Eliciting Requirements from Business Stories and Use Cases

A training center puts forward a requirement:

> "Learners view the list of open classes, enroll in classes with available seats, and can cancel their enrollment. Staff need to know which classes are full."

This sounds simple, but if you immediately create `users`, `courses`, and `registrations` tables, many questions remain unanswered: how does a "course" differ from an "open class"? If a learner cancels and then re-enrolls, is that **one** enrollment or **two events**? Is "available seats" calculated using pending or confirmed enrollments? Can a class have multiple instructors? If two people enroll for the last seat at the same time, how does the system avoid overbooking?

**Requirements elicitation** is the process of discovering, interpreting, cross-checking, and confirming such questions with domain stakeholders. It serves as the input to **entity modeling**: determining what needs to be stored, relationships between objects, data rules, and how data changes over time.

This lesson belongs to the **Entity Modeling** chapter in **DATABASE_FUNDAMENTALS**. The elicited results lead to tables, keys, integrity constraints, SQL queries, transaction choices, and data access patterns; therefore, unclear requirements can cause bugs even when SQL queries execute without error.

## 1. Objectives and Deliverables of Requirements Elicitation

After this lesson, you will be able to:

- Distinguish between **business goals**, **user stories**, **use cases**, **business rules**, and **table design**.
- Elicit requirements through interviews, workflow observation, form inspection, and sample data analysis; know how to ask clarifying questions when terms are ambiguous.
- Identify **entities**, **attributes**, **identifiers**, **relationships**, **cardinalities**, and **optionality** from narratives.
- Recognize **lifecycles**, **exceptions**, **concurrency**, **history**, **access permissions**, and **reporting needs** that can alter the model.
- Translate requirements into **assumptions to confirm**, **acceptance criteria**, **ER diagrams**, **data dictionaries**, and **a list of testable rules**.

A useful output is not just a neat ER diagram. It should consist of a traceable set of artifacts:

| Deliverable | Question Answered | Example |
| --- | --- | --- |
| **Goals and scope** | Who does the feature help, what problem does it solve, and what is out of scope? | Let learners enroll in or cancel open classes; payment processing is not yet included. |
| **Glossary of terms** | How do stakeholders define "course", "class", and "enrollment"? | One course can have multiple class offerings across different terms. |
| **User story / use case** | Who performs what action, and through what flow? | A learner enrolls in a class with available seats. |
| **Business rules** | What must always hold true? | At most one active enrollment per learner per class. |
| **Conceptual ERD** | What entities exist, and how do they relate? | Learner — Enrollment — ClassOffering — Course. |
| **Data dictionary** | What does each attribute mean, and is it required? | `enrollment.status` accepts the agreed set of statuses. |
| **Acceptance criteria** | How do we verify the feature meets the requirements? | A full class must reject new enrollments. |
| **Decisions and open questions** | What has been finalized, and what still needs confirmation? | Not yet decided whether to allow a waitlist. |

## 2. Start from the Business Problem, Not from Table Names

When you hear "we need a registrations table," do not treat this as a complete data modeling requirement. Ask **why** that table is needed and who actually uses the data.

For example:

- **Goal:** reduce manual enrollment entry and prevent overbooking beyond capacity.
- **Stakeholders:** learners, training staff, instructors, support team, and managers.
- **Current process:** learners submit a form; staff check an Excel sheet and then confirm.
- **Pain points:** two staff members may simultaneously see the same open seat; enrollment statistics are delayed; cancellation history is hard to trace.
- **Expected outcome:** learners immediately know whether an enrollment is accepted, and staff can look up the accurate count of active learners.

Only from there should you ask about storage. **Business goals** answer "why"; **functional requirements** answer "what the system must do"; **the data model** answers "what facts must be represented to support that."

### Stakeholders to Consult

| Group | What Can They Provide? | Guiding Questions |
| --- | --- | --- |
| **Frontline operators** | Actual steps, exceptions, manual workarounds. | "When a class is full but a learner still wants to join, how do you handle it?" |
| **Policy makers** | Rules on capacity, class cancellation, re-enrollment. | "Can a cancellation be undone? Is there a cancellation deadline?" |
| **Managers / reporting users** | Metrics, reporting cutoff times, historical needs. | "Does 'total enrollments' mean everyone who ever enrolled or currently active learners?" |
| **Engineering / operations** | Integrations, source systems, latency, permissions, data import. | "Does learner info come from the login system or do users re-enter it?" |
| **Support / audit** | Disputes, status changes, evidence to retain. | "When a dispute arises, do we need to know who cancelled and when?" |

It is not necessary to hold a large meeting for every feature. However, **asking only one person** often causes the model to miss exceptions that person rarely encounters.

## 3. Elicitation Sources and Verification Methods

Not every requirement surfaces in a single interview. Many rules live in legacy documents, forms, data, and out-of-system manual steps.

### 3.1. Structured Interviews

Start with a concrete scenario: "Tell me about the last time a learner enrolled in a nearly full class." Then ask:

1. Who requests and who approves?
2. What is the initial status?
3. What conditions must be true for the enrollment to be allowed?
4. Where does the information come from, who enters it, and who modifies it?
5. When the workflow succeeds, what data changes?
6. What happens if this step fails?
7. What are the rare but important edge cases?
8. One month later, who needs to read this data back?

Asking "**how did it happen the last time?**" is usually more useful than "what does your ideal system need?", because it uncovers actual behavior rather than high-level generalizations.

### 3.2. Observing Workflows and Existing Artifacts

You can observe staff confirming enrollments and inspect intake forms, active Excel spreadsheets, notification emails, and periodic reports. When you see a column named "Class Code", ask:

- Is the code unique across the entire center or only within one term?
- Can a class change its code?
- When the code changes, which code should historical enrollments display?
- Are hyphens and letter casing significant?

**Sample data does not prove a rule on its own.** If the current Excel sheet has no duplicate class codes, that does not mean the business prohibits duplicates in all cases. Rules must be confirmed by an authorized stakeholder.

### 3.3. Analyzing Exceptions and Cross-Checking Multiple Sources

Ask for at least one example of a **normal case**, a **boundary case**, and a **failure case**. Disagreements between two people are often valuable information:

> Staff A: "Each learner may enroll only once."
>
> Staff B: "Learners cancelling and re-enrolling happens all the time."

These two statements are not necessarily contradictory: the first may mean **at most one active enrollment**, while the second refers to **a history of multiple enrollment attempts**. Without asking clearly, the primary key design could become overly restrictive.

## 4. What Do User Stories Tell Us?

A user story is a concise description of a need from the beneficiary's perspective. A common template is:

> **As a** [role], **I want** [capability] **so that** [value delivered].

For example:

> As a **learner**, I want to **enroll in a class with available seats** so that **I can attend a suitable cohort**.

This statement is useful for discussing **who**, **wants to do what**, and **why**, but it is not enough to design keys, constraints, or transactions.

### 4.1. Separating User Stories and Acceptance Criteria

A preliminary set of acceptance criteria:

- Only **classes open for registration** accept enrollments.
- A learner must not already have an **active enrollment** for the same class to create a new enrollment.
- If the class is at capacity, the system rejects the request and displays a reason.
- When enrollment succeeds, the system records the class, learner, status, and confirmation timestamp.
- If the learner cancels, the old state remains queryable according to the history retention policy.

Even so, "at capacity" and "active" are two phrases that must be defined more precisely. Acceptance criteria only become truly testable when ambiguous terms are converted into **verifiably true/false conditions**.

### 4.2. A User Story Does Not Equal One Table

Do not create a `registrations` table just because a story contains the verb "enroll", nor a `notifications` table just because a story says "notify". Stories suggest **behavior**; business analysis is what determines whether we need to store a durable record, a status, an event, or merely produce a transient result.

For example, "display remaining seats" is usually a **derived value** computed from `capacity` and the count of active enrollments. You may not need to store a separate `remaining_seats` column unless performance/concurrency reasons and a clear synchronization mechanism justify it.

## 5. Use Cases Clarify Flows and Exceptions

User stories work well for expressing goals; **use cases** describe the detailed interaction process to achieve those goals.

### Use Case UC-01: Learner Enrolls in an Open Class

| Component | Content |
| --- | --- |
| **Goal** | Create an active enrollment for a learner in a class with available seats. |
| **Primary Actor** | Authenticated learner. |
| **Secondary Actors** | Authentication service or notification service (if applicable). |
| **Preconditions** | Learner is identified; class exists and is within the registration window. |
| **Trigger** | Learner clicks "Enroll" on the class detail page. |
| **Success Postcondition** | A new enrollment exists in active status; seat count is computed consistently. |
| **Failure Postcondition** | No new active enrollment is created; an appropriate reason is shown. |
| **Data to Record** | Learner ID, class ID, status, enrollment timestamp, and required audit info. |

**Main Flow:**

1. The learner selects an open class and submits an enrollment request.
2. The system identifies the learner from the login session.
3. The system verifies the class is still within the registration window.
4. The system verifies the learner does not already have an active enrollment in the class.
5. The system checks the seat limit according to the agreed rule.
6. The system records the new enrollment safely under concurrent requests.
7. The system returns a success result and enrollment details.

**Alternative / Exception Flows:**

- **A1 — Registration closed:** do not record enrollment; return "closed" status.
- **A2 — Class full:** do not record enrollment; return "out of seats".
- **A3 — Already enrolled:** do not create a second active record; may return the existing enrollment.
- **A4 — Two learners compete for the last seat:** only one transaction is accepted by the seat-enforcement mechanism; the other request receives an appropriate error.
- **A5 — DBMS or connection error:** ensure the write result is not left half-completed; the application must not report success without confirmation.
- **A6 — Resubmitting the same request:** need to decide an *idempotency* rule or response behavior so duplicate enrollments are not created.

At this point, we have the material to ask further about **class statuses**, **enrollment history**, **concurrent transactions**, **identifiers**, and **retry handling**. This is the real substance of entity modeling.

## 6. Defining Scope and Assumptions Before Drawing an ERD

To keep the practice exercise consistent, we choose **an illustrative MVP version** for the training center, which is not a universal truth for every platform:

| Illustrative Decision | Applicable Scope | When to Revisit? |
| --- | --- | --- |
| A single center operates the system. | No multi-organization / multi-tenant support yet. | When the platform serves multiple centers, codes and FKs may need organization scoping. |
| A course can be opened multiple times. | Separate **Course** and **ClassOffering**. | When the system only manages self-paced content without specific cohorts. |
| An open class has exactly one assigned instructor. | `class_offerings.instructor_id` is required. | When co-instructors exist or teaching assignments vary per session. |
| A new enrollment is confirmed immediately if seats are available. | No payment-pending state or waitlist. | When adding payment, seat holds, or manual approval. |
| Each learner has at most one `active` enrollment in a class at a time. | Allows keeping old `cancelled` enrollments and re-enrolling via a new record. | When status transitions must be tracked on the same record or re-enrollment is forbidden. |
| Active learner count is the count of `active` enrollments. | Does not count `cancelled` enrollments. | When adding waitlists, temporary seat holds, or paused statuses. |
| Cancelling an enrollment retains the historical record. | No immediate physical deletion. | When personal data deletion or retention policies apply. |

**Why assumptions must be written down:** skipping this step lets designers unconsciously decide on their own that "a class has one instructor," "re-enrolling creates a new row," and "full means counting all enrollments." Stakeholders then struggle to recognize that the design has silently made business decisions on their behalf.

## 7. From Narrative to a Candidate Entity List

A starting technique is to underline **nouns** in the story: learner, course, open class, instructor, enrollment, available seats, class schedule, notification. These are **hints**, not an algorithm that turns every noun into a table.

To evaluate whether a concept should become an entity, ask:

- Does it have an **identifier** or a way to distinguish individual instances?
- Does it have **attributes** of its own?
- To what extent does it exist and change **independently** of another object's attributes?
- Do stakeholders need to **query, reference, or audit the history** of it?
- Is it a **business object**, an **association with attributes**, a **value**, a **status**, or a **computed result**?

| Term Appearing | Candidate Classification | Rationale / Verification Question |
| --- | --- | --- |
| **Learner** | `Learner` entity | Has an identifier, profile, and multiple enrollments. |
| **Course** | `Course` entity | Describes curriculum content; can be opened as multiple classes. |
| **Open class** | `ClassOffering` entity | Has its own cohort, schedule, capacity, and status. |
| **Instructor** | `Instructor` entity in MVP | Has an identifier and is assigned to lead classes. |
| **Enrollment** | Associative entity `Enrollment` | Connects a learner with a class, having status, timestamps, and history. |
| **Remaining seats** | **Derived** attribute | Can be computed from capacity and `active` enrollments; if cached, must stay synchronized. |
| **Class status** | Attribute / value domain | `open`, `closed`, etc.; needs lifecycle definition. |
| **Success notification** | Usually an action outcome | Not necessarily a table; only create an entity if delivery/receipt history must be stored. |
| **Session schedule** | Potentially a `ClassSession` entity | Add only if requirements cover individual sessions, rooms, attendance, or rescheduling. |
| **Learner count report** | Query or read model | Not a separate business table by default. |

**Principle:** Nouns suggest entities; **identity, lifecycle, relationships, and storage requirements** determine the model.

### Distinguishing "Course" and "ClassOffering"

This is a very common point of confusion:

- **Course (`Course`):** the "Basic SQL" curriculum with content code `SQL101`.
- **Class offering (`ClassOffering`):** the March offering of `SQL101`, capped at 25 learners, led by Instructor A.
- **Enrollment (`Enrollment`):** Learner B joining the March offering, not merely "linked to SQL101 content."

If there is only a single `courses` table holding `capacity` and `instructor_id`, it will be difficult to represent the same curriculum running across multiple cohorts with different instructors and capacities.

## 8. Identifying Attributes, Identifiers, and Value Rules

Once candidate entities exist, ask **what each entity needs to know** and **which values represent business facts**.

For example:

| Entity | Core Attributes | Notes to Clarify |
| --- | --- | --- |
| `Learner` | `learner_id`, `display_name`, `email` | Is email required/unique? Can a person change their email? |
| `Course` | `course_id`, `code`, `title` | Is `code` unique across the whole catalog or only within a department? |
| `Instructor` | `instructor_id`, `name` | Shared account table or separate instructor identity? |
| `ClassOffering` | `class_id`, `course_id`, `instructor_id`, `capacity`, `registration_status`, `starts_at` | Which time zone applies? Can capacity change? |
| `Enrollment` | `enrollment_id`, `learner_id`, `class_id`, `status`, `registered_at`, `cancelled_at` | Is a cancellation reason needed? Is re-enrollment allowed? |

The columns above are **candidates**. Not every value needs to appear in the initial release. Tie each attribute to **a confirmed purpose** or a specific query/audit requirement.

### Technical Identifiers vs. Business Codes

`learner_id` and `class_id` are stable technical identifiers. `course.code` such as `SQL101` is a business code that may appear on the UI; codes can change per policy.

Distinguish between:

- **Primary key (`PRIMARY KEY`):** identifies a record in the table.
- **Candidate key / `UNIQUE`:** prevents duplicates within a business scope, e.g., `course.code` if confirmed unique.
- **Foreign key (`FOREIGN KEY`):** references a related entity, e.g., `class_offerings.course_id`.
- **Required attribute (`NOT NULL`):** requires a value to always be present.
- **Value domain (`CHECK` or lookup table):** e.g., `capacity > 0`, status within the allowed set.

Do not declare `UNIQUE(email)` automatically just because many apps do so; ask whether email is the unique account identifier, whether users can share an email, and what case-sensitivity rules apply.

## 9. Identifying Relationships, Cardinality, and Optionality

Verbs and verb phrases in stories often suggest **relationships**: "a course **is opened as** a class," "an instructor **teaches** a class," "a learner **enrolls in** a class."

Ask two questions for every relationship:

1. **Cardinality:** how many instances on side B can one instance on side A relate to?
2. **Optionality:** is having zero related instances allowed?

| Relationship | Illustrative Rule | Verification Needed |
| --- | --- | --- |
| `Course` → `ClassOffering` | One course has **0..N** class offerings; each class offering belongs to **exactly 1** course. | Are there standalone classes not tied to a curriculum? |
| `Instructor` → `ClassOffering` | One instructor leads **0..N** classes; each class has **exactly 1** instructor. | Are co-instructors allowed? |
| `Learner` → `Enrollment` | One learner has **0..N** enrollments; each enrollment belongs to **exactly 1** learner. | Are proxy or group enrollments allowed? |
| `ClassOffering` → `Enrollment` | One class has **0..N** enrollments; each enrollment belongs to **exactly 1** class. | Are there capacity limits and status restrictions? |

Learner–class is inherently a **many-to-many** relationship. `Enrollment` is a necessary **associative entity** because we must store the status and timestamps of that relationship itself.

### Conceptual ER Diagram of the MVP

```mermaid
erDiagram
    COURSE ||--o{ CLASS_OFFERING : "opened as"
    INSTRUCTOR ||--o{ CLASS_OFFERING : "assigned to"
    LEARNER ||--o{ ENROLLMENT : "makes"
    CLASS_OFFERING ||--o{ ENROLLMENT : "receives"

    COURSE {
        bigint course_id PK
        string code UK
        string title
    }
    INSTRUCTOR {
        bigint instructor_id PK
        string name
    }
    LEARNER {
        bigint learner_id PK
        string display_name
        string email
    }
    CLASS_OFFERING {
        bigint class_id PK
        bigint course_id FK
        bigint instructor_id FK
        int capacity
        string registration_status
        datetime starts_at
    }
    ENROLLMENT {
        bigint enrollment_id PK
        bigint class_id FK
        bigint learner_id FK
        string status
        datetime registered_at
        datetime cancelled_at
    }
```

In the diagram, `||` denotes **exactly one**, while `o{` denotes **zero or many** on the corresponding end of the relationship. This is a **preliminary conceptual/logical** version: type names like `datetime` only state "temporal data is needed," without deciding a specific DBMS physical type. The rule "at most one `active` enrollment per learner–class pair" is also not fully captured by single-column labels in the diagram; it must be written separately as an invariant.

## 10. From Relationships to Testable Business Rules

An **invariant** is a condition that must always hold across all data states accepted by the system. It needs to be stated clearly enough to be testable.

| Code | Business Rule Chosen for MVP | What Can Enforce It? |
| --- | --- | --- |
| BR-01 | Each class offering belongs to exactly one existing course. | `course_id NOT NULL` and `FOREIGN KEY`. |
| BR-02 | Each class has one existing assigned instructor. | `instructor_id NOT NULL` and `FOREIGN KEY`. |
| BR-03 | Maximum class capacity is greater than 0. | `CHECK (capacity > 0)`. |
| BR-04 | An enrollment belongs to exactly one learner and one class. | Two `NOT NULL` foreign keys. |
| BR-05 | A learner has at most one `active` enrollment for the same class. | Conditional unique constraint or DBMS-equivalent mechanism. |
| BR-06 | The number of `active` enrollments in a class does not exceed `capacity`. | Transactions and concurrency control; a single-row `CHECK` is **not sufficient**. |
| BR-07 | Only classes with status `open` accept new enrollments. | Business logic inside the same write-safe mechanism alongside status changes. |
| BR-08 | Cancelling an enrollment preserves history of who cancelled and when. | Status, timestamp, update permissions, and retention policy. |

Rules about a **single row** can often be enforced with `NOT NULL`, `CHECK`, and `UNIQUE`. Rules depending on **multiple rows or concurrent actions** (such as capacity limits) require proper transaction design.

**Do not assume:** "Checking seat availability with `SELECT COUNT(*)`" **does not by itself guarantee** preventing overbooking when two requests run concurrently. You must define a locking/seat-allocation mechanism, conditional update, or appropriate isolation level, and actually test it on the chosen DBMS.

## 11. Lifecycles and Time Can Reshape Entities

An entity is not just a list of columns. Explore **when it is created, how it transitions states, and when it ends**.

### 11.1. Class Offering Lifecycle

```mermaid
stateDiagram-v2
    [*] --> draft
    draft --> open: publish and open registration
    open --> closed: close registration
    closed --> open: reopen if policy allows
    closed --> completed: complete course
    draft --> cancelled: cancel class
    open --> cancelled: cancel class
    closed --> cancelled: cancel class
    completed --> [*]
    cancelled --> [*]
```

The diagram illustrates the expected states of `ClassOffering`. State transitions must be **confirmed by an authorized stakeholder**—for example, whether a class can be cancelled after it has started and whether cancelled classes issue refunds. Not every state requires a separate column or table; that depends on querying and historical needs.

### 11.2. Enrollment Lifecycle

The MVP illustrates two statuses: `active` and `cancelled`.

- **Create enrollment:** inserts an `Enrollment` record with `status = 'active'`.
- **Cancel:** transitions that record to `cancelled` and sets `cancelled_at`; history is preserved.
- **Re-enroll:** can create a **new** `active` record without reusing or deleting the previously cancelled record.

Under this rule, `PRIMARY KEY (learner_id, class_id)` would be **too restrictive**, because it disallows two enrollments with distinct histories. Choose `enrollment_id` as the primary key and implement a mechanism that **blocks two concurrent `active` enrollments for the same pair**.

Another business option could keep only **one row** per pair and record transitions in an event history table; which choice is right comes from asking "do we need to report on **enrollment attempts** or only the **currently effective relationship**?"

### 11.3. Instant in Time or Local Date-Time?

The narrative "class starts at 09:00 on March 20" is missing a **time zone** and calendar rule. For an event occurring at a specific location, you may need:

- Local date and time at the venue.
- Time zone identifier, e.g., `Asia/Ho_Chi_Minh`.
- Converted instant for sending reminders and ordering events, if required by the problem.

For an enrollment that already happened, `registered_at` is usually an **instant**. For a recurring weekly schedule, you may need **day of week**, **local time**, and **region/time zone**. **Do not use a single timestamp type for every temporal meaning** just for quick implementation.

## 12. From Conceptual Model to Illustrative SQL Schema

The following schema is **a minimal PostgreSQL implementation** for the stated MVP rules. It illustrates the transition from requirements to constraints, **not the only architectural pattern**.

```sql
CREATE TABLE learners (
    learner_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    display_name VARCHAR(120) NOT NULL,
    email VARCHAR(255)
);

CREATE TABLE courses (
    course_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code VARCHAR(40) NOT NULL UNIQUE,
    title VARCHAR(200) NOT NULL
);

CREATE TABLE instructors (
    instructor_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name VARCHAR(120) NOT NULL
);

CREATE TABLE class_offerings (
    class_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    course_id BIGINT NOT NULL REFERENCES courses(course_id),
    instructor_id BIGINT NOT NULL
        REFERENCES instructors(instructor_id),
    capacity INTEGER NOT NULL CHECK (capacity > 0),
    registration_status VARCHAR(12) NOT NULL
        CHECK (registration_status IN
               ('draft', 'open', 'closed', 'completed', 'cancelled')),
    starts_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE enrollments (
    enrollment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    learner_id BIGINT NOT NULL REFERENCES learners(learner_id),
    class_id BIGINT NOT NULL REFERENCES class_offerings(class_id),
    status VARCHAR(12) NOT NULL
        CHECK (status IN ('active', 'cancelled')),
    registered_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    cancelled_at TIMESTAMPTZ,

    CONSTRAINT ck_enrollment_cancelled_at CHECK (
        (status = 'active' AND cancelled_at IS NULL)
        OR
        (status = 'cancelled' AND cancelled_at IS NOT NULL)
    )
);
```

For BR-05, PostgreSQL supports a **partial unique index**:

```sql
CREATE UNIQUE INDEX uq_active_enrollment_per_class
ON enrollments (learner_id, class_id)
WHERE status = 'active';
```

This constraint allows a learner to have multiple `cancelled` records in the same class, while disallowing two `active` records for the same pair. **Not every DBMS supports PostgreSQL-style partial index syntax**; other platforms require an equivalent design.

**Limitations to understand clearly:**

- The schema **does not automatically enforce BR-06** (`active` count not exceeding `capacity`), as that requires coordinating across multiple rows and concurrent transactions.
- The schema also **does not automatically enforce BR-07** (only enrolling in `open` classes); this must be checked at the right time within a consistent write flow.
- `registration_status` does not encode all valid state transitions between statuses. State-transition logic may be needed in the application, DBMS procedures, or a dedicated mechanism.
- `email` does not yet have `UNIQUE` because the identity policy is not finalized; add the constraint once the business confirms uniqueness scope and comparison rules.
- The schema does not include sessions, payments, certificates, attendance, or notifications: they are **outside the defined MVP scope**.

This is why **requirements elicitation must occur before and during modeling**, rather than assuming SQL can infer business policy.

## 13. Distinguishing Stored Data, Derived Data, and Query Results

In interviews, users often say "we need remaining seats," "we must know how many classes a learner is taking," or "we need total enrollments."

Not every noun phrase needs a physical column.

For example, remaining seats in the MVP:

```text
remaining_seats =
    class_offerings.capacity
    - count of enrollments with status = 'active' for that class_id
```

An illustrative PostgreSQL query:

```sql
SELECT c.class_id,
       c.capacity,
       COUNT(e.enrollment_id) AS active_enrollments,
       c.capacity - COUNT(e.enrollment_id) AS remaining_seats
FROM class_offerings AS c
LEFT JOIN enrollments AS e
       ON e.class_id = c.class_id
      AND e.status = 'active'
GROUP BY c.class_id, c.capacity
ORDER BY c.class_id;
```

The condition `e.status = 'active'` is placed in `ON` so classes with zero `active` enrollments are retained. `COUNT(e.enrollment_id)` returns 0 for classes with no matching rows because it does not count `NULL`.

**However:** this query is useful for **displaying** seat counts, not sufficient as a mechanism to **safely allocate the last seat**. If real-time reservation is needed, the application/DBMS layer may need to maintain a conditionally updated counter within the same transaction, or lock and check using a tested concurrency strategy.

You can **store a materialized copy of derived data** to improve performance, but then you must answer who updates it, how retries are handled, how stale it may become, and how it is reconciled against source data.

## 14. Reporting Requirements Also Shape the Entity Model

"Tell me how many learners enrolled" can have several interpretations:

| Manager's Question | Exact Metric to Confirm |
| --- | --- |
| "How many seats are left in this class?" | `capacity` minus `active` enrollments at the time of inspection. |
| "How many learners are currently studying?" | Possibly the count of **distinct learners**, not the count of enrollment rows. |
| "How many enrollments occurred last month?" | Count of enrollment-creation events during the month, possibly including those later cancelled. |
| "What is the cancellation rate?" | Requires defining numerator, denominator, and measurement window. |
| "How many learners took SQL101?" | Counted per **class offering**, or aggregated across multiple cohorts of the same course; must avoid double-counting learners who took multiple cohorts. |

**Grain** is the level of detail represented by each row: one learner, one class offering, one enrollment attempt, or one status-change event. If the model only stores the current state of an enrollment and deletes cancelled records, reporting "total enrollments in the year" becomes difficult to compute accurately.

Therefore, before deciding whether to retain history, ask **what users will measure and count over time**. Analytical requirements can alter the OLTP model (needing sufficient business events recorded) or motivate an OLAP data warehouse in the future.

## 15. Distinguishing Functional Requirements, Data Constraints, and Non-Functional Requirements

**Functional requirements** describe what the system does, such as "allow learners to cancel an enrollment."

**Business and data constraints** describe what must remain true, such as "no two `active` enrollments for one learner in the same class."

**Non-functional requirements** describe qualities or operating conditions the system must meet, for example:

- **Performance:** the class listing page must respond within agreed thresholds under realistic load.
- **Concurrency:** multiple users racing for the last seat must not exceed capacity.
- **Security:** learners can only view their own enrollment history; only authorized staff can view other classes.
- **Privacy:** collect only necessary learner details, with retention limits and access controls.
- **Availability and recovery:** define how enrollment data recovers from service failures or lost connections.
- **Observability:** log/audit important changes without storing unnecessary secrets.
- **Integration:** determine which login system supplies learner identity and how changes synchronize.

Non-functional requirements **can alter the schema**. For example, if we must record who cancelled an enrollment, add `cancelled_by` or an audit table. If integrating multiple centers, business keys may need an `organization_id` scope. If accepting high-throughput real-time enrollments, indexes and transaction contention patterns must be considered.

## 16. Testing the Model with Counterexample Questions

An ER diagram that looks sensible for happy paths can still break on exceptions.

Try assumption-breaking questions:

1. **Two learners have the same name** — is that allowed? → Display name should not be the primary key.
2. **A learner changes their email** — does enrollment history stay linked properly? → Prefer stable IDs.
3. **The same course SQL101 opens three classes** — can three separate offerings be stored? → Distinguish `Course` from `ClassOffering`.
4. **An instructor takes leave and someone substitutes** — is a single `instructor_id` column enough? → May need an assignment table or instructor history.
5. **A learner cancels and re-enrolls** — can both events be stored? → Need appropriate keys and lifecycle modeling.
6. **A class is full, then someone cancels** — can a new request be considered? → Need to define timing and concurrency handling.
7. **Two requests compete for the last seat** — can capacity be exceeded? → Must test transactions.
8. **A course is renamed** — should last year's report show the old or new title? → Need to decide historical requirements.
9. **One person registers with two accounts** — does the system treat them as the same person? → Identity policy beyond `UNIQUE(email)`.
10. **The app serves multiple centers** — can class codes repeat across centers? → Uniqueness scope and tenant isolation.
11. **Class schedule crosses time zones** — how is the registered time interpreted? → Calendar rules, time zones, and notifications.
12. **Personal data deletion** — can statistical history still be kept? → Privacy and retention policy.

Counterexample questions help uncover 1–1 relationships mistakenly assumed instead of 1–N, unstable natural keys, or constraints that break as processes evolve.

## 17. From Acceptance Criteria to Test Scenarios

A reliable requirement should have **repeatable tests**. The *Given–When–Then* format is useful for describing conditions, actions, and outcomes.

### Scenario S1: Successful Enrollment

```gherkin
Given learner A is logged in and has no active enrollment in class L
And class L is in status open with capacity = 2
And there is currently 1 active enrollment in class L
When learner A enrolls in class L
Then the system creates a new Enrollment in status active
And the record links learner A to class L
And the active enrollment count of class L becomes 2
```

### Scenario S2: Prevent Duplicate Active Enrollment

```gherkin
Given learner A already has an active Enrollment in class L
When learner A requests to enroll in class L again
Then the system does not create a second active Enrollment for the same pair
And returns a result consistent with the duplicate-request handling policy
```

### Scenario S3: Last Seat Under Concurrency

```gherkin
Given class L is open with capacity = 1
And class L has zero active enrollments
When learners A and B submit concurrent enrollment requests
Then at most 1 new active enrollment is ultimately accepted
And at no point does the confirmed state exceed capacity
```

### Scenario S4: Cancel and Re-Enroll

```gherkin
Given learner A has an active Enrollment in class L
When learner A cancels the enrollment
Then the old Enrollment transitions to cancelled and has cancelled_at set
When learner A re-enrolls in class L while seats are available and it is open
Then a new active Enrollment is created
And the cancelled Enrollment is retained for historical purposes
```

These scenarios force the model to answer **which links exist**, **which states are allowed**, **when extra rows are created**, and **how conflicts are prevented**. They also feed directly into business, integration, and concurrency testing.

## 18. Traceability Matrix: From Narrative to Design

To avoid drawing ERDs by intuition, build a matrix linking requirements to data elements and tests.

| Requirement | Related Entities / Attributes | Expected Rule / Enforcement | Tests |
| --- | --- | --- | --- |
| US-01: learner enrolls in class | `Learner`, `ClassOffering`, `Enrollment` | Valid FKs, class open, capacity available. | S1, S3 |
| US-02: no duplicate enrollment | `Enrollment(learner_id, class_id, status)` | At most one `active` per pair. | S2 |
| US-03: allow cancellation | `Enrollment.status`, `cancelled_at` | Transition status and preserve history. | S4 |
| US-04: staff view remaining seats | `ClassOffering.capacity`, `active Enrollment` count | Computed per agreed rule; excludes cancelled enrollments. | Tests with 0, 1, and many enrollments |
| US-05: multiple classes per course | `Course`, `ClassOffering.course_id` | 1–N relationship. | Two classes sharing `course_id` |
| US-06: assign instructor | `Instructor`, `ClassOffering.instructor_id` | MVP: one instructor per class. | Nonexistent FK and reassignment |

The matrix does not need to be long or use a special tool. Its value is that **when business requirements change, we know which tables, rules, and tests to revisit**.

## 19. Decision Log and Open Questions

Do not leave assumptions scattered across chat messages or solely inside the designer's head. A short decision log helps the whole team distinguish **confirmed**, **assumed**, and **unresolved** items.

| ID | Issue | Illustrative Decision / Status | Owner to Confirm |
| --- | --- | --- | --- |
| D-01 | Is Course different from ClassOffering? | Chose to separate `Course` and `ClassOffering` for MVP. | Training Manager |
| D-02 | Cancel then re-enroll? | Retain old attempt and create a new record when eligible. | Operations |
| D-03 | How are seats counted? | Count `active` enrollments. | Class Policy Lead |
| D-04 | Multiple instructors per class? | Temporarily assuming one lead instructor; **co-teaching unconfirmed**. | Instructor Coordinator |
| D-05 | Is email unique? | **Unconfirmed**; not enforcing `UNIQUE` yet. | Account Management |
| D-06 | Waitlist when full? | Out of MVP scope; decide before next phase. | Product Manager |
| D-07 | Prepayment before accepting enrollment? | Out of MVP scope; if added, requires separate payment/hold states. | Finance, Product |
| D-08 | Multiple centers / tenants? | MVP assumes a single center. | Architect / Operations |

**This is an illustrative lesson log**, not a set of decisions approved by an actual training center.

When two stakeholders give conflicting rules, do not silently pick whichever answer is convenient for SQL. Record the discrepancy, ask the authorized owner to decide, and update **stories, use cases, ERD, DDL, and tests** together.

## 20. Practical Workflow for a New Requirement

You can apply the following ten-step workflow to begin entity modeling from an unclear feature:

1. **Define the goal:** what problem does the feature solve, whom does it serve, and how is success measured?
2. **Define the scope:** what is included in this release, and what is excluded?
3. **List stakeholders:** who executes, who sets policy, who consumes reports, who operates?
4. **Collect concrete examples:** happy paths, failures, boundary cases, and sample data.
5. **Write user stories / use cases:** state goals, preconditions, main flows, exceptions, and postconditions.
6. **Clarify terminology:** build a glossary and avoid using one word for two different objects.
7. **List entities / attributes / relationships:** evaluate identity, lifecycle, cardinality, and optionality.
8. **Write invariants and history decisions:** define uniqueness scope, FKs, statuses, and concurrency needs.
9. **Draft the ERD, data model, and test scenarios:** review outputs with domain experts.
10. **Maintain the traceability matrix and decision log:** update on feedback; do not let design outpace confirmation.

### Pre-Freeze Checklist

- [ ] Each entity has a **distinct meaning** and clear identification method.
- [ ] Easily confused terms are defined (e.g., "course" vs. "open class").
- [ ] Every relationship has confirmed **cardinality** and **optionality**.
- [ ] **Uniqueness** rules have clear scope: system-wide, per organization, or per relationship.
- [ ] Attributes are classified as **required**, **nullable**, or **derived**.
- [ ] Cases for **cancellation, re-enrollment, data changes, and soft deletion** have been discussed.
- [ ] **Multi-row or concurrent** rules are captured as explicit requirements.
- [ ] Needs for **history, time handling, reporting, and access control** have been reviewed.
- [ ] At least one **failure/boundary case** exists for each important rule.
- [ ] Unconfirmed decisions are marked as **assumptions or open questions**.

## 21. Applied Exercises

### Exercise 1 — Which Nouns Should Become Entities?

A library says: "Readers borrow books, have due dates, and can renew loans." List candidate entities.

**Hint:** `Reader`, `BookCopy` (the specific physical copy, if individual copies are loaned), `Loan` with borrow date, due date, and status. "Due date" is an **attribute of the loan**, not an entity by default. Ask the library how they manage "book titles" separately from "book copies."

### Exercise 2 — Clarifying an Underspecified Rule

Requirement: "Each learner can enroll only once." Write three follow-up questions.

**Hint:** "Once per **class** or per **course**?"; "If they cancel, can they re-enroll?"; "Do we need to keep history of past enrollment attempts?". The answers decide between a composite key versus an event/attempt ID plus a conditional unique constraint.

### Exercise 3 — Modeling Class Offerings

A curriculum `DB101` opens in March and June with two different instructors. Why might a single `courses` table with `capacity` and `instructor_id` be insufficient?

**Hint:** Capacity and assigned instructor belong to **each class offering**, not necessarily to the course content itself. `Course` and `ClassOffering` should be separated via a 1–N relationship.

### Exercise 4 — Finding Missing Acceptance Criteria

Story: "As a learner, I want to enroll in a class with available seats." Add one criterion for status and one for concurrency.

**Hint:** Only classes in `open` status accept enrollments; two requests competing for the last seat must not let active enrollments exceed `capacity`.

### Exercise 5 — Choosing the Right Constraint

Schema has `enrollments(enrollment_id, learner_id, class_id, status)`. The system must keep multiple `cancelled` records but allow only one `active` record per learner–class pair. Should you add `UNIQUE(learner_id, class_id)`?

**Hint:** No, because that constraint blocks re-enrollment history. You need a **status-conditional** uniqueness policy or an alternative history-storage model, depending on the DBMS.

### Exercise 6 — Asking the Right Questions for Reporting

A manager says: "I need the count of learners who took SQL101 this year." What should you clarify before writing `COUNT(*)`?

**Hint:** Aggregate across multiple class offerings? Does one person taking it twice count as two? Include cancelled, completed, or all enrollments? Use the year of enrollment date or class start date? All of these affect the grain and filter conditions.

### Exercise 7 — Identifying Non-Functional Requirements

The enrollment system works fine when tested by one user, but overbooks when 100 users enroll concurrently. Is this just a UI bug?

**Hint:** No. This is a **business integrity issue under concurrent access**. You must add acceptance criteria, design safe transactions/seat allocation, and test with concurrent requests.

### Exercise 8 — Tracing a Business Change

The center decides to allow a class to have **multiple instructors**, each leading different sessions. Which artifacts need to be reviewed?

**Hint:** Cardinality rules, the `Instructor`–`ClassOffering` model, potentially adding `TeachingAssignment` or `ClassSession`, columns/FKs, instructor-assignment use cases, and tests. Do not just change a single column in the ERD.

---

**Key Takeaway:** Good entity modeling starts with **the right business questions**, not `CREATE TABLE`. User stories clarify **goals**, use cases clarify **flows and exceptions**, business rules define **invariants**, and ERDs with data dictionaries express **what facts must be stored and how they relate**. Unconfirmed assumptions must be documented explicitly; requirements around history, concurrency, security, and reporting must be examined before locking down the schema design.
