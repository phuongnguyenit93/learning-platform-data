# Distinguishing Entities, Descriptive Values, and Business Events

## 1. One Scenario, Three Kinds of Information

Consider an online training platform. Learner **An** enrolls in the **Basic SQL** course; the tuition fee at enrollment time is **450,000 VND**. An submits a quiz and is initially graded **0 points**, after which the instructor discovers a grading mistake and corrects it to **80 points**. Finally, An completes the course.

When storing this story in a database, there are three kinds of information that should not be conflated:

- **Entity:** *An*, *the Basic SQL course*, and *An's specific enrollment in that course* are things the system must identify, reference, and manage over time.
- **Descriptive value / attribute:** the name "An", the course title, the amount 450,000 VND, and the score 0 or 80 are information **describing** an object or a transaction. A value has its own meaning, yet typically does not require an independent identity like a learner does.
- **Business event:** *An enrolled*, *a score was recorded*, *the score was corrected*, and *the course was completed* are **things that happened** at specific points in time.

This topic belongs to the **Entity Modeling** chapter in the **DATABASE_FUNDAMENTALS** module. Distinguishing these concepts accurately helps determine tables, keys, constraints, relationships, how history is stored, and how SQL aggregations are written. It also helps avoid two common mistakes: treating every noun as an independent table, and assuming a single current-status column is enough to explain the entire history.

**Learning Objectives:** After this lesson, learners can identify entities and their identities; distinguish simple values, value objects, and entities; recognize events worth storing; design relational schemas to store both state and history; and explain trade-offs in consistency, normalization, and concurrent access.

## 2. Conceptual Overview: "Who/What Is It?", "What Does It Have?", "What Happened?"

The three questions below are the fastest way to begin:

| Information Type | Core Question | Examples | What Usually Needs to Be Stored? |
| --- | --- | --- | --- |
| **Entity** | **Who/what is this object, even if its attributes change?** | Learner, course, an enrollment | Stable identifier, attributes, links, status/lifecycle |
| **Descriptive value** | **What characteristics or values does the object have?** | Full name, email, score, tuition fee, address | Data type, unit, domain constraints; may span multiple columns |
| **Business event** | **What happened, when, and involving whom/what?** | Enrolled, score recorded, score corrected, completed | Event ID, type, related entity, timestamp, payload for that occurrence |

An entity can **change state** across multiple events. An event can carry **descriptive values** captured at the time it occurred.

```mermaid
flowchart LR
    E["ENTITY<br/>Enrollment #1001"]
    V["DESCRIPTIVE VALUE<br/>Score 80; Fee 450,000 VND"]
    S["EVENT<br/>Score corrected to 80"]
    V -->|"describes state / locked-in info"| E
    S -->|"relates to"| E
    S -->|"carries new value"| V
```

**Terminology Note:** In relational theory, *relation* has a specific mathematical meaning, whereas here an "entity" is an object the business wants to track. An entity often maps to a row in a table, though the two concepts are not strictly identical: one entity may span multiple tables, and a table may also store values, relationships, or events.

## 3. Entities: Identity Matters More Than Current Values

### 3.1. Criteria for Recognizing an Entity

An **entity** has an identity the system cares about, relatively independent of its descriptive values. Ask:

> If several attributes change, are we still talking about **the same object**?

For example, learner An changes email from `an.old@example.com` to `an.new@example.com`. The system must still recognize this as **the same learner**, not a new person. Learner identity should not depend on a mutable email.

Similarly, a course whose title changes from "SQL Foundations" to "Introduction to SQL" may still be **the same course**, unless the system intentionally creates a new course version. That depends on a business decision, not merely string similarity between names.

An entity typically has:

- **Identity:** learner ID, course ID, enrollment ID.
- **Current attributes:** name, email, title, status.
- **Lifecycle:** created, updated, suspended, completed, or terminated.
- **Relationships:** a learner has enrollments; an enrollment belongs to a course.
- **Integrity rules:** IDs must be unique; links must be valid; state transitions must be controlled.

### 3.2. Business Identity and Primary Key Are Not the Same Concept

In SQL, a `PRIMARY KEY` uniquely identifies a row. It is a **tool for representing identity**, not the sole reason to call a concept an entity.

For example:

```sql
CREATE TABLE learners (
    learner_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name  TEXT NOT NULL,
    email      TEXT NOT NULL UNIQUE
);
```

- `learner_id` is a technical primary key, stable for referencing.
- `email` is a descriptive value with a uniqueness rule, and **should not be assumed to be an immutable identity**.
- `full_name` can change without turning the learner into a different entity.

Conversely, simply assigning an ID to a piece of data does not instantly turn that data into a **business entity**. For instance, a system may assign an ID to each grade-entry record for tracking; the score `80` itself remains a **value**, while the act of recording the score can be modeled as an **event**.

### 3.3. An Entity Can Arise from a Relationship Between Other Entities

Suppose An enrolls in the SQL course in term `2026-FALL`. Initially one might think "enrollment" is just a many-to-many link between `learners` and `courses`.

However, if the enrollment has **a start date, agreed tuition fee, status, final score, and the possibility of retaking**, it must be managed over time. In that case, **enrollment** is an **associative entity**.

