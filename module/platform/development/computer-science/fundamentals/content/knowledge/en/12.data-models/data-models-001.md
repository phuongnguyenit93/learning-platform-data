# Data Models and Selecting Attributes to Represent

> **Chapter:** Data Models  
> **Focus:** Translating real-world requirements into entities, attributes, relationships, and data constraints; selecting information sufficient to answer business questions and protect correctness, while avoiding storing redundant, ambiguous, or inconsistently maintained attributes.

A library system wants to answer three questions: "Does the library have the book *Introduction to Algorithms*?", "How many **copies** are currently available to borrow?" and "Who currently holds **the copy with barcode CP-018**?". If it only stores **book title** and **quantity**, the system can answer the first question, but it is very difficult to accurately answer questions about individual copies and the person borrowing them.

The problem does not start with choosing SQL or NoSQL. It starts earlier: **what objects exist in the real world, how do they differ, and what attributes need to be recorded to solve the problem?**

A data model is a way of **abstracting** the real world into a structure clear enough for humans to reason about and for programs to process. A good model does not record everything observable; it retains **the necessary information** along with the rules so that the data always carries meaning.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **data**, **information**, **business objects**, **data models**, and **physical storage**.
2. Identify entities, attributes, relationships, identifying keys, data types, value domains, and important constraints.
3. Select attributes by starting from business questions, required operations, and invariants that must be controlled.
4. Distinguish **required**, **optional**, **derived**, **historical**, and **sensitive** attributes; properly handle missing values, not-applicable values, and zero values.
5. Design a library model that distinguishes **books (titles)**, **book copies**, **borrowers**, and **loans**.
6. Explain the choices between relational, JSON document, key-value, and graph models, as well as between normalization and denormalization.
7. Evaluate the impact of a model on algorithms, queries, operating systems, networks, databases, and consistency when data changes.
8. Verify a model using edge cases, sample data, queries, and acceptance criteria.

## 2. Data, Information, and Data Models

**Data** consists of values or symbols recorded in a representation: the string `"000127"`, the number `3`, the timestamp `2026-11-29T09:00:00Z`, or a status `"ACTIVE"`.

**Information** is the meaning we can extract from data within a context. The number `3` by itself tells us nothing: is it three book copies, three days overdue, or status code 3? Only when placed within appropriate **attributes and rules** does a value have meaning to programs and users.

A **data model** describes what kinds of objects are recorded, what attributes each object has, how they relate to one another, and which states are considered valid.

Example:

```text
Object: BOOK_COPY
  copy_id: "CP-018"
  book_id: "BK-127"
  physical_condition: "GOOD"

Object: LOAN
  loan_id: "LN-910"
  copy_id: "CP-018"
  borrower_id: "U-007"
  borrowed_at: 2026-11-29T09:00:00Z
  due_at:      2026-12-13T09:00:00Z
  ended_at:    not yet set
```

An open `LOAN` object can indicate that `CP-018` is currently borrowed. If the query is clearly defined, we do not need to arbitrarily store an extra "is borrowed" flag in multiple places.

### 2.1. Data Differs from the Structure Holding the Data

Two models can represent the same reality using different structures:

- **Relational tables** with keys and foreign keys.
- A **JSON document** containing nested objects.
- A **graph** consisting of nodes and edges.
- A **key-value mapping** serving lookups.

Changing the representation can make query algorithms faster or slower, but it must preserve the committed **business answers**. Converting a list of book copies into an aggregated count may make counting faster, but it will lose the ability to identify each specific copy unless detailed data is kept elsewhere.

### 2.2. A Model Is an Intentional Choice

There is no single model that is right for every purpose. A library management system needs to track individual book copies; a publishing statistics application may only need the work's title, author, and monthly borrow count.

Models differ because **the questions differ**, not necessarily because one side designed better than the other.

## 3. Three Modeling Levels: Conceptual, Logical, and Physical

To avoid mixing business meaning with implementation details, we can analyze three levels:

| Level | Central Question | Example |
| --- | --- | --- |
| **Conceptual** | What business concepts and relationships exist? | A book has many copies; a user can create many loans. |
| **Logical** | How are the concepts organized into fields, tables, keys, and constraints? | `Book(id,title)`, `Copy(id,book_id)`, `Loan(id,copy_id,user_id,...)`. |
| **Physical** | How does the DBMS store, index, partition, and retrieve data? | B-tree on `book_id`, partitioning history tables, data compression. |

The conceptual level can exist before choosing a database management system. The logical level needs to accurately represent the relationships and rules that programs rely on. The physical level affects performance and operability, but should not arbitrarily alter the **meaning** of the data.

### 3.1. Conceptual Diagram of a Library

```mermaid
erDiagram
    BOOK ||--o{ COPY : "has many copies"
    USER ||--o{ LOAN : "makes"
    COPY ||--o{ LOAN : "is borrowed over time"
    BOOK {
        string book_id
        string title
    }
    COPY {
        string copy_id
        string book_id
        string physical_condition
    }
    USER {
        string user_id
        string display_name
    }
    LOAN {
        string loan_id
        string copy_id
        string user_id
        datetime borrowed_at
        datetime due_at
        datetime ended_at
    }
```

The diagram states:

- A **book** can have 0 or more **copies**.
- A **user** can have 0 or more **loans**.
- A **copy** can appear in multiple loans **over time**.

The diagram **does not automatically express** the constraint "a copy cannot have two open loans at the same time"; that constraint must be explicitly stated and enforced at the appropriate level.

### 3.2. Do Not Infer a Model Solely from Table Names

Names like `Book` or `Loan` are symbols. More importantly:

- Does "Book" represent a **work**, an **edition**, or a **catalog title**?
- Is a `Copy` a **physical copy**, a **digital license**, or a **usage slot**?
- Does a `Loan` begin when **the request is approved** or when **the copy is handed over**?

Without agreeing on meaning, two teams can build schemas with the same field names but different interpretations, creating hard-to-detect integration bugs.

## 4. Start from Questions and Operations, Not from Columns

The most reliable method for choosing attributes is to **work backward from usage needs to the required data**.

Suppose the system has the following requirements:

1. Find a book by ID or title.
2. Display the number of copies currently available to borrow.
3. Accurately record who borrowed which copy, when, and when it is due.
4. Reject a new loan if the copy is already borrowed.
5. Display a user's borrowing history.
6. Identify overdue loans that have not ended.
7. Explain a state change or handle a dispute.

We build a traceability table:

| Question or Operation | Minimum Related Data | Rules to Note |
| --- | --- | --- |
| Find a book | `book_id`, `title`, possibly `search_terms`. | Stable identifier; searching by title may not be unique. |
| Count copies | `Copy.book_id` and availability conditions. | Count **copies**, not the number of book titles. |
| Borrow a copy | `loan_id`, `copy_id`, `user_id`, `borrowed_at`, `due_at`. | A copy cannot have two active loans at the same time. |
| Return a book | `loan_id`, `ended_at`, possibly ending reason. | Only end a valid loan. |
| History by user | `Loan.user_id` and timestamps. | Must distinguish past and current loans. |
| Check overdue | `due_at`, `ended_at`, check timestamp. | "Overdue" is a time-dependent condition. |
| Resolve disputes | Necessary events or change records. | May need timestamp, operator, and reason. |

