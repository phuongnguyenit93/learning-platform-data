# Superkeys, Candidate Keys, Primary Keys, and Alternate Keys

## Learning Objectives

After this lesson, learners can:

1. Explain the differences among a **superkey**, **candidate key**, **primary key**, and **alternate key** in the relational model.
2. Check the two conditions of **uniqueness** and **minimality** to identify candidate keys; recognize composite keys and attribute sets that are only superkeys.
3. Distinguish an **alternate key** from a **surrogate key**, two terms that are sometimes mistranslated interchangeably in Vietnamese.
4. Express keys in SQL using `PRIMARY KEY`, `UNIQUE`, and `NOT NULL`; understand the limitations related to `NULL` and foreign keys.
5. Choose an appropriate key based on business rules, data mutability, integrity, and long-term operational cost.

This lesson belongs to the **Keys and Identifiers** chapter in the `DATABASE_FUNDAMENTALS` module. Key concepts form the foundation for table design, duplicate control, linking data via foreign keys, normalization, and reliable SQL queries.

## 1. Why Does a Row Need to Be Identified?

Suppose an online learning platform stores learner information:

| ma_hv | ma_ho_so | email_dang_nhap | ho_ten |
| --- | --- | --- | --- |
| HV001 | HS1001 | an@example.org | Nguyễn An |
| HV002 | HS1002 | binh@example.org | Trần Bình |
| HV003 | HS1003 | chi@example.org | Lê Chi |

If a staff member asks to "update the profile of **Nguyễn An**", the system should not search solely by `ho_ten`: multiple people can share the same name. We need attributes capable of **accurately distinguishing a single tuple** across all valid states of the relation.

Assume the business rules for this example:

- `ma_hv` is issued uniquely to each learner, cannot be empty, and cannot be duplicated.
- `ma_ho_so` is also issued uniquely to each learner, cannot be empty, and cannot be duplicated.
- `email_dang_nhap` is normalized according to system policy, is mandatory, and is unique across all learners.
- `ho_ten` can be duplicated; there is no constraint guaranteeing that `ho_ten` uniquely identifies a learner.

Under these assumptions, the system has **multiple valid ways to identify** a learner. The relational model assigns precise names to these identification options.

> **First principle:** You cannot conclude that a column is a key merely because sample data **currently** has no duplicates. A key is a **constraint that must hold across all permitted data states**, based on business semantics and the schema.

## 2. Conceptual Framework: Attribute Sets and Uniqueness

Let `R(A_1, A_2, \ldots, A_n)` be a relation schema with attribute set `U = \{A_1, A_2, \ldots, A_n\}`. An attribute set `K \subseteq U` is used to identify tuples if two distinct tuples cannot have the same values across all attributes of `K` in any valid state.

In the language of **functional dependencies**, this can be expressed as:

\[
K \rightarrow U
\]

meaning that the values of `K` determine the values of every attribute in the relation. This is a statement about a **logical constraint**; it does not merely mean that some `SELECT` query currently returns distinct values.

For example, consider the schema:

```text
HOC_VIEN(
  ma_hv,
  ma_ho_so,
  email_dang_nhap,
  ho_ten
)
```

Assume `ma_hv`, `ma_ho_so`, and `email_dang_nhap` are all unique and mandatory. Then each of the following sets can identify a learner:

```text
{ma_hv}
{ma_ho_so}
{email_dang_nhap}
{ma_hv, ho_ten}
{ma_hv, ma_ho_so}
{ma_hv, ma_ho_so, email_dang_nhap, ho_ten}
```

However, these attribute sets **do not play the same role**: some contain redundant attributes, while others are minimal identifiers.

## 3. Superkey: Sufficient to Distinguish Tuples

A **superkey** is a set of one or more attributes capable of **uniquely identifying each tuple** in all valid states of a relation.

In the `HOC_VIEN` example:

- `{ma_hv}` is a superkey because `ma_hv` is unique.
- `{ma_hv, ho_ten}` is also a superkey: adding the name does not remove its ability to distinguish tuples.
- `{ma_ho_so, email_dang_nhap}` is also a superkey.
- `{ho_ten}` is **not** a superkey, because two learners can have the same full name.