```mermaid
erDiagram
    LEARNERS ||--o{ ENROLLMENTS : "has"
    COURSES ||--o{ ENROLLMENTS : "enrolled via"
    LEARNERS {
        bigint learner_id PK
        text full_name
        text email
    }
    COURSES {
        bigint course_id PK
        text title
        bigint current_fee_vnd
    }
    ENROLLMENTS {
        bigint enrollment_id PK
        bigint learner_id FK
        bigint course_id FK
        text term_code
        text status
        bigint agreed_fee_vnd
    }
```

A learner can have many enrollments; a course can be enrolled in by many learners. `ENROLLMENTS` holds attributes **of the enrollment itself**, such as the agreed fee. If the learner retakes the course in another term, that may be a **separate enrollment**, even though it involves the same learner and course.

**Subtle distinction:** An "enrollment" is an entity with a lifecycle; "enrolled at 09:00" is the **event that created or changed that enrollment**. The two are closely related, yet answer different questions.

## 4. Descriptive Values: Characteristics Without Inherent Separate Identity

### 4.1. Attributes and Simple Values

An **attribute** describes a characteristic; a **value** is the content of that attribute at a given time.

For example:

| Attribute | Example Value | Suitable Type / Constraint |
| --- | --- | --- |
| `learners.full_name` | "An" | `TEXT NOT NULL`, non-blank check per business rules |
| `learners.email` | `an@example.com` | `TEXT`, validated and normalized per policy |
| `courses.current_fee_vnd` | `500000` | `BIGINT NOT NULL CHECK (current_fee_vnd >= 0)` |
| `enrollments.agreed_fee_vnd` | `450000` | `BIGINT NOT NULL CHECK (agreed_fee_vnd >= 0)` |
| `enrollments.final_score` | `80.00` | `NUMERIC(5,2)`, bounded between 0 and 100; nullable |
| `enrollments.status` | `COMPLETED` | Finite value domain |

Both 500,000 VND and 450,000 VND are monetary amounts, yet **their meanings differ**:

- `current_fee_vnd` describes the course's currently listed tuition fee.
- `agreed_fee_vnd` is the **locked-in value for a specific enrollment**.

Changing the current fee to 550,000 VND **should not automatically alter** the fee An agreed to earlier. A value may be stored in multiple places **intentionally to preserve history**, provided the system clearly documents which point in time each field reflects.

### 4.2. Being a Value Does Not Mean "No Validation Needed"

Descriptive values must have clear **domains and units**:

- Scores must fall within 0–100 if that grading scale is used.
- `score = 0` is a known score, **distinct from** `score IS NULL` (not yet graded / not applicable depending on policy).
- Tuition is in whole VND in this example; if multiple currencies are supported, **currency code** and monetary handling rules must be stored.
- Event timestamps should use an appropriate temporal type with clear time zone semantics; do not treat a display string as a canonical timestamp.

For example:

```sql
final_score NUMERIC(5,2)
    CHECK (final_score BETWEEN 0 AND 100)
```

This constraint allows `NULL`. If "not yet graded" is a valid state, that may be appropriate; if every record must have a score, add `NOT NULL`.

### 4.3. Value Objects

In domain analysis, some values consist of **multiple combined attributes** yet still lack an independent identity to track. For example, a **shipping address**:

```text
ShippingAddress:
    recipient_name = "Nguyễn An"
    street         = "12 Lê Lợi"
    city           = "Đà Nẵng"
    country_code   = "VN"
```

If two addresses with identical descriptive components are considered **equivalent values** under business rules, there is no need to create an entity "address #7" solely to assign an identity. In a relational database, the components can be stored across multiple columns or an auxiliary table; the choice of physical storage **does not itself change the conceptual nature**.

Another example is **Money**, consisting of `amount` and `currency`. Two numbers `100` in `VND` and `USD` are not equivalent. Hence many systems model **monetary values with units** rather than passing around unitless numbers.

### 4.4. When Does a "Value" Become an "Entity"?

The boundary is determined by **how the business needs to manage it**.

For instance, a shipping address at checkout may be a **value snapshot** owned by the order. However, if an operations team manages **delivery hubs** with IDs, managers, maintenance history, and warehouse codes, each hub may be an **entity**. Two hubs sharing identical street text could still be two distinct objects to differentiate.

Ask yourself:

1. Do multiple places need to reference **this exact object**?
2. Does it have an independent lifecycle (created/deleted/status-changed)?
3. Can two objects have **identical descriptive values** yet still need to be distinguished by the business?
4. If its descriptive values change, must its identity remain unchanged?

If the answers are mostly **yes**, it is more likely an entity. If the system only cares about **the value content**, it is likely an attribute or value object.

**Do not equate:** "has its own table" ≠ "must be an entity"; "has no ID" ≠ "cannot be an entity." Conceptual models and physical structures are related, not identical.

## 5. Business Events: A Fact That Has Occurred

### 5.1. Signs of a Business Event

A **business event** records that **something meaningful has happened**. Event names should express completed facts, for example:

- `EnrollmentActivated` — enrollment has been activated.
- `ScoreRecorded` — score has been recorded.
- `ScoreCorrected` — score has been corrected.
- `CourseCompleted` — learner has completed the course.
- `PaymentCaptured` — payment has been successfully captured.

An event typically answers:

- **What happened?** Event type.
- **To whom/what?** Related entity, e.g., `enrollment_id`.
- **When did it happen?** `occurred_at`.
- **When did the system learn of it?** `recorded_at`, if late arrival is possible.
- **Relevant values?** Old/new score, amount, source state.
- **Source / event identifier?** Helps with traceability and deduplication during integration.

Example:

```text
event_id        = 502
event_type      = "ScoreCorrected"
enrollment_id   = 1001
old_score       = 0
new_score       = 80
occurred_at     = "2026-12-04T08:30:00+07:00"
recorded_at     = "2026-12-04T08:31:12+07:00"
reason          = "Fix grading error"
```

This is an illustrative event payload; in the SQL section below, we use a minimal schema storing only **the new score value** and note details.

### 5.2. Events vs. Commands

These two statements are not synonymous:

- **"Enroll An in the SQL course"** is a **request / command**. A command can be rejected due to full capacity, closed course, or duplicate enrollment.
- **"An has been successfully enrolled"** is an **event**. It must reflect a change already accepted by the workflow.

```mermaid
flowchart LR
    C["Command: Enroll in course"] --> V{"Check permissions,<br/>conditions, and constraints"}
    V -->|"Invalid"| R["Reject / return error"]
    V -->|"Valid"| W["Write enrollment"]
    W --> S["Event: Enrollment activated"]
    S --> P["Reporting / notification / downstream processing"]
```

Do not emit `EnrollmentActivated` as an accomplished fact **before** the mandatory write step is confirmed. In distributed systems, publishing events to a message broker may require a **transactional outbox**, idempotency, and retry handling to prevent the DBMS state and notification systems from drifting out of sync.

### 5.3. Events vs. Current State

At the final point in time:

```text
Enrollment #1001:
    status      = "COMPLETED"
    final_score = 80
```

This is the **current state**. It cannot fully answer questions like:

- When was An given a 0?
- Why was the score changed?
- How many times did the score change?
- When did the learner complete the course?

A sequence of events explains that history:

```mermaid
flowchart LR
    A["Dec 01<br/>Enrollment activated"]
    B["Dec 03<br/>Score 0 recorded"]
    C["Dec 04<br/>Score corrected to 80"]
    D["Dec 05<br/>Course completed"]
    A --> B --> C --> D
```

A system can store **both current state and event history**: state supports fast lookups, while events support traceability/reconciliation. Keeping only state may lose past details. Keeping only events may require reading and folding many events per defined rules to derive current state.

**Having an events table does not automatically mean event sourcing.** Event sourcing is an architectural choice where the event stream serves as the source of truth to reconstruct state according to designed rules. An ordinary relational system can still record business events for auditing or reconciliation without adopting event sourcing.

### 5.4. Events vs. Technical Logs

| Record Type | Example | Purpose |
| --- | --- | --- |
| **Business event** | "Score for enrollment 1001 was corrected to 80" | Meaningful domain fact for the learning workflow |
| **Technical log** | "HTTP POST /grade returned 200" | Supports observability, diagnostics, and operations |
| **Audit trail** | "Staff account X changed score column from 0 to 80" | Records change actions, potentially for compliance auditing |
| **State** | `final_score = 80` | Current value of the enrollment |

These records may relate to each other, yet serve different goals. A successful HTTP request is **not absolute proof** that grading completed accurately in business terms. A `ScoreCorrected` event may include actor and reason, without necessarily replacing full technical or legal audit trails.

## 6. Quick Classification Exercise Before Creating Tables

Distinguish concepts within the same learning domain:

| Concept | Typically Appropriate Classification | Why? |
| --- | --- | --- |
| A specific learner | **Entity** | Has independent identity and history |
| A learner's full name | **Descriptive value** | Can change without creating a new learner |
| A course with its own code | **Entity** | Managed and referenced over time |
| Course title | **Descriptive value** | Attribute of the course |
| Enrollment in a specific term | **Associative entity** | Has lifecycle, status, locked fee |
| Committed tuition fee | **Transaction value** | Describes terms of a specific enrollment |
| Score 0 or 80 | **Value** | Information requiring domain validation |
| "Score was recorded as 0" | **Event** | Fact that occurred at a specific time |
| "Score was corrected to 80" | **Event** | Needs to capture a historical change |
| `status = 'COMPLETED'` | **Current state** | Indicates what stage the object is currently in |
| "Course completed on Dec 05" | **Event** | Marks an occurrence milestone |
| Webhook token from payment gateway | **Event-source identifier value** | Used for deduplication; not the event itself |
| Information about a payment attempt | Model-dependent: **transaction/entity** with lifecycle plus **capture/refund events** | Requires clarifying business questions and number of attempts |

**Tip:** Do not rely solely on parts of speech. The word "enrollment" can refer to an **existing enrollment record**, an **enrollment command**, or a **successful enrollment event**. Read the full sentence and ask what the system must answer.

## 7. From Conceptual Model to SQL Schema

The PostgreSQL example below represents three layers:

1. **Entity** tables: `learners`, `courses`, and `enrollments`.
2. **Descriptive value** columns: name, email, fee, score, status.
3. **Business event** table: `enrollment_events`.

### 7.1. Defining Entity Tables

```sql
CREATE TABLE learners (
    learner_id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    full_name  TEXT NOT NULL
               CHECK (length(btrim(full_name)) > 0),
    email      TEXT NOT NULL UNIQUE
);

CREATE TABLE courses (
    course_id       BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    title           TEXT NOT NULL,
    current_fee_vnd BIGINT NOT NULL
                    CHECK (current_fee_vnd >= 0)
);

CREATE TABLE enrollments (
    enrollment_id  BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    learner_id     BIGINT NOT NULL
                   REFERENCES learners(learner_id),
    course_id      BIGINT NOT NULL
                   REFERENCES courses(course_id),
    term_code      TEXT NOT NULL,
    status         TEXT NOT NULL
                   CHECK (status IN (
                       'PENDING', 'ACTIVE', 'COMPLETED', 'CANCELLED'
                   )),
    agreed_fee_vnd BIGINT NOT NULL
                   CHECK (agreed_fee_vnd >= 0),
    final_score    NUMERIC(5, 2)
                   CHECK (final_score BETWEEN 0 AND 100),
    created_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (learner_id, course_id, term_code)
);
```