This is how to test a model by **answerability**, not just by how neat the data tables look.

### 4.1. From Business Verbs to the Model

In requirements, **nouns** often suggest entities or values; **verbs** suggest relationships and actions:

- "A user **borrows** a book copy" → a time-bounded relationship, possibly needing a `Loan` entity.
- "A book **consists of** many copies" → a one-to-many relationship.
- "A user **is allowed** to borrow" → needs permission/status conditions, not just an arbitrary flag.
- "A loan **becomes due**" → needs a timestamp and comparison rules.

These are **discovery heuristics**, not a mechanical rule that "every noun becomes a table". For example, "cover color" can be an attribute and does not need to become an entity if there is no independent business logic related to colors.

### 4.2. Questions About Time Often Decide the Design

Ask clearly:

- Do we need the **current state** or **state history**?
- Do we need to know **who changed it** and **when**?
- Do we need to read back the state at **a point in the past**?
- When data is modified, is the old record **overwritten** or does it need to be stored as an event?

If the system only stores a flag `is_borrowed=True` on the book copy, it can tell that the copy is currently borrowed, but it lacks enough data to answer who borrowed it previously, when, or how many times.

## 5. Entities, Attributes, Relationships, and Value Domains

### 5.1. An Entity Is an Object with Business Identity

An **entity** is an object that can be independently identified and tracked over time within the system's scope.

Examples:

- `Book`: a book title in the catalog.
- `Copy`: a copy with its own barcode.
- `User`: a borrower account.
- `Loan`: a specific borrowing event.

A loan by the same person for the same copy at two different times consists of **two distinct Loan entities**, not one replaced record.

### 5.2. Attributes Are What We Record About an Entity

Attributes can be:

- **Identifying:** `copy_id`, `loan_id`.
- **Descriptive:** `title`, `display_name`.
- **State:** `physical_condition`, `ended_at`.
- **Temporal:** `borrowed_at`, `due_at`.
- **Referential relationship:** `book_id` in `Copy`; `copy_id`, `user_id` in `Loan`.
- **Derived:** `is_overdue` computed from the due date and current time.

Not every attribute should be stored **as a physical column**. Some values can be recomputed from an authoritative source.

### 5.3. Relationships Express Links and Cardinality

Common relationships:

| Relationship | Meaning | Example |
| --- | --- | --- |
| **1–1** | Each object on this side is associated with at most one object on the other side within the defined scope. | One account attached to one preference configuration, if that is the system rule. |
| **1–many** | One object has many related objects. | One book has many copies. |
| **many–many** | Each side can link to many objects on the other side. | Many authors write many books. |

For a many-to-many relationship between `Author` and `Book`, a relational model can use a join table `BookAuthor(book_id, author_id, role)`. The `role` attribute is meaningful because the author/editor role **belongs to the relationship** between a person and a book, not necessarily as a fixed attribute of a person.

### 5.4. Value Domains and Invariants

An attribute does not just have a name. It also needs:

- A data type, such as string, integer, or timestamp.
- A valid domain, such as non-negative quantities.
- Rules for missing values or non-applicability.
- Uniqueness and referential rules.
- Correlations with other attributes.

Example:

\[
\mathrm{due\_at}\ge\mathrm{borrowed\_at}
\]

and, for a completed loan:

\[
\mathrm{ended\_at}\ge\mathrm{borrowed\_at}.
\]

These are **data invariants** under a defined time policy. For business cases with exceptions (correcting errors, re-importing historical data), a dedicated correction workflow may need to be specified rather than silently allowing arbitrary values.

## 6. Which Attributes to Choose: The Necessity Test

For each proposed attribute, answer:

1. **Which question needs this value?** Is there a specific feature, report, check, or retention obligation?
2. **Who creates and is responsible for the value?** Is there an authoritative data source?
3. **What precision is needed?** Is a date enough, or is a UTC timestamp required? What currency unit is used for money?
4. **When does it change?** If it changes, is history or a sync notification needed?
5. **Can it be reliably derived?** If so, recompute it or cache it with what refresh policy?
6. **If missing, what does it mean?** Unknown, not yet occurred, not applicable, or input error?
7. **Are there privacy or security risks?** Is it truly necessary to store sensitive values?
8. **Are two different concepts being merged into one field?** For example, is `status` mixing both damaged condition and borrowed status?

### 6.1. Proposed Attribute Classification Table

| Proposed Attribute | Should Store? | Reason and Conditions |
| --- | --- | --- |
| `Copy.copy_id` | **Yes** | Identifies a specific copy. |
| `Copy.book_id` | **Yes** | Links the copy to its book title. |
| `Book.title` | **Yes** | Catalog display/search. |
| `Loan.borrowed_at` | **Yes** | History, determining when it was borrowed. |
| `Loan.due_at` | **Yes** | Checking the return deadline committed for each loan. |
| `Loan.ended_at` | **Yes, optional by state** | Absent while the loan is open; present when ended. |
| `Loan.is_overdue` | **Usually not persisted directly** | Depends on `due_at`, `ended_at`, and current time; easily goes stale. |
| `Book.available_count` | **Consider** | Can be counted from copies and loans; if cached, requires synchronization. |
| `User.home_address` | **No by default** | Collect only if there is a clear feature/obligation, e.g., home delivery. |
| `User.favorite_color` | **No by default** | Not needed for normal borrowing/returning operations. |
| `Loan.operator_id` | **Depends on audit needs** | Useful if staff performing the operation must be identified. |

**There is no fixed column list that applies to every library.** For instance, an on-site reading-only library may not need `due_at`; a delivery library may need a shipping address but does not need to store the address long-term once the purpose ends per policy.

### 6.2. The Principle of Sufficiency, Not "As Few as Possible"

**Missing attributes** cause loss of the ability to answer correctly: not storing copy IDs may make it impossible to know exactly which copy was lent out.

**Excess attributes** increase risk: multiple copies of the same state must be synchronized; unused sensitive data still creates protection obligations.

The goal is **sufficient for the accepted questions, constraints, and operational requirements**, not minimizing the number of columns at all costs.

## 7. Identity, Keys, and Descriptive Attributes

### 7.1. Display Names Are Usually Not Good Keys

Two people can share the same name. Two books can share the same title. A user can change their display name. If `display_name` or `title` is chosen as the identifier, the system can easily merge two entities by mistake or run into trouble during renames.

A good identifying key usually needs to be:

- **Unique** within the defined scope.
- **Stable** across ordinary descriptive changes.
- Governed by clear generation, validation, and reuse rules.
- Free of unnecessary information leakage when exposed externally.

For example, `user_id="U-007"` is the account identifier; `display_name="Minh"` is a display attribute.

### 7.2. Natural Keys and Surrogate Keys

A **natural key** comes from business data, such as a book code issued by an organization. A **surrogate key** is a value generated specifically to identify a record, such as a UUID or an internal identifying integer.

| Choice | Benefits | Things to Note |
| --- | --- | --- |
| Natural key | Close to business identification rules. | May change, may not be guaranteed unique, or may have special formatting. |
| Surrogate key | Decouples internal identity from changing descriptions/business keys. | Still must enforce uniqueness of the business key if required. |
| Composite key | A combination of multiple attributes uniquely identifying a relationship. | Components must truly be sufficient and stable within scope. |