### 3.1. The "Adding Attributes Still Yields a Superkey" Property

If `K` is a superkey and `K \subseteq S \subseteq U`, then `S` is also a superkey. Because the larger set already contains sufficient identifying information, adding attributes cannot make two tuples that were distinct under `K` become identical under `S`.

For example:

```text
Base superkey:            {ma_hv}
Adding an attribute:      {ma_hv, ho_ten}
Adding more attributes:   {ma_hv, email_dang_nhap, ho_ten}
```

All of them are superkeys, but `ho_ten` or `email_dang_nhap` in the larger sets may be **unnecessary** to preserve uniqueness.

### 3.2. A Superkey Is Not Necessarily a Good Key to Use

In theory, the set of all attributes of a relation that permits no duplicate tuples is a superkey. However, identifying rows by every field is inconvenient: names, addresses, or descriptions can change and complicate references from other tables.

Therefore, we need a stricter concept to eliminate redundant attributes.

## 4. Candidate Key: A Minimal Superkey

A **candidate key** is a **minimal superkey with respect to set inclusion**:

1. **Uniqueness:** The attribute set `K` uniquely identifies a tuple.
2. **Minimality:** If **any single attribute** is removed from `K`, the remaining set **no longer** guarantees uniqueness.

Written concisely:

\[
\begin{aligned}
&K \rightarrow U,\\
&\forall K' \subsetneq K,\quad K' \not\rightarrow U.
\end{aligned}
\]

For `HOC_VIEN` in the example, the following sets are all **candidate keys**:

```text
{ma_hv}
{ma_ho_so}
{email_dang_nhap}
```

Each set has only one attribute, and that attribute is guaranteed unique by business rules. Conversely, `{ma_hv, ho_ten}` is **not** a candidate key because removing `ho_ten` still leaves `{ma_hv}` as a superkey.

| Attribute Set | Unique? | Minimal? | Conclusion |
| --- | --- | --- | --- |
| `{ma_hv}` | Yes | Yes | Candidate key and superkey. |
| `{email_dang_nhap}` | Yes | Yes | Candidate key and superkey. |
| `{ma_hv, ho_ten}` | Yes | No | Superkey only. |
| `{ma_hv, ma_ho_so}` | Yes | No | Superkey only. |
| `{ho_ten}` | Not guaranteed | Not applicable | Not a superkey. |

### 4.1. "Minimal" Does Not Mean "Fewest Columns Across All Keys"

The minimality condition of a candidate key means that **none of its own attributes can be dropped while preserving uniqueness**, not that "all candidate keys have the same number of columns" or "only the key with the fewest columns in the entire table is chosen."

A relation can simultaneously have:

- A single-column candidate key, such as `{ma_ban_ghi}`.
- A two- or three-column candidate key, such as `{ma_hv, ma_hp, hoc_ky}`, if **no proper subset** of those three attributes can identify a tuple.

Both are candidate keys when the corresponding constraints hold. Dropping an attribute from a composite key breaks uniqueness, even if **another** shorter key exists outside that set.

### 4.2. A Relation Can Have Multiple Candidate Keys

Each candidate key is a valid identification option. Having multiple options lets us choose a key convenient for querying, maintenance, and referencing, while also requiring us to protect all business uniqueness rules.

A key is only a candidate when a **guaranteeing rule** exists. If a company allows two users to share an email address, then `email_dang_nhap` is no longer a candidate key even if the current data has no duplicates yet.

## 5. Primary Key: The Candidate Key Chosen as the Main Identifier

A **primary key** is **one candidate key** chosen by the designer to serve as the official identifier for a relation/table.

For `HOC_VIEN`, we can choose `ma_hv` as the primary key:

```text
Candidate keys:
  {ma_hv}
  {ma_ho_so}
  {email_dang_nhap}

Chosen primary key:
  {ma_hv}
```

In SQL, `PRIMARY KEY` enforces important rules:

- **Uniqueness**: no two rows may have the same primary key value (or the same tuple of values for a composite primary key).
- **No `NULL`**: every component of the primary key must have a non-`NULL` value.
- **One primary key declaration per table**: that key may consist of one column or multiple columns.
- In common RDBMSs such as PostgreSQL, declaring a primary key also creates an appropriate index mechanism to enforce uniqueness.