Explanation:

- `learner_id` and `course_id` identify two entities with separate lifecycles.
- `enrollment_id` identifies a **specific enrollment**.
- `learner_id` and `course_id` in `enrollments` are **foreign keys** protecting link validity.
- `UNIQUE (learner_id, course_id, term_code)` expresses a **business assumption**: each learner enrolls in a course at most once per term. If retaking **multiple times within the same term** is permitted, the uniqueness rule must change (e.g., adding an attempt number).
- `agreed_fee_vnd` is the agreed price, separate from `current_fee_vnd`.
- `final_score` allows `NULL` when ungraded; `0` remains a valid score.
- `status` answers the **current** status, without automatically preserving transition history.

**Example limitations:** `UNIQUE(email)` does not automatically handle case differences or email normalization per custom policies; email verification requires a separate workflow. These constraints also do not enforce full state transitions such as `PENDING → ACTIVE → COMPLETED`.

### 7.2. Defining the Event Table

```sql
CREATE TABLE enrollment_events (
    event_id       BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    event_key      TEXT NOT NULL UNIQUE,
    enrollment_id  BIGINT NOT NULL
                   REFERENCES enrollments(enrollment_id),
    event_type     TEXT NOT NULL
                   CHECK (event_type IN (
                       'ACTIVATED',
                       'SCORE_RECORDED',
                       'SCORE_CORRECTED',
                       'COMPLETED',
                       'CANCELLED'
                   )),
    score_value    NUMERIC(5, 2)
                   CHECK (score_value BETWEEN 0 AND 100),
    occurred_at    TIMESTAMPTZ NOT NULL,
    recorded_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    note           TEXT,
    CONSTRAINT event_score_rule
        CHECK (
            (
                event_type IN ('SCORE_RECORDED', 'SCORE_CORRECTED')
                AND score_value IS NOT NULL
            )
            OR
            (
                event_type NOT IN ('SCORE_RECORDED', 'SCORE_CORRECTED')
                AND score_value IS NULL
            )
        )
);
```

| Field | Role |
| --- | --- |
| `event_id` | Distinct identifier of the event record |
| `event_key` | Source or application-generated event key with `UNIQUE` to help prevent duplicate processing |
| `enrollment_id` | Links the event to the enrollment it concerns |
| `event_type` | What happened |
| `score_value` | The **new** value for score-recording/correction events; not an entity |
| `occurred_at` | Business timestamp when the event occurred |
| `recorded_at` | System timestamp when recorded |
| `note` | Note/reason if required by the business |

`event_id` is the ID **of the event record**. Giving an event its own ID for traceability or deduplication **does not turn the score 80 into an entity**. Data nature depends on its meaning.

The `event_score_rule` constraint ensures score-recording/correction events carry a new value, but **does not check** the previous score, valid ordering, instructor permissions, or whether `COMPLETED` occurs only after course requirements are met. Those requirements need additional logic.

### 7.3. Complete Relational Diagram

```mermaid
erDiagram
    LEARNERS ||--o{ ENROLLMENTS : "enrolls"
    COURSES ||--o{ ENROLLMENTS : "enrolled in"
    ENROLLMENTS ||--o{ ENROLLMENT_EVENTS : "emits"
    ENROLLMENTS {
        bigint enrollment_id PK
        bigint learner_id FK
        bigint course_id FK
        text status
        bigint agreed_fee_vnd
        numeric final_score
    }
    ENROLLMENT_EVENTS {
        bigint event_id PK
        text event_key UK
        bigint enrollment_id FK
        text event_type
        numeric score_value
        timestamptz occurred_at
    }
```

The `enrollment_events` table is a **one enrollment – many events** relationship. Do not add `last_event_1`, `last_event_2`, `last_event_3` columns to the enrollment table: if the number of events grows over time, a dedicated event table is a much more flexible design.

### 7.4. Inserting Data to Observe History and State

In a fresh test environment, insert explicit IDs for easy tracking:

```sql
INSERT INTO learners (learner_id, full_name, email)
VALUES (1, 'An', 'an@example.com');

INSERT INTO courses (course_id, title, current_fee_vnd)
VALUES (101, 'Basic SQL', 500000);

INSERT INTO enrollments (
    enrollment_id, learner_id, course_id,
    term_code, status, agreed_fee_vnd, final_score
) VALUES (
    1001, 1, 101,
    '2026-FALL', 'ACTIVE', 450000, NULL
);
```

To simulate a history that has already occurred, insert the following test events and bring the enrollment record to its **final state** within the same transaction:

```sql
BEGIN;

INSERT INTO enrollment_events (
    event_key, enrollment_id, event_type,
    score_value, occurred_at, note
) VALUES
    (
        'demo/1001/activated', 1001, 'ACTIVATED',
        NULL, TIMESTAMPTZ '2026-12-01 09:00:00+07',
        'Enrollment activated'
    ),
    (
        'demo/1001/score-first', 1001, 'SCORE_RECORDED',
        0, TIMESTAMPTZ '2026-12-03 17:00:00+07',
        'Initial score recorded'
    ),
    (
        'demo/1001/score-corrected', 1001, 'SCORE_CORRECTED',
        80, TIMESTAMPTZ '2026-12-04 08:30:00+07',
        'Fix grading error'
    ),
    (
        'demo/1001/completed', 1001, 'COMPLETED',
        NULL, TIMESTAMPTZ '2026-12-05 10:00:00+07',
        'Course completed'
    );

UPDATE enrollments
SET status = 'COMPLETED',
    final_score = 80
WHERE enrollment_id = 1001;

COMMIT;
```

The snippet above only **seeds sample history**. In production, events must be recorded step-by-step as **each business action is actually confirmed**, not generated all at once for future steps. Also, because `GENERATED BY DEFAULT AS IDENTITY` was used with explicit IDs for illustration, real systems should use properly generated IDs (e.g., `INSERT ... RETURNING`) and manage sequences if data is imported manually.

**Final State:**

| enrollment_id | learner_id | course_id | status | agreed_fee_vnd | final_score |
| ---: | ---: | ---: | --- | ---: | ---: |
| 1001 | 1 | 101 | COMPLETED | 450000 | 80 |

**Milestones That Occurred:**

| Vietnam Time | event_type | score_value | Interpretation |
| --- | --- | ---: | --- |
| 2026-12-01 09:00 | ACTIVATED | NULL | Enrollment activated |
| 2026-12-03 17:00 | SCORE_RECORDED | 0 | Score 0 recorded |
| 2026-12-04 08:30 | SCORE_CORRECTED | 80 | Corrected to score 80 |
| 2026-12-05 10:00 | COMPLETED | NULL | Course completed |

The `enrollments` row does not need to keep `final_score = 0` forever. If traceability is required, the value `0` **is preserved in the historical event**; the current record reflects `80`. This is different from accidental duplication.

## 8. Querying When You Know Which Information Type You Need

### 8.1. "What Is An Currently Studying?" — Querying Entities and State

```sql
SELECT
    e.enrollment_id,
    l.full_name,
    c.title AS course_title,
    e.term_code,
    e.status,
    e.agreed_fee_vnd,
    e.final_score
FROM enrollments AS e
JOIN learners AS l
  ON l.learner_id = e.learner_id
JOIN courses AS c
  ON c.course_id = e.course_id
WHERE e.learner_id = 1
ORDER BY e.enrollment_id;
```

This is a question about **existing enrollments and their current state**. There is no need to scan the entire event table to read the current score if `final_score` is consistently updated by design.

### 8.2. "How Did An's Score Change?" — Querying Events

```sql
SELECT
    event_id,
    event_type,
    score_value,
    occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh'
        AS occurred_at_vietnam,
    note
FROM enrollment_events
WHERE enrollment_id = 1001
ORDER BY occurred_at, event_id;
```

This is a historical question. The query shows both **SCORE_RECORDED = 0** and **SCORE_CORRECTED = 80**. Reading only `final_score` in `enrollments` cannot reveal the correction from 0 to 80.

**Be careful with ordering:** sorting by `occurred_at` works well when viewing by business time. If events arrive late, are written from multiple sources, or source clocks are skewed, dedicated ordering rules and versions are needed whenever **strict total ordering** affects state reconstruction. Auto-generated `event_id` does not automatically prove one event occurred before another.

### 8.3. "How Many Score Recordings/Corrections Happened Each Day?" — Aggregating Events

```sql
SELECT
    DATE(occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh')
        AS event_date,
    COUNT(*) FILTER (WHERE event_type = 'SCORE_RECORDED')
        AS scores_recorded,
    COUNT(*) FILTER (WHERE event_type = 'SCORE_CORRECTED')
        AS scores_corrected
FROM enrollment_events
GROUP BY DATE(occurred_at AT TIME ZONE 'Asia/Ho_Chi_Minh')
ORDER BY event_date;
```

| event_date | scores_recorded | scores_corrected |
| --- | ---: | ---: |
| 2026-12-01 | 0 | 0 |
| 2026-12-03 | 1 | 0 |
| 2026-12-04 | 0 | 1 |
| 2026-12-05 | 0 | 0 |

Days with zero events at all **do not appear** in the result; the rows above appear because other event types occurred on those days. If a table covering every day in a date range is needed, use a calendar table or generate a date series per your DBMS and join it with the aggregated result.

### 8.4. "How Many People Are Enrolled?" — Count Entities, Not Events

Joining `enrollments` with `enrollment_events` produces **one row per event**, not one row per enrollment. For instance, enrollment 1001 has four events, so:

```sql
SELECT COUNT(e.enrollment_id) AS misleading_count
FROM enrollments AS e
JOIN enrollment_events AS ev
  ON ev.enrollment_id = e.enrollment_id
WHERE e.enrollment_id = 1001;
-- 4: row count after JOIN, NOT 4 enrollments.
```

Counting enrollments accurately:

```sql
SELECT COUNT(*) AS enrollment_count
FROM enrollments
WHERE course_id = 101;
-- 1
```

If you need to count enrolled learners in a system allowing multiple enrollments, use `COUNT(DISTINCT learner_id)` with appropriate filters; that is **learner count**, distinct from enrollment count and event count.

This is why design must clarify **grain**: does each row represent **one entity**, **one measured value**, or **one occurrence**? Choosing the wrong grain corrupts statistics even when the SQL syntax is valid.