For example, `BookAuthor(book_id,author_id)` can use the pair as a composite key if each pair may appear only once. If the same author can hold **multiple roles** in one book, consider whether the key should include `role` or design a relationship entity with its own ID.

### 7.3. Identifiers with Leading Zeros

The code `"000127"` differs in **identity representation** from `"127"` if the system requires preserving all six characters or if the two strings are two distinct keys. Converting to the integer 127 can accidentally lose meaning.

Therefore, book codes, postal codes, phone numbers, or formatted IDs should usually be considered **strings**, rather than automatically picking a numeric type just because they contain only digits.

Do not use a phone number as a user's primary key if they can change numbers or multiple people can share a number within the business scope.

### 7.4. Identity Is Not Access Permission

Knowing `user_id` does not mean the caller is allowed to access all of that user's information. In an API, the system must authenticate the caller and check permissions on each object according to the appropriate policy.

Identifying keys can be exposed in URLs or logs; hard-to-guess keys by themselves **do not replace** authorization mechanisms.

## 8. Units, Data Types, and Valid Domains

A model easily goes wrong when choosing only "`int` or `string`" without defining **units and semantics**.

### 8.1. Same Numeric Type, Different Meanings

Consider three fields:

- `available_copies = 3`: number of copies available to borrow, a non-negative integer.
- `late_fee = 30000`: late fee amount in a defined currency unit.
- `duration = 3`: three days, three hours, or three seconds?

All three fields can be stored as integers, yet they are **not interchangeable**.

A data contract should specify:

| Attribute | Suggested Type | Unit / Domain | Rules |
| --- | --- | --- | --- |
| `copy_count` | Integer | Number of copies, \(\ge0\) | Non-negative. |
| `fine_amount_minor` | Integer or decimal | Smallest currency unit | Has currency code and rounding rules. |
| `loan_period_days` | Integer | Days per policy | Min/max duration should be stated. |
| `due_at` | Timestamp with timezone rule | Point in time | Do not compare as arbitrary display-formatted strings. |
| `isbn` | String | Book code per applicable standard | Do not use as unique ID of a physical copy. |
| `language_code` | String/enum or reference table | Language code | Has validation rules and catalog version. |

### 8.2. Floating-Point Numbers and Money

Binary floating-point numbers do not accurately represent every decimal fraction. For money, using an integer type in the **smallest unit** or an appropriate decimal type usually makes addition/subtraction and rounding policies clearer to manage.

For example, if 1 currency unit = 100 minor units:

```text
Displayed price: 12.50
Stored price:    1250 (minor units)
```

Do not assume every currency has the same number of decimal places. Rules must come from the business domain and the currency being used.

### 8.3. Timestamps and Calendar Dates

Distinguish:

- **Calendar date** `2026-12-13`.
- **Timestamp (instant)** `2026-12-13T09:00:00Z`.
- **Duration** "14 days".
- **Local time** "09:00 in a specified timezone".

A UTC timestamp can convert to multiple local times; a **due date** tied to library closing hours requires explicit rules regarding timezone and operating calendar.

Do not store a string `"13/12/26"` and let every service guess the format. For data traveling over the network, standardize the format, timezone rules, and precision.

### 8.4. Enumerations and Change Lifecycle

An attribute `physical_condition` can accept `GOOD`, `DAMAGED`, `LOST`. Clearly document what each value means and which state transitions are valid.

Later, if `UNDER_REPAIR` is added, older services need to know how to handle the new value. Enums do not automatically solve **version compatibility**.

## 9. Missing Values: Distinguishing "Unknown", "None/Absent", and "Not Applicable"

One of the most common data bugs is using the same value to represent multiple different situations.

Examples:

- `ended_at = NULL` may mean the loan **has not ended yet**.
- `phone_number = NULL` may mean **not yet provided**.
- `middle_name = NULL` may mean **has no middle name** or **unknown**.
- `available_copies = 0` means **it is known with certainty that there are zero available copies**, different from not yet having collected the count.

### 9.1. Three Situations to Distinguish

| Situation | Interpretation | Example |
| --- | --- | --- |
| **Present value** | The value is known and valid. | `available_copies = 0`. |
| **Unknown / unrecorded** | The attribute is meaningful, but data is not yet available. | Warehouse humidity has not been measured yet. |
| **Not applicable** | The attribute makes no sense for this object. | Delivery date for an in-person counter pickup. |

Some models separate these clearly using `status`, a sum type, or an object containing the reason for absence. Simply adding many nullable columns does not automatically clarify the meaning of states.

### 9.2. NULL Is Not Zero or an Empty String

In SQL, `NULL` represents a missing/unknown value according to the defined data semantics. Many comparisons with NULL evaluate to **UNKNOWN**, not TRUE or FALSE:

```sql
-- Do not use:
WHERE ended_at = NULL

-- Check for missing values in SQL:
WHERE ended_at IS NULL
```

A table with `fine_amount = NULL` does not mean the fee is 0, unless the model **explicitly defines** that interpretation and every component applies it consistently.

### 9.3. Required and Optional by State

The `ended_at` attribute may be optional in storage, yet **required** when a loan is marked ended. If both `state` and `ended_at` fields exist, there must be a compatibility rule:

```text
state = OPEN     => ended_at is absent
state = CLOSED   => ended_at must be present
```

Conversely, we can **omit storing `state`** if every loan without `ended_at` is defined as open. The decision depends on other termination types (returned, lost book, canceled, transferred) and business workflows.

## 10. Directly Stored Attributes, Derived Attributes, and Historical Data

### 10.1. Derived Attributes

Suppose a loan is open when `ended_at IS NULL` and is considered overdue when the current time has passed `due_at`. Then:

\[
\mathrm{overdue}(loan,now)
= (\mathrm{ended\_at}=\text{missing})
\land(now>\mathrm{due\_at}).
\]

Under this policy, `is_overdue` is a **derived attribute** computed from stored values and a time parameter.

If `is_overdue=False` is persisted and we forget to update it after the due date, the data becomes contradictory. Therefore, computing on read is usually a clean starting point, especially when the data volume is manageable.

### 10.2. When Should Aggregated Values Be Stored?

Suppose there are one million book copies and thousands of requests per second asking "how many copies are available?". Recomputing by counting every copy and every loan can be resource-intensive.

We can keep `available_count` as an **aggregated datum** or cache, but we must clearly specify:

- Which source data is this value computed from?
- Which events increment or decrement it?
- Who is allowed to modify it?
- Is immediate consistency guaranteed, or is staleness tolerated?
- If discrepancies occur, what is the reconciliation and recovery method?

Adding an aggregated attribute can be a **query optimization**, not a new independent source of truth. If both per-copy state and a counter are stored, a mechanism is needed to keep them consistent.

### 10.3. Current State Differs from History

Suppose a system only stores:

```text
Copy CP-018:
    current_holder = U-007
```

When the book is returned, this field is cleared. If history was not saved beforehand, we lose information about who borrowed it and when.