**The primary key is not inherently the "most special" attribute.** It is a **design choice** among the candidate keys. Many systems choose a key with high stability, reasonable size, and minimal dependence on business policies.

### 5.1. Does Having a Primary Key Automatically Sort Data by the Key?

No. In the relational model, tuples **have no logical order**. An index used for lookup does not impose a fixed order on SQL query results.

```sql
SELECT ma_hv, ho_ten
FROM hoc_vien
ORDER BY ma_hv;
```

If data needs to be displayed in ascending order by code, you must explicitly specify `ORDER BY`. Do not rely on the incidental order returned by a `SELECT` without `ORDER BY`.

## 6. Alternate Key: A Candidate Key Not Chosen as the Primary Key

In the context of **superkey – candidate key – primary key – alternate key**, the term **alternate key** refers to a **remaining candidate key after the primary key is chosen**.

For `HOC_VIEN`:

| Attribute / Attribute Set | Role |
| --- | --- |
| `{ma_hv}` | Candidate key **chosen as the primary key**. |
| `{ma_ho_so}` | Candidate key **not chosen**; it is an alternate key. |
| `{email_dang_nhap}` | Candidate key **not chosen**; it is an alternate key. |

This **does not mean** the two alternate keys are allowed to have duplicates. They must still be unique and capable of identifying a tuple, because they are candidate keys first and foremost.

### 6.1. Alternate Key Is Different from Surrogate Key

A common point of confusion in Vietnamese documentation is that the phrase "khóa thay thế" is sometimes also used to translate **surrogate key**. These two concepts are different:

| English Term | Recommended Term | Meaning |
| --- | --- | --- |
| **Alternate key** | **Alternate key** (in this lesson, also called *unselected candidate key*). | A valid candidate key that is **not** the primary key. |
| **Surrogate key** | **Surrogate key / artificial key** to avoid confusion. | A system-generated identifier with no direct business meaning, such as an auto-increment ID or UUID. |
| **Natural key** | **Natural key**. | An attribute set that has business meaning and satisfies uniqueness/minimality, such as a business-issued file code. |

Example:

```text
ma_hv            = 10001              # Can be a surrogate PK if system-generated
ma_ho_so         = "HS2026-001"       # Natural candidate key, alternate if not chosen as PK
email_dang_nhap  = "an@example.org"   # Candidate/alternate only when uniqueness is guaranteed
```

**A surrogate key can itself be the primary key** (which is very common); it is not automatically an alternate key. Conversely, an **alternate key** can be either a natural key or a surrogate key depending on the model, because "alternate" describes its **role when selecting the primary key**.

### 6.2. An Alternate Key Can Be Used for Queries or Be Referenced

If `ma_ho_so` is unique and non-empty, the application can still look up a profile by this code even though the primary key is `ma_hv`. In many RDBMSs, a foreign key can reference columns with an appropriate `UNIQUE` constraint rather than only referencing `PRIMARY KEY`.

However, using a mutable business attribute as a foreign key target can create extra work updating references. This is one reason many systems use a stable identifier as the primary key and preserve business uniqueness rules via alternate keys.

## 7. Relationship Among the Four Key Types

```mermaid
flowchart TD
    S["Superkey<br/>Uniquely identifies a tuple"] --> C["Candidate Key<br/>Minimal superkey"]
    C --> P["Primary Key<br/>One selected candidate key"]
    C --> A["Alternate Key<br/>Remaining candidate keys"]
    S --> E["Non-minimal superkeys<br/>Contain redundant attributes"]
```

The diagram above illustrates **role relationships**, not an object inheritance hierarchy:

1. **Every candidate key is a superkey.**
2. **Not every superkey is a candidate key**, because a superkey may contain redundant attributes.
3. **A primary key is one chosen candidate key** among the available candidates.
4. **The remaining candidate keys are alternate keys** if they are not chosen as the primary key.
5. A SQL table might **omit declaring a `PRIMARY KEY`**, even though logically there are attribute sets that identify rows. That is usually a design omission for an entity table requiring identification, not proof that the data has no logical candidate keys.