## 9. From Business Requirements to Model: A Six-Step Process

When facing a new problem, avoid jumping directly from nouns in the requirements doc to a list of tables. You can follow six steps:

### Step 1 — Write Down the Questions the System Must Answer

For example:

- Who is this learner and which courses are they taking?
- What tuition fee was agreed upon at enrollment?
- When was the most recent score correction, and why?
- Does the monthly score-correction count report need to stay separate from learner headcount?

These questions identify **entities, values to store, and events to record**.

### Step 2 — List Identities and Lifecycles

Find objects that persist even when attributes change: learner, course, enrollment. Ask when each object is created, when it ends, and whether it can occur multiple times in the same context.

Do not pick IDs just for short column names. Identify the **actual business unit that must be distinguished** first.

### Step 3 — Define Descriptive Values and Valid Domains

For example, non-negative tuition, score from 0 to 100, email validated by policy, status from an allowed list. Distinguish current prices from prices **at commitment time**.

If a value has multiple parts that lose meaning when separated (such as amount + currency), consider modeling it as a **value object** instead of unrelated loose fields.

### Step 4 — Identify Events Whose History Must Be Kept

List meaningful past-tense statements: "enrolled," "score corrected," "completed." For each event, clarify which **entity** it attaches to, which **values at occurrence time** it carries, and whether both occurred and recorded timestamps are needed.

Do not turn **every technical action** into a business event. Store only events meaningful for traceability, reporting, coordination, or auditing; avoid collecting unnecessary personal data.

### Step 5 — Map to Tables and Constraints

- Entities with identity → tables with an appropriate `PRIMARY KEY`.
- Attributes and values → typed columns with `NOT NULL`, `CHECK`, and `UNIQUE` where needed.
- Relationships between entities → `FOREIGN KEY`, or associative entities for M–N and relationships with attributes.
- Queryable event history → event table with ID, foreign key reference, timestamps, and payload values.
- Cross-row and multi-step conditions → transactions and concurrency control; do not assume a single-row `CHECK` can enforce every rule.

### Step 6 — Validate with Queries and Change Scenarios

Test scenarios: email change; course title/fee change; learner retake; instructor correcting a score twice; duplicate webhook delivery; an event that occurred yesterday arriving today. A solid model cleanly explains **which record retains its identity, which value changes, and which event must be recorded**.

## 10. Tricky Boundaries: Not Always Immediately Obvious

### 10.1. Address: Value or Entity?

- **Shipping address at order time:** usually a **locked-in value** belonging to the order, stored as recipient/street/city fields.
- **Managed warehouse / branch:** usually an **entity**, with warehouse code, lifecycle, staff, and status.
- **Address in a user's address book:** depends on requirements. If users manage entries individually, rename them, and set defaults, an independently identified object may be used even though the address details remain values.

**Lesson:** the same "address"-shaped data structure can play different roles.

### 10.2. Payment: Entity or Event?

In a payment system, a **payment** may be an entity/transaction tracked through `CREATED`, `AUTHORIZED`, `CAPTURED`, `REFUNDED`. Meanwhile, "captured 450,000 VND at 10:00" is an **event** related to that payment.

If you only store `payment.status = 'REFUNDED'`, the system cannot easily tell whether a partial or full refund occurred, when, or across how many refunds. Conversely, storing only a single "payment succeeded" row when multiple steps and retry attempts exist may be insufficient for operations.

### 10.3. Score: Value or Entity?

The score `80` is normally a **value**. Yet if the system has a **submission** needing its own ID, multiple grading rounds, feedback, reviewers, and regrade appeals, **the submission or grading sheet** itself may be an entity. Each score entry/correction can still be an event.

Do not create a `scores` table merely because "score" is a noun, and do not force all grading history into a single `final_score` column when the business requires traceability.

### 10.4. "Enrollment": Relationship or Entity?

If you only need to know which learner is in which course with no separate lifecycle, an M–N join table with a composite PK may suffice. If you need status, locked-in fee, multiple attempts, expiration dates, and history, **enrollment** can become an associative entity with its own ID.

Base the choice on business questions and lifecycle, not simply a preference for single-column PKs.

## 11. Storing State and Events: Consistency, Duplicates, and Time

### 11.1. Coordinating State Updates with Event Recording

When an instructor corrects a score from 0 to 80, the system must both **record the event** and **update the current score**. If one succeeds and the other fails, data becomes inconsistent.

With both tables in the same PostgreSQL database, a transaction can be used:

```sql
BEGIN;

INSERT INTO enrollment_events (
    event_key, enrollment_id, event_type,
    score_value, occurred_at, note
) VALUES (
    'request/grade-correction-1001-v2',
    1001, 'SCORE_CORRECTED',
    80, TIMESTAMPTZ '2026-12-04 08:30:00+07',
    'Fix grading error'
);

UPDATE enrollments
SET final_score = 80
WHERE enrollment_id = 1001;

COMMIT;
```

This is an **illustrative pattern for a single correction** (do not re-run over the exact dataset loaded in Section 7, as `event_key` will conflict). A real implementation must verify updated row count, grading permissions, existing score, state transition conditions, and duplicate request handling.

For example, if a webhook or request is retried, merely having a unique `event_key` is not enough to make **the entire command idempotent**. You must design checks verifying whether the event was already recorded, whether payloads match, and ensuring side effects are not re-applied or newer state overwritten.

### 11.2. Event "Immutability" Is a Business Principle, Not Table Magic