If traceability is required, represent each **loan** as a record with its own identity. One copy has multiple sequential loans:

```text
CP-018
  ├─ Loan LN-101: U-002, ended
  ├─ Loan LN-104: U-005, ended
  └─ Loan LN-110: U-007, open
```

This model answers historical questions, counts total borrows, and traces back an event. Still, a retention policy is needed: keeping history does not mean keeping all personal data indefinitely.

### 10.4. Valid Time and Transaction Time

In systems where data is edited or back-entered, it may be necessary to distinguish:

- **Valid time:** when the business fact takes effect.
- **Transaction time:** when the system records or learns about that fact.

For example, staff enter today that a book was actually returned yesterday. If only one timestamp is kept, it becomes difficult to distinguish **when the business event happened** from **when the system learned about it**.

Bitemporal models are useful for auditing and historical retrieval, but should only be added when genuinely required; they significantly increase query and correction complexity.

## 11. Translating from a Conceptual Model to a Relational Schema

Suppose the library chooses a **relational database** to manage physical copies. We need to translate entities and invariants into tables, columns, keys, and enforceable constraints.

### 11.1. Illustrative Schema

The following example uses **PostgreSQL-style syntax**. `TIMESTAMPTZ` and conditional unique indexes with `WHERE ...` do not share identical syntax across all DBMSs; this is an illustrative model, not an instruction to execute on an existing database.

```sql
CREATE TABLE books (
    book_id VARCHAR(32) PRIMARY KEY,
    title TEXT NOT NULL,
    edition_label TEXT,
    CHECK (char_length(trim(title)) > 0)
);

CREATE TABLE users (
    user_id VARCHAR(32) PRIMARY KEY,
    display_name TEXT NOT NULL
);

CREATE TABLE copies (
    copy_id VARCHAR(32) PRIMARY KEY,
    book_id VARCHAR(32) NOT NULL REFERENCES books(book_id),
    physical_condition VARCHAR(16) NOT NULL DEFAULT 'GOOD',
    is_retired BOOLEAN NOT NULL DEFAULT FALSE,
    CHECK (physical_condition IN ('GOOD', 'DAMAGED', 'LOST'))
);

CREATE TABLE loans (
    loan_id VARCHAR(32) PRIMARY KEY,
    copy_id VARCHAR(32) NOT NULL REFERENCES copies(copy_id),
    user_id VARCHAR(32) NOT NULL REFERENCES users(user_id),
    borrowed_at TIMESTAMPTZ NOT NULL,
    due_at TIMESTAMPTZ NOT NULL,
    ended_at TIMESTAMPTZ,
    CHECK (due_at > borrowed_at),
    CHECK (ended_at IS NULL OR ended_at >= borrowed_at)
);

-- PostgreSQL: at most one unclosed loan per book copy.
CREATE UNIQUE INDEX one_open_loan_per_copy
ON loans(copy_id)
WHERE ended_at IS NULL;
```

The schema explicitly states several rules:

- Each `books.book_id` and `copies.copy_id` is a unique identifier.
- Each copy references an existing book; each loan references an existing copy and an existing user.
- The due date must be after the borrow timestamp.
- An ended loan must have an end timestamp not earlier than the borrow timestamp.
- There cannot be two **simultaneously open** `Loan` records for the same `Copy` under the `ended_at IS NULL` convention.

**Important:** this is a model of **approved and started loans**. A **pending borrow request**, a **reservation**, or a **canceled request** should have its own model or a clearly designed lifecycle. Stuffing every request into `Loan` and treating every `ended_at IS NULL` as an active loan will give the data wrong semantics.

### 11.2. Column Constraints Are Not Enough for Every Business Invariant

The `one_open_loan_per_copy` index prevents two open loans for the same copy. However, it **does not guarantee** that:

- The copy is in a suitable physical condition for lending.
- The copy is not marked retired.
- The user still has borrowing privileges and has not exceeded their quota.
- The transaction creating the loan and updating related states is a consistent unit.

These conditions may require checking multiple tables, external data, or time-based rules; they must be enforced within a transaction flow with appropriate concurrency protection.

This is an important principle: **a field or constraint expresses only part of a specification and does not replace the entire business logic.**

### 11.3. Calculating the Number of Available Copies

In the example model, a copy is considered available if:

1. It is not retired.
2. Its physical condition is `GOOD`.
3. It has no open loan.

We can express the query:

```sql
SELECT c.book_id, COUNT(*) AS available_copies
FROM copies AS c
WHERE c.is_retired = FALSE
  AND c.physical_condition = 'GOOD'
  AND NOT EXISTS (
      SELECT 1
      FROM loans AS l
      WHERE l.copy_id = c.copy_id
        AND l.ended_at IS NULL
  )
GROUP BY c.book_id;
```

The query returns only books with **at least one available copy**; to show books with 0 copies as well, we can start from the `books` table and use a left join and an appropriate counting rule.

This example shows that an `available_count` metric **does not have to be a pre-stored attribute**. It can be an answer derived from the relationship between entities, physical condition, and loan history.

### 11.4. Concurrent Borrowing of the Same Copy

Suppose two requests both see copy `CP-018` as available. If both create a loan based on unsynchronized state checks, the system may violate the "at most one open loan" rule.

The conditional unique index in the PostgreSQL example is **a database-level safeguard**: two open records with duplicate `copy_id` cannot both be committed in a valid final state. However, a complete transaction still has to handle damaged book conditions, borrowing permissions, failure notifications, and other related updates.

The reason design must state **model-level invariants** before writing code is so the system still knows what must hold true under concurrency, network retries, or multiple services operating on the data.

## 12. Models in Programs: Types and Constraints

Database schemas are not the only place needing a model. In memory, structured types help programs read, understand, and manipulate data accurately.

### 12.1. Python Example Using Structured Types

```python
from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class TinhTrang(Enum):
    GOOD = "GOOD"
    DAMAGED = "DAMAGED"
    LOST = "LOST"


@dataclass(frozen=True)
class DauSach:
    book_id: str
    title: str

    def __post_init__(self) -> None:
        if not self.book_id or not self.title.strip():
            raise ValueError("Book ID and title cannot be empty")


@dataclass(frozen=True)
class BanSach:
    copy_id: str
    book_id: str
    physical_condition: TinhTrang
    is_retired: bool = False


@dataclass(frozen=True)
class LuotMuon:
    loan_id: str
    copy_id: str
    user_id: str
    borrowed_at: datetime
    due_at: datetime
    ended_at: datetime | None = None

    def __post_init__(self) -> None:
        times = [self.borrowed_at, self.due_at]
        if self.ended_at is not None:
            times.append(self.ended_at)

        if any(t.utcoffset() is None for t in times):
            raise ValueError("Timezone-aware timestamps are required")
        if self.due_at <= self.borrowed_at:
            raise ValueError("Due date must be after borrow time")
        if self.ended_at is not None and self.ended_at < self.borrowed_at:
            raise ValueError("Cannot end before starting")


def dang_qua_han(loan: LuotMuon, now: datetime) -> bool:
    if now.utcoffset() is None:
        raise ValueError("now must be timezone-aware")
    return loan.ended_at is None and now > loan.due_at
```

In this example:

- `DauSach` contains only book title information, not mixed with loans.
- `BanSach` holds the copy identifier and physical attributes.
- `LuotMuon` stores the time-bounded relationship between a copy and a user.
- `dang_qua_han` is a **computed function**, not a column that must be stored.

**Limitation:** Python `dataclass` and type annotations **do not automatically perform complete runtime type checking**. The `__post_init__` method above only checks a few invariants; input data from the network still requires validating types, lengths, referenced identifiers, permissions, and other rules before entering business logic.

### 12.2. Why Custom Types Help

If a function takes three `str` parameters named `book_id`, `copy_id`, and `user_id`, the compiler or type checker may not automatically catch when a developer passes them in the wrong order.

In large systems, **distinct value types** (*value objects*) can be created, such as `BookId`, `CopyId`, and `UserId`, or a type system that distinguishes these ID kinds can be used. This reduces identifier-swapping bugs.

There is no need to create a class for every string. Consider it when a type has **its own invariant rules**, appears widely, and is easily misused.

### 12.3. Which Invariant Goes Where?

Some checks can appear at multiple layers to protect users and data:

| Layer | Example Checks | Role |
| --- | --- | --- |
| **UI / API** | Required fields, lengths, date formats. | Early, understandable error feedback. |
| **Business model** | Due date after borrow time, valid states. | Protects meaning and operations inside the application. |
| **Database** | Unique keys, foreign keys, `CHECK`, concurrency constraints. | Maintains integrity at the storage source. |
| **Operational procedures** | Access control, reconciliation, data recovery. | Reduces errors spanning beyond a single function or table. |

Duplicate checks across layers are not necessarily redundant: they serve different purposes. However, the conditions must be defined consistently so that an API does not accept data that the database always rejects.

## 13. Normalization: Keeping Each Fact in the Right Place

A "convenient" table can hold too much duplicated information:

```text
loan_id | copy_id | book_title  | user_name | due_at | ended_at
LN-001  | CP-018  | Algorithms  | Minh      | ...    | ...
LN-002  | CP-018  | Algorithms  | Huong     | ...    | ...
LN-003  | CP-019  | Algorithms  | Minh      | ...    | ...
```

Here, `book_title` is copied into every loan, and so is `user_name`. If the book title is updated in the catalog, historical rows can become inconsistent if only part of them is updated.

### 13.1. Anomalies from Duplicated Storage

- **Update anomaly:** a book is renamed, yet many other rows still retain the old title.
- **Insertion anomaly:** wanting to register a new book when there are no loans yet leaves no appropriate place to record it.
- **Deletion anomaly:** deleting the last loan accidentally loses the book's information altogether.

**Data normalization** is the organization of relations according to dependencies between attributes, reducing redundancy and unwanted anomalies.

### 13.2. Functional Dependencies and Sources of Truth

A **functional dependency** \(X\to Y\) states that if two records have the same value for \(X\), they must have the same value for \(Y\) in the relation under consideration.

For example, given the definition that `book_id` is a unique code for a book and each book has one current title:

\[
\mathrm{book\_id}\to\mathrm{title}.
\]

For a book copy:

\[
\mathrm{copy\_id}\to\mathrm{book\_id}.
\]

Such relationships suggest separating:

```text
Book(book_id, title)
Copy(copy_id, book_id, physical_condition, is_retired)
User(user_id, display_name)
Loan(loan_id, copy_id, user_id, borrowed_at, due_at, ended_at)
```

When we need a loan's book title, we traverse `Loan → Copy → Book`. The model keeps `title` where it directly depends on `book_id`.

### 13.3. Introductory Normal Forms

| Normal Form | Design Intuition | Notes |
| --- | --- | --- |
| **1NF** | Columns are organized as values within the relation's domain, avoiding repeating groups like "book1, book2, book3" depending on quantity. | The notion of atomic value depends on the domain and relational model used. |
| **2NF** | When there is a composite candidate key, non-key attributes must not depend on a **proper subset** of a candidate key. | Especially useful for tables with composite keys. |
| **3NF** | Reduces inappropriate transitive dependencies among non-key attributes, as defined by functional dependencies. | Not simply "split every table"; must also preserve dependencies and lossless joins. |

For example, the table `Enrollment(student_id, course_id, student_name, grade)` has composite key `(student_id,course_id)` if a student has at most one record per course. `student_name` depends on `student_id`, not on the entire pair, so using this table as the source for storing names causes data repetition; we should have a separate `Student(student_id, student_name)` relation.

Do not memorize normal forms by tricks while ignoring **the definitions of keys and dependencies**. Two different systems may have different identity rules.

### 13.4. When Is Denormalization Intentional?

A catalog screen that must load quickly may store a precomputed **total available copies**; a printed invoice may store **item name and price at transaction time** to preserve history even if current names/prices change.

These are two different cases:

- **Cache / aggregated data:** has a source from which to recompute; needs synchronization rules.
- **Historical snapshot at business event time:** the value is tied to a **specific event**, not a stale copy of the current value.

Denormalization does not equal bad design. It requires **clear query/historical justification**, update or time-preservation policies, and consistency testing.

## 14. Choosing a Storage Model by Query Shape

Only after understanding entities and relationships should we consider how to store and retrieve them. Some common models:

| Model / Storage Type | Typical Organization | Suitable When | Trade-offs to Consider |
| --- | --- | --- | --- |
| **Relational** | Tables, rows, keys, constraints, joins. | Data is relational and requires strong integrity. | Must design schemas and join queries appropriately. |
| **Document** | JSON objects or equivalents. | Objects have nested structures and are usually read as a whole block. | Cross-references, data duplication, and multi-document updates must be managed. |
| **Key-value** | Each key maps to one value. | Exact lookups or caching by key. | Does not inherently support complex relational queries without additional mechanisms. |
| **Graph** | Nodes, edges, properties. | Multi-hop link queries, paths, relationships. | Need to choose appropriate storage and graph algorithms. |
| **Column-oriented / analytical** | Data layout optimized for reading large datasets by column. | Aggregations, statistics, large-scale analytics. | May differ from transactional systems in update model and latency. |

This is a **classification by common usage**, not rigid boundaries. Many modern DBMSs support JSON, indexes, transactions, or graph queries to varying degrees. Do not conclude "NoSQL has no transactions" or "SQL makes every query slow".

### 14.1. An Object with a Nested List: Embed or Reference?

For example, a book document could directly contain multiple copies:

```json
{
  "book_id": "BK-127",
  "title": "Introduction to Algorithms",
  "copies": [
    {"copy_id": "CP-018", "condition": "GOOD"},
    {"copy_id": "CP-019", "condition": "DAMAGED"}
  ]
}
```

Reading book info together with its copies can be very convenient. However, when each `Copy` is updated independently or needs to preserve loan history with many referencing documents, **embedding all relationships** can bloat the document and increase complex update risks.

Generally consider **embedding** when child data has a lifecycle tightly bound to the parent, bounded size, and is usually read together. Consider **referencing** when child data has its own identity, is queried independently, is large in number, or is shared by multiple objects.

### 14.2. Graph Models for Multi-Hop Relationships

If the question is "which books are associated with authors who co-authored with this author within at most three relationship hops?", a graph model can feel natural:

```mermaid
flowchart LR
    A1["Author A"] --> B1["Book X"]
    A2["Author B"] --> B1
    A2 --> B2["Book Y"]
    A3["Author C"] --> B2
```

Nodes are authors or books; edges represent the "co-authored/wrote" relationship. BFS/DFS algorithms can traverse the links. However, relational data can also represent these edges via join tables; evaluate **query patterns and system capabilities**, rather than choosing a technology just because the diagram looks like a graph.

## 15. Representation Directly Affects Algorithms

The same dataset can support operations at vastly different costs depending on structure:

| Structure | Typical Access / Lookup | Limitations |
| --- | --- | --- |
| Unsorted array | Linear scan for key \(O(n)\) worst case. | No ordering to discard half the data. |
| Sorted array | Binary search \(O(\log n)\) if index access is \(O(1)\). | Insertion/deletion usually shifts elements \(O(n)\). |
| Hash table | Exact key lookup \(O(1)\) expected. | Does not naturally provide key order for range queries. |
| Balanced search tree | Find/insert/delete by key \(O(\log n)\) under appropriate model. | Overhead of nodes, pointers, and rebalancing. |
| Graph adjacency list | Traversing links to neighbors in \(O(V+E)\) for BFS/DFS. | Checking an arbitrary edge may not be \(O(1)\). |

These cost orders depend on assumptions about memory, key comparisons, and data structures; Big O does not capture all constants, network latency, or disk storage overhead.

### 15.1. Which Queries Need Indexes?

If the application frequently looks up `Copy` by `copy_id`, an index on the copy ID is natural. If it frequently queries `Loan` history by `user_id` and time, an index supporting that query pattern may be needed.

An index is an **additional representation** that speeds up retrieval, but:

- It requires storage.
- It must be updated when the underlying data changes.
- It is not guaranteed that every query will use it.
- It can slow down writes because extra structures must be maintained.

Do not create indexes on every column just because "queries will be fast". Look at query statistics, update frequency, and actual execution plans.

### 15.2. The Model Determines Which Invariants Can Be Checked

If only `available_count` is stored without book copies or loan history, the system can check "non-negative count" but struggles to verify **which copy** is being borrowed twice.

When each `Copy` and each `Loan` is represented, the invariant "each copy has at most one open loan" becomes expressible via a query or a unique constraint.

**Modeling choices affect the ability to prove program correctness**, not just performance.

## 16. Evolving the Model as Requirements Change

A schema does not stay static forever. The system may need to:

- Manage multiple **editions** of the same work.
- Distinguish paper books from e-book licenses.
- Add reservations, renewals, or lost-book handling.
- Store history of due-date edits and reasons.
- Support multiple library branches.

### 16.1. Example of Discovering a Missing Entity

Initially, each `Book` is a catalog title with `title` and `isbn`. Later, the system must manage:

- The work "Data Structures".
- The 2023 edition and the 2026 edition, with different ISBNs.
- Each edition having multiple physical copies.

We may need to distinguish:

```text
Work
  └─ Edition
       └─ Copy
            └─ Loan (loans over time)
```

Without separating `Work` and `Edition`, publication year, publisher, or ISBN may be mistakenly attached to the overly general "work" level. Yet if there is no requirement to track multiple editions, creating all four layers from the start can also be unnecessary complexity.

**Evolutionary design** means the model is clear enough to extend without sacrificing the correctness of existing data.

### 16.2. Changing Schemas Requires Preserving Old Contracts During Transition

Suppose the `Loan` table stores `due_date` as a date, and later wants to migrate to `due_at` as a timestamp. One cannot simply rename the column and guess "end of day" in an arbitrary timezone.

A migration process needs to:

1. Determine the meaning of the old data.
2. Specify the exact conversion to the new representation, including cases missing timezone info.
3. Evolve data and source code in a compatible sequence.
4. Verify before/after results on representative records.
5. Prepare error-handling or rollback plans within feasible bounds.

One cannot conclude that data "migrated correctly" just because an `ALTER TABLE` statement succeeded.

### 16.3. Adding New Fields and API Compatibility

If a service starts sending an additional `copy_condition` in JSON, the receiving service needs a policy for **unknown fields**. If later the meaning of `available_count` is changed from "number of physical copies" to "number of copies still available to borrow", that is a **semantic change** that can break legacy applications even though the field name and data type remain identical.

Explicitly document contract versions, default rules, legacy data conversions, and update responsibilities for each system.

## 17. Privacy and Security from the Attribute Selection Stage

Choosing attributes is not purely a technical decision. If a field stores sensitive information, the system must also protect that value throughout its lifecycle.

For example, to allow a user to **borrow books at the desk**, only an account identifier, borrowing eligibility status, and transaction history may be needed. **Home address, continuous location tracking, or government ID details** should not be collected by default unless there is a specific business purpose.

### 17.1. Data Minimization

For every personal attribute, ask:

- Is it needed to **perform the committed functionality**?
- Can an internal identifier or reduced-detail value be used instead of the raw data?
- Who needs to read, edit, or export the information?
- How long does it need to be retained; how is it handled once its purpose ends?
- Does the value appear in URLs, logs, backups, or reports?

**Not storing** an unnecessary field is usually safer than trying to protect a field the system has no reason to use.

### 17.2. Distinguishing IDs from Secrets

`user_id` helps identify a record, but should not be the sole secret granting access to a user's information. Access rules must be checked **against the requester and the specific target object**.

If authentication data such as passwords exists, do not design a field storing plaintext passwords. Authentication models require separate secure storage and verification policies; a data-structures lesson cannot treat credentials as ordinary strings to be logged or returned in APIs.

### 17.3. Historical Data Must Have a Lifecycle Policy

Storing loan history supports auditing and dispute resolution, but also increases information about personal activity. Define:

- The purpose requiring history retention.
- Who is permitted to view it.
- Retention period and deletion/anonymization rules per applicable requirements.
- Which data needs long-term retention as **statistics detached from personal identity**.

For example, wanting to know "number of borrows by genre this year" can use aggregated data without user identities in an analytics table, if the goal is solely statistics.

### 17.4. Beware of Seemingly Harmless Data

Combining several individually low-sensitivity fields can increase the ability to identify an individual. Therefore, adding attributes "for convenient future analytics" should be evaluated across **the overall dataset**, not just field by field.

## 18. Testing Model Quality with Real Data and Real Questions

A model can look very reasonable on a diagram and still fail on edge-case data. It should be verified at multiple levels.

### 18.1. Testing Representation of Normal Cases

Create a small dataset:

```text
Book BK-127: "Introduction to Algorithms"
  Copy CP-018: GOOD, currently borrowed by U-007
  Copy CP-019: GOOD, not borrowed
  Copy CP-020: DAMAGED, not borrowed

User U-007: "Minh"

Loan LN-101:
  copy_id = CP-018
  user_id = U-007
  borrowed_at = timestamp T0
  due_at = timestamp T1 with T1 > T0
  ended_at = NULL
```

Under the availability rules in section 11:

- BK-127 has **3 physical copies**.
- There is **1 available copy**: `CP-019`.
- There is **1 borrowed copy**: `CP-018`.
- There is **1 damaged copy**: `CP-020`.