## 8. Composite Keys: When a Single Attribute Is Not Enough

Consider the course enrollment relation:

```text
DANG_KY(ma_hv, ma_hp, hoc_ky, ngay_dang_ky)
```

Business assumption: **each learner may enroll in a course at most once per semester**, but may retake the course in another semester.

| ma_hv | ma_hp | hoc_ky | ngay_dang_ky |
| --- | --- | --- | --- |
| HV001 | DB101 | 2026-1 | 2026-01-15 |
| HV001 | NET102 | 2026-1 | 2026-01-16 |
| HV001 | DB101 | 2026-2 | 2026-08-20 |
| HV002 | DB101 | 2026-1 | 2026-01-17 |

Analysis:

- `{ma_hv}` is not unique because HV001 has multiple enrollments.
- `{ma_hv, ma_hp}` is not unique because HV001 took DB101 in two semesters.
- `{ma_hp, hoc_ky}` is not unique because multiple learners enroll in the same course in the same semester.
- `{ma_hv, ma_hp, hoc_ky}` is **guaranteed unique by the business rule**. Under the assumptions above, removing any single component no longer guarantees uniqueness.

Therefore, `{ma_hv, ma_hp, hoc_ky}` is a **composite candidate key**. If chosen as the primary key, it is a **composite primary key**.

### 8.1. Adding an Auto-Generated ID Does Not Eliminate the Business Key

Suppose the design adds an auto-generated `id` for easier referencing:

```text
DANG_KY(id, ma_hv, ma_hp, hoc_ky, ngay_dang_ky)
```

Then there can be two candidate keys:

```text
{id}                         # Chosen primary key; surrogate key
{ma_hv, ma_hp, hoc_ky}       # Another candidate key; composite alternate key
```

An auto-generated identifier only prevents duplicate `id` values; it **does not automatically prevent** two rows from having the same `(ma_hv, ma_hp, hoc_ky)` tuple. You must add `UNIQUE` on that column tuple when the business requires it.

## 9. Implementation in SQL: Primary Key and Alternate Keys

The following examples use **PostgreSQL**. Syntax may differ across DBMSs, but the meaning of keys and constraints is a shared foundation of the relational model.

### 9.1. A Learner Table with Three Candidate Keys

```sql
CREATE TABLE hoc_vien (
    ma_hv BIGINT GENERATED ALWAYS AS IDENTITY,
    ma_ho_so VARCHAR(30) NOT NULL,
    email_dang_nhap VARCHAR(254) NOT NULL,
    ho_ten TEXT NOT NULL,
    PRIMARY KEY (ma_hv),
    CONSTRAINT uq_hoc_vien_ho_so UNIQUE (ma_ho_so),
    CONSTRAINT uq_hoc_vien_email UNIQUE (email_dang_nhap)
);

INSERT INTO hoc_vien (ma_ho_so, email_dang_nhap, ho_ten)
VALUES
    ('HS1001', 'an@example.org',   'Nguyễn An'),
    ('HS1002', 'binh@example.org', 'Trần Bình'),
    ('HS1003', 'chi@example.org',  'Lê Chi');
```

In this design:

- `ma_hv` is the **primary key** and is auto-generated via identity; in business terms, it is a **surrogate key**.
- `ma_ho_so` and `email_dang_nhap` are **alternate keys**, assuming all profiles/emails correspond to a unique learner, cannot be empty, and are properly constrained.
- `PRIMARY KEY` also enforces `NOT NULL` on `ma_hv`.
- The two alternate keys are protected by **`UNIQUE` combined with `NOT NULL`**, because `UNIQUE` alone is not sufficient to represent a mandatory identifier in PostgreSQL.

Example lookup by alternate key:

```sql
SELECT ma_hv, ma_ho_so, ho_ten
FROM hoc_vien
WHERE email_dang_nhap = 'an@example.org';
```

Example constraint error:

```sql
-- PostgreSQL: fails due to duplicate ma_ho_so from an existing learner.
-- Run separately to observe the error.
INSERT INTO hoc_vien (ma_ho_so, email_dang_nhap, ho_ten)
VALUES ('HS1001', 'moi@example.org', 'Người mới');
```