Typically, confirmed events should be **append-only** to preserve history. If an incorrect score was recorded, emit `SCORE_CORRECTED` rather than deleting the old event to "clean up" history.

However, SQL does not automatically make an `_events` table immutable. If the application account has `UPDATE` and `DELETE` privileges, rows can still be modified or deleted. Enforcing a history retention policy requires:

- Write vs. update/delete permissions granted only at the needed level.
- Rules for recording compensating or adjustment events on errors.
- Retention mandates, sensitive data handling, and regulatory deletion/anonymization capabilities.
- Backups, auditing, and recovery procedures.
- Reasoning about consistency when multiple workers process events concurrently.

**Do not store unnecessary sensitive data inside event payloads just for the sake of keeping all history.**

### 11.3. `occurred_at` and `recorded_at` Answer Two Different Questions

An event occurs at **23:50 on Dec 01**, but network delay causes the system to receive it at **00:10 on Dec 02** (Vietnam time).

- Reports asking **"what happened on which day?"** normally group by `occurred_at`.
- Reports asking **"what did the system receive and process on which day?"** normally group by `recorded_at`.

Both are valid **when matching the report definition**. Late-arriving events can change prior days' figures, so period-close reports need late-data handling and reconciliation policies.

### 11.4. Concurrency and Event Ordering

Suppose two instructors update the same score nearly simultaneously. Both read 0, then one writes 70 and the other writes 80. Without controls, the system might record two events while the final state depends on write order and may diverge from the intended interpretation.

Control options include:

- Writing within a transaction using row locks when needed.
- Conditional updates based on version or expected current value.
- Defining event processing order and late-arrival handling.
- Validating the relationship between new state and recorded events.

This is the intersection of **entity modeling**, **ACID transactions**, **isolation levels**, and **concurrency control** in databases. Simply creating an events table does not solve lost-update bugs.

## 12. Normalization, Intentional Duplication, and DBMS Characteristics

### 12.1. When Should Values Be Separated from an Entity?

Following normalization principles, attributes dependent on an entity's key should live in the right place. For example:

- `learners.full_name` belongs to the learner, and should not be duplicated as the sole current source across every row of `enrollments`.
- `courses.current_fee_vnd` belongs to the course's current pricing.
- `enrollments.agreed_fee_vnd` belongs to **the agreement at enrollment time**, not a copy meant to "stay synced" with current prices.

If you only store `course_id` and look up `current_fee_vnd` whenever viewing past invoices, historical reports will change whenever current tuition changes. Hence storing **historical transaction-time values** is an intentional decision.

### 12.2. Structured Values Do Not Force Embedding or Separate Tables

A value object like `Money(amount, currency)` can become two columns in a relational table. In a document DBMS, it can become a nested object:

```json
{
  "enrollmentId": 1001,
  "agreedFee": {
    "amount": 450000,
    "currency": "VND"
  }
}
```

The physical structure differs, yet the **meaning** remains a descriptive value of the enrollment's terms. If "currency" has its own code table, exchange rates, and conversion rules, a reference table can be added; that does not turn every 450,000 amount into an independent entity.

### 12.3. Events Do Not Exist Only in Relational Systems

Events can be stored in relational tables, document collections, or event logs depending on architecture. What must be preserved is:

- An identifier to distinguish and deduplicate events.
- Accurate linkage to the business object.
- Event type and payload of that occurrence.
- Appropriate timestamps and ordering rules.
- Durable persistence, integrity, and access control.

In relational databases, `PRIMARY KEY` and `FOREIGN KEY` strongly enforce record identity and links. In some document databases, references are stored as IDs without built-in equivalent FK enforcement; the application must design appropriate link checks.

## 13. Common Modeling Mistakes

| Mistake | Consequence | Better Approach |
| --- | --- | --- |
| Using email as the sole identity for learners | Email changes break links or require widespread updates | Stable ID as PK; email as a mutable value with its own constraint |
| Creating a separate table for every noun | Complex schema with unnecessary `JOIN`s | Distinguish attributes, value objects, and entities with lifecycles |
| Treating score 0 as "not yet graded" | Inaccurate reports and lost information | Distinguish `0` from `NULL`; define explicit rules |
| Storing only `final_score` | Cannot tell score correction history, reasons, or timestamps | Store score-change events when business needs them |
| Treating an enrollment as a lifecycle-less join row despite retakes and refunds | Hard to distinguish attempts and terms | Model enrollment as an associative entity |
| Using current course fee to compute past committed revenue | Historical amounts shift with new price lists | Store `agreed_fee_vnd` at enrollment time |
| Recording "please complete" command as "completed" event before validation | System records a fact that never happened | Emit events only after business validation succeeds |
| Counting rows after joining with an event table as entity count | Entities with multiple events are overcounted | Define grain; count from entity table or use `DISTINCT` |
| Treating `recorded_at` as event occurrence time | Reports misclassify late-arriving events | Store and distinguish both when needed |
| Assigning an ID to a value and concluding it is an entity | Splitting tables at the wrong abstraction level | Evaluate identity, lifecycle, and business rules |
| Assuming every "event" implies event sourcing | Over-engineered architecture beyond requirements | Distinguish history tables, audit logs, and event sourcing architecture |
| Using only `UNIQUE(event_key)` without end-to-end deduplication | Side effects may re-apply or conflicting payloads get silently ignored | End-to-end idempotency checking payload and state |
| Writing events and state in two uncoordinated transactions | One succeeds while the other fails | Single transaction in the same DBMS; outbox/workflow across systems |
| Storing full email, phone, and address inside every event | Data bloat and elevated privacy risk | Store only necessary fields with proper access control and retention |