If the model only stores `book_count = 3` or `available_count = 1` without knowing which copy has which state, it cannot answer all questions about book copies.

### 18.2. Testing Edge Cases

| Case | Evaluation Question |
| --- | --- |
| Book with no physical copies yet | Does the system allow a Book to exist when Copy count is 0? |
| Two books with the same title | Is title confused with a unique key? |
| Codes `"000127"` and `"127"` | Are identification rules preserved properly? |
| User changes display name | Do old loans still reference the right account? |
| Copy lost while on loan | Are physical condition and loan status modeled independently? |
| Returning a book on time | Does the system distinguish exact timestamps from calendar dates? |
| Two requests borrowing the same copy | What constraint prevents simultaneously creating two open loans? |
| `NULL` value | Is it understood as unknown/not yet occurred rather than 0 or False? |
| Deleting a book | What happens to physical copies and historical loans? |
| One author writing many books | Is the many-to-many relationship modeled accurately? |

Edge cases help uncover both **missing attributes** and **missing relationships/constraints**. Sometimes the solution is not adding a column, but introducing a new entity.

### 18.3. Checking Consistency with Queries

With the PostgreSQL schema in section 11, we can write a query verifying that no copy has two open loans:

```sql
SELECT copy_id, COUNT(*) AS open_loans
FROM loans
WHERE ended_at IS NULL
GROUP BY copy_id
HAVING COUNT(*) > 1;
```

The result **must be empty** if the invariant is respected. The conditional unique index in section 11 aims to protect exactly this at the data layer.

We can also check certain temporal relationships:

```sql
SELECT loan_id
FROM loans
WHERE due_at <= borrowed_at
   OR (ended_at IS NOT NULL AND ended_at < borrowed_at);
```

These queries illustrate how to express **what must never happen**. They cannot by themselves prove the entire model correct if there are rules not expressed in the schema or left unchecked.

### 18.4. Testing Answerability of Requirements

A useful acceptance criterion for a model is:

> "Given a representative test dataset, every stated business question can be answered accurately from stored or derived fields, without guessing state absent from the data."

Try writing **queries or algorithms** to answer every question in section 4. If you have to add an assumption like "book titles are always unique" when the specification never said so, the model may be missing an identifier.

### 18.5. Data Quality Differs from Model Quality

A valid schema can still contain bad data due to input errors, synchronization, or migration. Conversely, a clean dataset does not prove the schema will handle new cases properly.

Distinguish:

- **Model quality:** accurately describes concepts, constraints, and relationships.
- **Data quality:** actual values are complete, valid, consistent, and timely.
- **Implementation quality:** source code, transactions, indexes, and services adhere to the model.

All three layers must support one another, yet none can replace the others.

## 19. End-to-End Model Design Process

We summarize the method into eight steps applicable to many domains beyond libraries.

### Step 1 — List Questions and Operations

Do not start by drawing ten tables. Write down what the system must **read, change, enforce as invariants, and explain**.

For example: search books, borrow a copy, return a copy, query history, count availability.

### Step 2 — Identify Business Concepts

Clarify the nouns:

```text
BOOK ≠ COPY ≠ LOAN
USER ≠ LOAN
```

Distinguish objects with independent identity from descriptive attributes; do not merge objects just because they appear on the same screen.

### Step 3 — Map Relationships and Lifecycles

Determine:

- One-to-one, one-to-many, many-to-many relationships.
- Minimum/maximum allowed cardinalities.
- Starting, changing, and ending states.
- Can an entity exist independently when another entity has not appeared yet?

For example, a book may not have any copies yet; a loan must reference a valid copy and user.

### Step 4 — Select Attributes by Queries and Invariants

For each entity, write a table:

```text
Attribute   | Why Needed  | Type/Unit | Required? |
Data Source | When Changed| Constraints| Who Can View?
```

Attributes without a valid purpose or source should be questioned before storing.

### Step 5 — Define Keys and Missing-Value Policies

Verify stable identity, avoiding merging distinct entities. Explicitly decide on `NULL`, 0, empty strings, and not-applicable states.

### Step 6 — Choose Logical and Physical Representations

If using a relational database, design foreign keys, `CHECK` constraints, and relationships needing transactions. If using nested documents, evaluate independent updates and cross-references. Add indexes when there is evidence of query demand.

### Step 7 — Dry-Run Queries and Edge Cases

Create small data capable of exposing flaws:

- Two people with the same name.
- Two copies of the same book.
- One borrowed copy and one damaged copy.
- Past loans, new loans, incomplete data.
- Concurrent operations.

If a valid case cannot be represented, the model is incomplete. If the model allows an invalid state without any control mechanism, add constraints or procedures.

### Step 8 — Define Evolution and Operations

Specify who owns each piece of data, synchronization methods, error correction, versioning, retention policies, and reconciliation methods. A good model is one that can be **kept correct over time**, not just one that produces valid sample data once.

## 20. Common Mistakes When Selecting Attributes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Storing all info that "might be useful later". | Complexity, redundant data, and data protection risks. | Trace attributes back to specific requirements. |
| Storing only book title, omitting physical copy ID. | Cannot track individual copies and current borrowers. | Separate `Book` and `Copy`. |
| Using book title or person's name as a key. | Collisions and errors upon renaming. | Use stable identifiers; keep names as attributes. |
| Storing identifiers with leading zeros as numbers. | Loss of formatting or merging different codes. | Define codes as strings per contract. |
| Merging "damaged" and "borrowed" into one status field. | Cannot express two independent aspects simultaneously. | Separate physical condition and loan relationship. |
| Storing `is_overdue` with no update mechanism. | Stale values as time passes. | Derive on read or cache with a policy. |
| Using `NULL` for both "unknown" and "not applicable". | Misinterpretation in APIs and reports. | Define missing states clearly. |
| Confusing `0` with an unknown value. | Reporting 0 books when inventory hasn't been counted. | Represent uncounted status separately. |
| Not stating units for numbers/time. | Wrong comparisons, wrong conversions, overflow, or rounding errors. | Document type, unit, timezone, and precision. |
| Storing multiple copies of one fact without syncing. | Contradictory data after updates. | Choose a source of truth and cache/reconciliation rules. |
| Drawing only relationships, omitting invariants. | Two loans may use the same copy. | Turn requirements into constraints and transactions. |
| Merging work, edition, and physical copy. | Incorrect history, ISBNs, or per-edition counts. | Separate entities according to real requirements. |
| Dropping history because only current state is needed. | Unable to explain the past and disputes. | Determine audit needs before deciding to overwrite. |
| Assuming all database types have identical guarantees. | False assumptions about transactions and integrity. | Check specific DBMS capabilities and architecture. |
| Renaming a field while silently changing its meaning. | Breaks contracts with legacy services. | Manage versioning, data migration, and compatibility tests. |
| Treating a valid schema as complete proof of correctness. | Ignores permissions, concurrency, and multi-record rules. | Also test business logic and realistic data. |

## 21. Practice Exercises and Solutions

### Exercise 1 — Extracting Entities from Requirements

Requirement:

> "A bookstore sells many book titles. Each title can have multiple editions. Each edition has an ISBN, yet the same edition may be sold across multiple purchase batches with different purchase prices."