If emails must be unique **case-insensitively**, you need to design normalization/collation rules or an appropriate index/constraint mechanism. A plain `UNIQUE(email_dang_nhap)` on a text column is not by default equivalent to every organization's and every DBMS's account uniqueness policy.

### 9.2. Auto-Generated Primary Key and Composite Alternate Key in the Enrollment Table

```sql
CREATE TABLE hoc_phan (
    ma_hp VARCHAR(20) PRIMARY KEY,
    ten_hp TEXT NOT NULL
);

CREATE TABLE dang_ky (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ma_hv BIGINT NOT NULL REFERENCES hoc_vien(ma_hv),
    ma_hp VARCHAR(20) NOT NULL REFERENCES hoc_phan(ma_hp),
    hoc_ky VARCHAR(20) NOT NULL,
    ngay_dang_ky DATE NOT NULL,
    CONSTRAINT uq_dang_ky_nghiep_vu UNIQUE (ma_hv, ma_hp, hoc_ky)
);
```

Two distinct levels of protection:

1. `PRIMARY KEY (id)` guarantees **each row has its own ID**.
2. `UNIQUE (ma_hv, ma_hp, hoc_ky)` together with `NOT NULL` guarantees **no duplicate enrollment in the same course in the same semester**.

Test operations:

```sql
INSERT INTO hoc_phan (ma_hp, ten_hp)
VALUES ('DB101', 'Cơ sở dữ liệu cơ bản');

-- Assume learner HS1001 has ma_hv = 1.
INSERT INTO dang_ky (ma_hv, ma_hp, hoc_ky, ngay_dang_ky)
VALUES (1, 'DB101', '2026-1', DATE '2026-01-15');

-- Same learner, course, and semester: rejected even though auto-generated id differs.
-- Run this statement separately to observe the error:
INSERT INTO dang_ky (ma_hv, ma_hp, hoc_ky, ngay_dang_ky)
VALUES (1, 'DB101', '2026-1', DATE '2026-01-16');

-- Different semester: valid under the example rule.
INSERT INTO dang_ky (ma_hv, ma_hp, hoc_ky, ngay_dang_ky)
VALUES (1, 'DB101', '2026-2', DATE '2026-08-20');
```

Assuming `ma_hv=1` relies on the sequence starting at its default with no prior data. In a real application, retrieve the actual ID via `RETURNING` or by querying by file code rather than hardcoding an ID without verification. PostgreSQL will also put a transaction into an aborted state after a failed statement if running inside a transaction; isolate error-testing statements or use `ROLLBACK`/savepoints before continuing.

### 9.3. A Foreign Key Can Reference an Alternate Key

If `hoc_vien.ma_ho_so` has an appropriate `UNIQUE` constraint, another table can reference it by file code:

```sql
-- PostgreSQL: referencing a UNIQUE column is allowed as a foreign key target.
CREATE TABLE yeu_cau_ho_so (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ma_ho_so VARCHAR(30) NOT NULL REFERENCES hoc_vien(ma_ho_so),
    noi_dung TEXT NOT NULL
);
```

This illustrates that an alternate key is still a **valid identifier**. However, when `ma_ho_so` can be edited for business reasons, related references must be updated or an appropriate `ON UPDATE` policy must be applied. Choosing whether to reference the primary key or an alternate key should be based on stability and integration requirements, not merely on whether the column has `UNIQUE`.

## 10. `UNIQUE`, `NULL`, and Differences Between Theory and SQL

In the classical relational model, a candidate key provides a value to identify each tuple; SQL's three-valued logic `NULL` is not treated as a normal identifying value.

In **PostgreSQL**, a standard `UNIQUE` constraint **allows multiple `NULL` values**, unless another constraint or mechanism is specified. Therefore, a `UNIQUE` column that allows `NULL` **is not sufficient to claim it is a mandatory candidate key for every row**.

Example:

```sql
CREATE TABLE khach_hang_lien_he (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    so_dien_thoai TEXT UNIQUE
);

-- PostgreSQL: both rows are valid because so_dien_thoai allows NULL.
INSERT INTO khach_hang_lien_he (so_dien_thoai)
VALUES (NULL), (NULL);
```

If a phone number is mandatory and each number belongs to only one customer:

```sql
-- For an existing table, run only after cleaning up existing NULLs.
ALTER TABLE khach_hang_lien_he
ALTER COLUMN so_dien_thoai SET NOT NULL;
```

You must populate or remove `NULL` rows before applying `NOT NULL`; otherwise the statement will be rejected. PostgreSQL 15+ also supports `UNIQUE NULLS NOT DISTINCT` when you want `NULL`s to be treated as not distinct during uniqueness checks; **even that still does not make a nullable column a mandatory identifier**.

DBMSs have different rules for `NULL` in `UNIQUE`, data types, collations, and indexes. When migrating schemas, check product specifics rather than assuming all systems handle missing values like PostgreSQL.

### 10.1. How Are `UNIQUE` and `PRIMARY KEY` Similar and Different?

| Criterion | `PRIMARY KEY` | `UNIQUE` |
| --- | --- | --- |
| Guarantees uniqueness | Yes. | Yes, according to the DBMS's `NULL`/collation semantics. |
| Disallows `NULL` | Yes, across all component columns. | Not by default in PostgreSQL; combine with `NOT NULL` if needed. |
| Declarations per table | At most one primary key. | Multiple `UNIQUE` constraints can be declared. |
| Can span multiple columns | Yes. | Yes. |
| Logical role | Selected main identifier. | Can protect an alternate key or another uniqueness rule. |
| Can be referenced by a foreign key | Yes, per DBMS rules. | Possible, if DBMS conditions are met. |

For a composite key, the components **do not each need to be individually unique**. `UNIQUE (ma_hv, ma_hp, hoc_ky)` checks the combined tuple of values; `ma_hv` can still repeat across many enrollments.

## 11. How to Choose a Primary Key Among Multiple Candidate Keys

All candidate keys satisfy uniqueness and minimality, but they are not necessarily **equally convenient in operation**.

| Criterion | Question to Check | Design Consequence |
| --- | --- | --- |
| **Stability** | Can the value change due to email edits, file code changes, or organizational mergers? | Frequently changing keys complicate foreign key updates and integrations. |
| **Size** | Is the key a `BIGINT`, a long string, or a 3–5 field tuple? | Wide/composite keys can increase index, join, and reference overhead. |
| **Mandatory presence** | Could a record ever lack an email or ID document? | If so, do not treat that field as a mandatory candidate key without changing the model. |
| **Long-term uniqueness** | Does policy allow reusing codes after an account is deleted? | Uniqueness conditions must be clearly defined across all data and the lifecycle. |
| **Semantics** | Does the key carry sensitive data or risk exposure via APIs? | Consider internal IDs, access control, and public identifiers. |
| **Distributed generation** | Do multiple services create records concurrently and need to avoid collisions? | Choose an appropriate ID allocation mechanism; uniqueness still needs enforcement. |
| **Schema changes** | Are tables already referencing the current key? | Changing a primary key on large datasets may require multi-step migrations. |

### 11.1. When to Choose a Natural Key

A natural key can be a great fit if business rules guarantee it is **unique, never missing, and stable**. For example, a country code from a standard catalog appropriate for the application's scope can serve as the primary key; there is no need to blindly add an auto-increment ID column to every table.

### 11.2. When to Choose a Surrogate Key

If business codes can change or a record has multiple valid identifiers, a simple internal ID can be convenient:

```text
PK:           id                 (surrogate, stable)
Alternate 1:  ma_ho_so           (unique + not null)
Alternate 2:  email_dang_nhap    (unique + not null per business rules)
```

However, a surrogate key **does not automatically prevent duplicate business data**. Two rows with the same email but different `id` values will still pass `PRIMARY KEY (id)` unless a corresponding constraint or deduplication process is in place.

### 11.3. Auto-Increment IDs Are Not the Only Solution