## 14. Applied Exercises

### Exercise 1 — Classify Entity, Value, Event

In a library application, we have:

1. A **physical book copy** labeled with an asset tag that moves between shelves.
2. **Book title** "Database Fundamentals".
3. **Current shelf location** "A-12".
4. "The book was borrowed at 09:00 on Dec 15."
5. A **loan** with its own code, due date, borrower, and status.
6. "The book was returned at 17:00."

**Task:** Classify each item.

**Hint:** (1) and (5) are **entities** because they have identity/lifecycle; (2) and (3) are **descriptive values**; (4) and (6) are **events**. If one book title has multiple physical copies, distinguish the "book title" entity from the "physical copy" entity per business needs.

### Exercise 2 — Do We Need an Address Entity?

An order shipped to "12 Lê Lợi, Đà Nẵng." The customer changes their default address after ordering. The system must preserve the delivery address on past orders.

**Task:** Where should the address be stored? Must it have its own table with an ID?

**Hint:** Store an **address value snapshot** attached to the order; do not merely reference the current default address if history must stay intact. It does not have to be an entity; address columns on the order table or a suitable structure can work.

### Exercise 3 — Re-Enrolling to Retake a Course

An enrolls in the SQL course in the Fall term, does not pass, and re-enrolls in the same course in the Spring term.

**Task:** Is this the same learner and course or a new entity? Is `UNIQUE(learner_id, course_id)` appropriate?

**Hint:** Still the **same learner** and **same course**, yet **two distinct enrollments**. A unique constraint on only those two columns would block retakes; add term or attempt number to identify them under the new rule.

### Exercise 4 — Score Values and Correction History

The system currently shows score 80. The instructor wants to know whether the initial score was 0 or 60, who corrected it, and when.

**Task:** Is a `final_score` column alone sufficient? What else is needed?

**Hint:** Not sufficient. Need `ScoreRecorded`/`ScoreCorrected` history or a suitable audit structure linked to the enrollment, score, and timestamp. When the business requires modifier and reason, record them in a controlled way.

### Exercise 5 — Distinguishing Commands and Events

A user clicks "Enroll in course," but the system rejects it because the class is full.

**Question:** Should `EnrollmentActivated` be recorded as a business event that occurred?

**Hint:** No. This is a **rejected request**, and no enrollment was activated. You may log or record a separate failed-attempt event **if the business requires it** with an accurate name, but never emit an event asserting an unoccurred success.

### Exercise 6 — Miscounting Enrollments

One enrollment has four events. A query joining `enrollments` with `enrollment_events` and calling `COUNT(enrollment_id)` returns 4.

**Question:** What does 4 represent? How should enrollments be counted?

**Hint:** It is the row count after the `JOIN` (matching the number of events for that enrollment). Count directly from `enrollments` or use `COUNT(DISTINCT enrollment_id)` when appropriate.

### Exercise 7 — Late-Arriving Events

A course-completion event occurred at 23:50 on Dec 31, but the system recorded it at 00:10 on Jan 01 (same time zone).

**Task:** In a "courses completed by occurrence date" report vs. a "events received by date" report, which date does the event belong to?

**Hint:** Reports by `occurred_at` count it under **Dec 31**; reports by `recorded_at` count it under **Jan 01**. Choose according to the business metric definition and period-close rules.

### Exercise 8 — Sketching a Model from Requirements

A medical appointment app needs to track patients, doctors, appointments, described symptoms, appointment time, and rescheduling history.

**Task:** List the **entities**, **values**, and **events** that may need to be stored. State key identifiers and links.

**Hint:** Patient, doctor, and appointment are typically **entities**. Symptoms, appointment timestamp, and status are **descriptive values**. `AppointmentRescheduled` is an **event** attached to `appointment_id` with old/new times and change timestamp. If healthcare data must be protected, add appropriate access control and security rules.

## 15. Summary and Self-Check Table

When modeling a domain, classify by **data meaning** before choosing tables:

| Self-Check Question | If the Answer Is "Yes" |
| --- | --- |
| Do we need to know **which exact object** even if attributes change? | Consider an **entity** with a stable identity |
| Do we only care about **value content** or a set of descriptive parts? | Consider an **attribute / value object** |
| Do we need to know **what actually happened**, when, and involving whom? | Consider a **business event** |
| Do we want to know **what state the object is currently in**? | Store or derive **current state** |
| Do we want to know **why the state has that value** or its change history? | Need **event history / audit** per requirements |
| Can a row participate in multiple links and have its own attributes/lifecycle? | Consider an **associative entity** |
| Can current values change while past contracts must stay unchanged? | Store **locked-in values at transaction time** |
| Do multiple events relate to one entity? | Define **reporting grain** before counting |

**Entities** answer *"which object?"*; **descriptive values** answer *"what attributes/values?"*; **business events** answer *"what happened?"*. These three kinds of information complement one another, but must not be substituted arbitrarily.

Distinguishing them cleanly is the starting point for creating tables and keys, defining FK/CHECK/UNIQUE constraints, avoiding unnecessary duplication, capturing history, and writing SQL aggregations without row multiplication. From this foundation, learners can continue into **DATABASE_FUNDAMENTALS** topics such as normalization, transactions, concurrency control, indexing, and choosing suitable storage models.