Identify the entities to consider and explain why `Book(title,isbn,purchase_price)` alone should not be used.

**Solution:** consider `Work/Book`, `Edition`, and `InventoryBatch` or an equivalent receiving batch entity. Purchase price belongs to the **receiving batch**, not necessarily as a fixed attribute of a work or edition. Storing only one purchase price prevents representing two batches with the same ISBN having different prices.

### Exercise 2 — Required, Optional, and Derived Attributes

For a loan, classify:

```text
loan_id, copy_id, user_id,
borrowed_at, due_at, ended_at, is_overdue
```

**Solution:** in the example model, the first five fields are required when creating a loan; `ended_at` is absent while the loan is open and present when ended; `is_overdue` can be derived from `due_at`, `ended_at`, and the current time. If the business includes reservations or approval states, adjust the model instead of mechanically applying this classification.

### Exercise 3 — Spotting Poor Key Selection

A system uses `user_name` as the primary key, yet two users are named "An" and one user changes their display name. Propose an improvement.

**Solution:** create a unique, stable `user_id` and store `user_name` as a descriptive attribute. Loans reference `user_id`; renaming does not alter historical relationships. Authorization must still rely on authenticated identity, not merely a client-supplied ID string.

### Exercise 4 — Modeling Missing Attributes

An inventory app records:

```text
available_count = 0
```

for both warehouses that have been counted and confirmed empty, and warehouses that have not yet been counted. Explain the flaw and propose a model.

**Solution:** the two situations carry different meanings. One can use `counted_at` to indicate whether counting occurred, or an `inventory_state` status with explicit values; use the count `0` only when **it is known** there is no stock. Specify how it updates on borrow/return operations and recounts.

### Exercise 5 — Choosing a Model for Many-to-Many Relationships

A book can have many authors; an author can contribute to many books. A contributor's role can be lead author or editor.

**Solution:** create `Author(author_id,name)` and the relation `BookContributor(book_id,author_id,role)`. Choose the key or unique constraint according to the rule "how many roles can one person hold in the same book". Do not stuff authors into a comma-separated string if the business needs to search and manage individuals accurately.

### Exercise 6 — Which Questions Cannot Be Answered?

Given the model:

```text
Book(book_id, title, available_count)
```

Evaluate answerability for:

1. "What is this book's title?"
2. "How many copies remain?"
3. "Where is copy with barcode CP-018?"
4. "Which copies has user U-007 ever borrowed?"

**Solution:** (1) yes. (2) yes, if `available_count` is well-defined and reliably maintained. (3) and (4) lack sufficient information because there is no `Copy` or `Loan` entity. Individual copy locations and history cannot be inferred from an aggregate counter.

### Exercise 7 — Detecting Invalid States

For `Loan`, the system receives:

```text
borrowed_at = 2026-11-29T09:00:00Z
due_at      = 2026-11-28T09:00:00Z
ended_at    = NULL
```

State the violated invariant.

**Solution:** `due_at` is earlier than `borrowed_at`, violating the rule that the due date must be after the borrow timestamp. Validate at the business layer and/or via data constraints. If historical correction workflows exist, clearly interpret the meaning of the timestamps.

### Exercise 8 — Distinguishing Derived Attributes and Historical Data

A library wants to know:

1. Is the **current** loan overdue?
2. When a loan was closed, how much **late fee did the staff inform the borrower of**?

Should a single `is_overdue` field simply be used and recomputed at all times?

**Solution:** question (1) can be computed from the due date and current status. Question (2) may require **a record of the business outcome at closing time** (amount, calculation rule, approver, or transaction reference). Recomputing under a new fee policy will not necessarily reproduce the historical decision. These are two different kinds of data: **current derived state** and **finalized historical event/value**.

### Exercise 9 — Evaluating Data Embedding

A service stores all book copies and all borrowing history inside **a single JSON document for the book**. Every return of a copy requires rewriting the large document.

Analyze when this approach is disadvantageous.

**Solution:** if a book has many copies, many loans, and loans are updated independently, the document can grow large and suffer write contention across concurrent requests. A referencing model `Book → Copy → Loan` may fit better. However, for small child data that rarely changes and is always read with the parent, embedding can be advantageous. Do not judge based solely on one technology or small sample size.

### Exercise 10 — Designing Tests for the "One Open Loan per Copy" Invariant

Propose test cases for:

1. A copy that has never been borrowed.
2. A copy that currently has an open loan.
3. A copy whose previous loan has ended, and is then borrowed again.
4. Two simultaneous requests wanting to borrow the same copy.

**Solution:** (1) can create the first loan if conditions are met. (2) must not create another open loan. (3) can create a new loan while historical records remain intact. (4) cannot end in a final state with two open loans sharing `copy_id`; verify both the business result and the constraint at the authoritative store.

## 22. Pre-Implementation Attribute Selection Checklist

| Question | Passing Criterion |
| --- | --- |
| Specification | Has a list of queries, operations, and edge cases to support. |
| Concepts | Each entity has a clear meaning and does not merge distinct objects. |
| Identity | Keys are unique and stable within the required scope. |
| Attributes | Each field has a clear purpose, type, unit, and data source. |
| Missing values | Distinguishes 0, unknown, not yet occurred, and not applicable. |
| Relationships | Specifies 1–1, 1–many, many–many cardinalities and accompanying constraints. |
| Invariants | Clearly states which states are disallowed, including across multiple records. |
| State and history | Determines what is computed on read and what must be recorded over time. |
| Duplicated data | Has a source of truth and synchronization/denormalization policies. |
| Privacy | Collects only what is needed, defines access permissions and data lifecycle. |
| Performance | Evaluates query/update patterns and indexes when load evidence exists. |
| Compatibility | Has plans for schema/API changes and older-version data. |
| Verification | Sample queries, boundary tests, and constraint checks can all be executed. |

## 23. Summary

**Data modeling** is not about listing as many columns as possible or picking a currently popular database. It is about **choosing the facts that need to be represented** so the system answers questions accurately and maintains valid state over time.

Key principles:

- **Start from business questions.** Attributes need a reason to exist: queries, constraints, history, or operational requirements.
- **Distinguish entities from attributes.** Books, copies, and loans have distinct identities and lifecycles.
- **Define semantics, not just data types.** An integer might be a counter or an amount of money; a string might be a display name or an identifier that must preserve leading zeros.
- **Keep data consistent.** Choose keys, relationships, and invariants; avoid storing one fact in multiple places without a synchronization mechanism.
- **Distinguish base, derived, and historical data.** Time-varying attributes do not always need to be stored as static flags; finalized business outcomes may require separate historical records.
- **Choose representations matching operations.** Relational, document, graph, or key-value models carry different trade-offs for querying, integrity, and updates.
- **Protect data by design.** Collect only what is sufficient, control access, define retention lifecycles, and handle changes according to policy.

Whenever you prepare to add a new attribute to a system, ask: **"Which exact question does this data help answer? Which entity or relationship does it belong to? If it is not stored or if its value changes, what capability will the system lose? And how do we guarantee that what is stored remains accurate?"** Asking those questions is an important step from programming with loose variables to designing verifiable, reliably operated data models.