You can use sequences/identity columns, UUIDs, or an appropriate distributed ID mechanism. Each approach has trade-offs: key size, ID predictability, multi-node generation capability, and index insertion characteristics. Choosing a type must account for growth scale and surrounding systems; an auto-increment `INTEGER` can exhaust its range before the project's lifetime if the ID generation rate is high.

## 12. Common Conceptual Mistakes

**Mistake 1: "Anything with `UNIQUE` is a primary key."**  
`UNIQUE` enforces uniqueness according to DBMS rules, but it does not automatically make a column the **chosen primary key**; and in PostgreSQL, `UNIQUE` without `NOT NULL` allows multiple rows without a value.

**Mistake 2: "Superkeys and candidate keys are the same."**  
A superkey can contain redundant attributes. A candidate key must be a **minimal** superkey.

**Mistake 3: "A candidate key must consist of only one column."**  
A candidate key can be a **composite key** if the entire set is necessary to guarantee uniqueness.

**Mistake 4: "A primary key must be an auto-increment number."**  
A primary key can be a string, UUID, or multiple columns; the choice should be based on constraints and workload.

**Mistake 5: "Adding a surrogate `id` means we no longer need `UNIQUE` on business codes."**  
A separate ID only distinguishes records at the technical level; separate constraints are needed if the system forbids duplicate emails, file codes, or enrollment triples.

**Mistake 6: "An alternate key is a surrogate key."**  
An alternate key is a candidate key **not chosen as the primary key**. A surrogate key is a key **generated by the system with no direct business meaning**; the two criteria are independent.

**Mistake 7: "Sample data has no duplicates, so name is a key."**  
You cannot infer a key from a single snapshot of data; you must rely on all permitted states and business rules.

## 13. Self-Check

**Question 1.** Given the schema `HOC_VIEN(ma_hv, email, ho_ten)`, assume `ma_hv` and `email` are both unique and mandatory. State two candidate keys and one **non-minimal** superkey.

*Suggested answer:* Candidate keys `{ma_hv}` and `{email}`; non-minimal superkey `{ma_hv, ho_ten}`.

**Question 2.** If `ma_hv` is chosen as the primary key, what kind of key is `email`?

*Suggested answer:* `email` is an **alternate key**, provided that the uniqueness and mandatory constraints are still maintained.

**Question 3.** In `DANG_KY(ma_hv, ma_hp, hoc_ky)`, a student can retake a course in a later semester. Why is `{ma_hv, ma_hp}` insufficient as a key?

*Suggested answer:* Two tuples can have the same student–course pair in different semesters. You must include `hoc_ky` or adjust the identification model to match the business rule.

**Question 4.** A table has `id BIGINT PRIMARY KEY` and `email TEXT` with no constraint. Do two rows with the same email but different IDs violate the primary key?

*Suggested answer:* They do not violate `PRIMARY KEY (id)`. If email must be unique per business rules, add a `UNIQUE` constraint along with appropriate `NOT NULL`/normalization rules.

**Question 5.** In PostgreSQL, is `so_dien_thoai TEXT UNIQUE` considered a mandatory candidate key when the column allows `NULL`?

*Suggested answer:* No, because multiple rows with `NULL` can exist; a candidate key needs to identify each tuple. If the business requires a phone number, apply `NOT NULL` and an appropriate uniqueness constraint.

**Question 6.** Can a three-attribute composite candidate key still be a candidate key if the table also has a single-attribute candidate key?

*Suggested answer:* Yes, it can. A composite key remains a candidate key if **none of its components can be removed** while preserving uniqueness; "minimal" does not require having the fewest attributes among all candidate keys.

## Summary

A **superkey** is any set of attributes sufficient to uniquely identify a tuple; a **candidate key** is a superkey **containing no redundant attributes for identification**. Among the candidate keys, the designer chooses **one primary key**, while the unselected candidate keys are **alternate keys**. A **surrogate key** is a separate concept that classifies keys by data origin and meaning.

When designing a schema, start from business rules and ask: **Which set of attributes truly identifies each tuple in all valid states? Can any attribute be removed? Which key is stable enough to be the primary key, and which alternate keys still need protection via constraints?** Answering these questions will help design relations, foreign keys, SQL, and data operations accurately and consistently.
