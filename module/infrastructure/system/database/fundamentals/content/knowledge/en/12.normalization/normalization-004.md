# Attribute Closure and Finding Candidate Keys in Small Examples

When designing a relational database, we must choose columns capable of **uniquely identifying each row**. Some tables need only a single identifier, while others must combine multiple columns; sometimes **multiple distinct minimal ways to identify a row** exist. To make a reasoned choice, a designer needs to understand **functional dependencies**, **attribute closures**, and **candidate keys**.

For example, a training system stores students, courses, instructors, and enrollments. A student can take many courses, and a course can have many students. Therefore, `student_id` does not uniquely identify an **enrollment**; neither does `course_id`. However, the pair `(student_id, course_id)` can identify a row if business rules specify that a student enrolls in each course **at most once**.

How do we **prove** that pair is a minimal key from the data rules, rather than merely guessing from a few existing rows? The core tool is computing the **closure of an attribute set**.

This lesson belongs to the **Data Normalization** chapter of **DATABASE_FUNDAMENTALS**. The goal is to master the foundations of relational design, tables, keys, integrity constraints, and normalization; connecting inference results with SQL, transactions, concurrency, and data operations. The theory section uses standard relational model notation; implementation examples at the end use **PostgreSQL**.

## 1. From attribute sets to functional dependencies

Suppose a relation `R` has the attribute set:

```text
R(A, B, C, D)
```

A row (tuple) of the relation holds a value for each attribute `A`, `B`, `C`, `D`. When writing `AB`, we use shorthand notation for the set `{A, B}`, **not the character string "AB"**.

### 1.1. Definition of functional dependency

A **functional dependency** `X → Y` (where `X`, `Y` are attribute sets of the same relational schema) means:

> In every valid data state under business rules, if two rows share the same values across **all attributes of X**, they must also share the same values across **all attributes of Y**.

For example:

```text
student_id → student_name
course_id  → course_title
```

The first rule says: **one student ID determines one student name** within this schema's context. The second rule says: **one course ID determines one course title**. Both are business assumptions of the example; if the system stores name-change history across multiple rows with the same ID, the model and dependencies must be adjusted accordingly.

What **must not** be inferred:

```text
student_name → student_id
```

Two students can share the same name. Similarly, `student_id → student_name` **does not mean** the student name causes or is computed from the ID by some software function; it is a rule about **value determination in valid data**.

### 1.2. Dependencies with multiple attributes on the left-hand side

For an enrollment relation:

```text
ENROLLMENT(student_id, course_id, enrolled_at, status)

(student_id, course_id) → (enrolled_at, status)
```

If one student–course pair has only one enrollment row, that pair determines the enrollment timestamp and status. In general, however:

```text
student_id ↛ status
course_id  ↛ status
```

because one student can have different statuses across courses, and one course has many students with different statuses.

**Modeling note:** if a student can retake the same course **multiple times**, `(student_id, course_id)` no longer identifies each attempt. You must add `attempt_no`, `enrollment_id`, or an appropriate session/attempt identifier. Functional dependencies are **real business rules**, not fixed properties of column names.

### 1.3. Functional dependencies vs. current records

A sample table with only one student named An might make `student_name → student_id` **appear to hold**. Yet you cannot rely on a few rows to conclude that is a lasting rule: another student named An could arrive later.

Distinguish among:

- **Assumed/asserted functional dependency**: must hold across **all valid states** of the relation.
- **Coincidentally true in existing sample data**: insufficient to treat as a schema rule.
- **Constraint enforced by the DBMS**: `PRIMARY KEY`, `UNIQUE`, and other mechanisms protect appropriate parts of the rule on write.

In relational theory, reasoning about FDs generally assumes definite domain values; **SQL `NULL` and nullable `UNIQUE` rules** have their own semantics. When implementing identifying keys, check `NOT NULL` and uniqueness constraints rather than mechanically equating FD inference with SQL `NULL` comparison behavior.

## 2. Three concepts not to confuse: closure, superkey, and candidate key

Let the relation's attribute set be `U` and the known set of functional dependencies be `F`.

### 2.1. Attribute closure `X⁺`

The **closure of attribute set X under F**, written `X⁺` or `X⁺_F`, is the **set of all attributes that X can determine** by applying and inferring dependencies in `F`.

Example:

```text
U = {A, B, C, D}
F = { A → B, B → C, C → D }

A⁺ = {A, B, C, D}
B⁺ = {B, C, D}
C⁺ = {C, D}
D⁺ = {D}
```

From `A`, we derive `B`; from `B`, `C`; from `C`, `D`. Thus `A⁺` contains all four attributes, even though `A → D` is **not written directly** in `F`.

### 2.2. Superkey

An attribute set `X` is a **superkey** of relation `R(U)` if it determines **all attributes of the relation**:

```text
X is a superkey ⇔ X⁺ = U
```

In the example above:

- `A` is a superkey because `A⁺ = {A,B,C,D}`.
- `AB` is also a superkey because given `A`, adding `B` does not lose determination power.
- `ABC` and `ABCD` are also superkeys.
- `B` is **not** a superkey because `B⁺` lacks `A`.

**A superkey can contain redundant attributes.** Distinguishing every row does not automatically make it the smallest identifying set.

### 2.3. Candidate key

A set `K` is a **candidate key** if both hold:

1. **Sufficiency to determine all attributes**: `K⁺ = U` (it is a superkey).
2. **Minimality under set inclusion**: no proper subset of `K` is a superkey.

In the example `F = {A → B, B → C, C → D}`:

- `A` is a candidate key: `A⁺ = U` and no attribute can be removed from `A`.
- `AB` is a superkey but **not** a candidate key, because removing `B` leaves `A`, which is still a superkey.

**Minimal does not mean having the fewest attributes compared to all other keys.** A candidate key is a set containing **no redundant attributes within itself**. One schema can have candidate keys of different sizes.

### 2.4. Primary key and alternate key

- **Candidate key**: a logically valid **minimal** identification choice.
- **Primary key**: one candidate key selected by the designer as the main key in the SQL table, unique and non-`NULL`.
- **Alternate key**: the other candidate keys not chosen as the primary key.
- **Surrogate key**: an artificially added identifier key (such as an auto-generated `id`) instead of using business attributes directly. It can serve as a primary key, but does not remove the business uniqueness rules that still need protection.

If there are two candidate keys `K1` and `K2`, we normally choose only **one** as `PRIMARY KEY`; the remaining key needs an appropriate constraint (such as `UNIQUE` + `NOT NULL` to preserve true key semantics).

## 3. Inference rules for functional dependencies: the foundation of closure

**Armstrong's axioms** are sound inference rules for functional dependencies.

### 3.1. Reflexivity

If `Y ⊆ X`, then:

```text
X → Y
```

For example, `AB → A`. Knowing `A` and `B` obviously tells you `A`.

### 3.2. Augmentation

If `X → Y`, then for any `Z`:

```text
XZ → YZ
```

For example, given `A → B`, then `AC → BC`. Adding the same attribute set to both sides preserves validity.

### 3.3. Transitivity

If `X → Y` and `Y → Z`, then:

```text
X → Z
```

For example, `A → B` and `B → C` imply `A → C`.

From the three axioms, practical rules can be derived:

| Rule | Form | Example |
| --- | --- | --- |
| Union | `X → Y` and `X → Z` imply `X → YZ` | `A → B`, `A → C` imply `A → BC` |
| Decomposition | `X → YZ` implies `X → Y` and `X → Z` | `A → BC` implies `A → B`, `A → C` |
| Pseudotransitivity | `X → Y` and `WY → Z` imply `WX → Z` | `A → B`, `CB → D` imply `CA → D` |

**To compute a closure, you do not need to enumerate all derivable dependencies first.** The algorithm in the next section applies dependencies in `F` directly until no new attributes can be added.

### Important notation

- `X, Y, Z` are **attribute sets**; each may contain one or more names.
- `XY` is the set union `X ∪ Y`.
- `X → Y` is a functional dependency, not an assignment or value computation in a program.
- `F⁺` is the set of **all derivable functional dependencies** from `F`.
- `X⁺` is the set of **all attributes** determined by `X` under `F`.

`F⁺` and `X⁺` are **different types of objects**: the first contains functional dependencies; the second contains attributes. When finding keys, you normally need `X⁺`, not the entire `F⁺`.

## 4. Algorithm for computing closure `X⁺`

The idea is simple: start with what is already known in `X`, then loop over the functional dependencies. Whenever **the entire left-hand side** of a dependency is already known, **add its entire right-hand side** to the known set. Repeat until nothing more can be added.

### 4.1. Pseudocode

```text
INPUT:
    U: attribute set of the relation
    F: set of functional dependencies X_i → Y_i
    X: attribute set whose closure is to be computed

CLOSURE := X

REPEAT
    changed := FALSE

    FOR EACH (L → R) IN F:
        IF L ⊆ CLOSURE:
            new_attrs := R \ CLOSURE
            IF new_attrs ≠ ∅:
                CLOSURE := CLOSURE ∪ new_attrs
                changed := TRUE

UNTIL changed = FALSE

OUTPUT: CLOSURE
```

Here `R \ CLOSURE` is **set difference**, taking attributes on the right-hand side not yet in the closure.

The critical condition is that **the entire left-hand side** must be in the closure. For `CD → E`, knowing only `C` without `D` is **not enough** to add `E`.

### 4.2. Why does the algorithm terminate?

`CLOSURE` can only **grow**; it never drops known attributes. All attributes come from the finite set `U`. Each changing step adds at least one new attribute; after at most `|U| − |X|` set-level additions, nothing new remains. The actual number of **scans over F** depends on dependency ordering, yet remains finite.

### 4.3. Why must we loop?

Consider:

```text
U = {A, B, C, D}
F = {
    C → D,
    B → C,
    A → B
}
```

If you start with `A⁺ = {A}` and scan dependencies **in the listed order**, the first pass only triggers `A → B` at the end, adding `B`. Only the next pass can use `B → C`, and the pass after that can use `C → D`. **A single pass is not necessarily enough.**

A different ordering might add `B,C,D` in one pass, yet **the final closure must be identical** once run to a fixed point.

### 4.4. Simple step-by-step example

```text
R(A, B, C, D, E)
F = { A → B, B → C, CD → E }
X = {A, D}
```

| Step | Applied dependency | Current closure |
| --- | --- | --- |
| Init | No dependency applied yet | `{A,D}` |
| 1 | `A → B` | `{A,B,D}` |
| 2 | `B → C` | `{A,B,C,D}` |
| 3 | `CD → E` since both C and D are present | `{A,B,C,D,E}` |
| Done | No new attributes can be added | `{A,B,C,D,E}` |

Thus `(AD)⁺ = U` and `AD` is a **superkey**. To confirm it is a **candidate key**, check **minimality** next: does `A⁺` cover `U`? Does `D⁺` cover `U`? Under `F`, both lack attributes, so `AD` is a candidate key.

**Good habit:** always write out the initial set, each triggered dependency, the set after each addition, and the stopping point. Writing only the final answer `AD⁺ = ABCDE` makes it hard for readers to verify whether a rule was misapplied.

## 5. Checking whether a set is a candidate key

For a proposed set `K`, perform **two independent checks**.

**Sufficiency check:** compute `K⁺`. If `K⁺ ≠ U`, then `K` is not a superkey, so it is definitely **not** a candidate key.

**Minimality check:** if `K⁺ = U`, remove **each attribute** `a` of `K` one by one and compute `(K − {a})⁺`. If **any** single-attribute removal still yields a closure equal to `U`, `K` contains redundant attributes and is not a candidate key.

Because closure is **monotonic** (if `X ⊆ Y`, then `X⁺ ⊆ Y⁺`), showing that **no individual attribute** can be dropped while remaining a superkey suffices to conclude that no **proper subset** is a superkey.

### 5.1. Distinguishing superkeys from candidate keys by counterexample

```text
R(A, B, C)
F = { A → B, B → C }
```

We have:

```text
A⁺  = {A,B,C}
AB⁺ = {A,B,C}
B⁺  = {B,C}
```

- `A` is a candidate key.
- `AB` is a **superkey** but **not** a candidate key: dropping `B` leaves `A`, which still determines everything.
- `B` is not a superkey because it does not determine `A`.

Saying "`AB` determines every column so it is a candidate key" is **a conclusion missing the minimality check**.

### 5.2. Prime attribute

An attribute is **prime** if it belongs to **at least one candidate key**. Attributes that do not belong to any candidate key are *non-prime*.

This concept is important when studying Third Normal Form (3NF): some normalization rules check **whether an attribute on the right-hand side is prime**. Do not confuse "prime" with "belongs to the chosen primary key"; an attribute in an **alternate key** is still prime.

## 6. Finding all candidate keys: a 5-attribute example

Consider an example small enough to enumerate completely yet rich enough to exhibit **multiple candidate keys**.

```text
R(A, B, C, D, E)

F = {
    A  → B,
    B  → C,
    CD → E,
    E  → A
}
```

Question: **What are all the candidate keys of R?**

### 6.1. Find attributes required in every key

Inspect all **right-hand sides** of the dependencies:

```text
RHS(F) = {B, C, E, A}
U      = {A, B, C, D, E}

U \ RHS(F) = {D}
```

`D` **does not appear on any right-hand side**. No dependency derives `D` from other attributes. Therefore, **every superkey and every candidate key must contain `D`**.

This is a **very useful key-finding trick**: any attribute **absent from the right-hand side of all dependencies** must belong to every key. However, do not reason in reverse that **every** attribute appearing on a right-hand side can be freely omitted; closures must still be checked.

### 6.2. Test `D` alone

```text
D⁺ = {D}
```

No dependency has its left-hand side inside `{D}`, so `D` is not a superkey.

Let us try adding one other attribute at a time to `D`.

### 6.3. Compute `(AD)⁺`

```text
Start:  {A,D}
A → B:  {A,B,D}
B → C:  {A,B,C,D}
CD → E: {A,B,C,D,E}

(AD)⁺ = U
```

Minimality:

- `A⁺ = {A,B,C}`: missing `D,E`.
- `D⁺ = {D}`: missing multiple attributes.

Thus **`AD` is a candidate key**.

### 6.4. Compute `(BD)⁺`

```text
Start:  {B,D}
B → C:  {B,C,D}
CD → E: {B,C,D,E}
E → A:  {A,B,C,D,E}

(BD)⁺ = U
```

- `B⁺ = {B,C}`, insufficient.
- `D⁺ = {D}`, insufficient.

Thus **`BD` is a candidate key**.

### 6.5. Compute `(CD)⁺`

```text
Start:  {C,D}
CD → E: {C,D,E}
E → A:  {A,C,D,E}
A → B:  {A,B,C,D,E}

(CD)⁺ = U
```

- `C⁺ = {C}`.
- `D⁺ = {D}`.

Thus **`CD` is a candidate key**.

### 6.6. Compute `(DE)⁺`

```text
Start:  {D,E}
E → A:  {A,D,E}
A → B:  {A,B,D,E}
B → C:  {A,B,C,D,E}

(DE)⁺ = U
```

- `D⁺ = {D}`.
- `E⁺ = {E,A,B,C}`, still missing `D`.

Thus **`DE` is a candidate key**.

### 6.7. Why is this list complete?

We have proved:

1. **Every key must contain `D`**.
2. `D` alone is **not** a superkey.
3. With each remaining attribute `A`, `B`, `C`, `E`, the pair of `D` and that attribute is **a candidate key**.

Every set containing `D` and **two or more other attributes** contains at least one of the keys just found as a subset, so it **cannot be minimal**. Any set without `D` cannot be a superkey.

Therefore, **all candidate keys** are:

```text
CandidateKeys(R) = { AD, BD, CD, DE }
```

Comparison table:

| Set `X` | `X⁺` | Superkey? | Candidate key? |
| --- | --- | --- | --- |
| `D` | `{D}` | No | No |
| `A` | `{A,B,C}` | No | No |
| `B` | `{B,C}` | No | No |
| `C` | `{C}` | No | No |
| `E` | `{A,B,C,E}` | No | No |
| `AD` | `{A,B,C,D,E}` | Yes | **Yes** |
| `BD` | `{A,B,C,D,E}` | Yes | **Yes** |
| `CD` | `{A,B,C,D,E}` | Yes | **Yes** |
| `DE` | `{A,B,C,D,E}` | Yes | **Yes** |
| `ABD` | `{A,B,C,D,E}` | Yes | No, contains `AD`/`BD` |

**Important learning point:** finding one key like `AD` does not prove it is the **only key**. Prompts asking to "find all candidate keys" require finding all other minimal sets as well.

### 6.8. Reasoning flowchart for the example

```mermaid
flowchart TD
    D["D is mandatory in every key<br/>since D is not in RHS"] --> M{"Is D alone sufficient?"}
    M -->|No| P["Pair D with each other attribute"]
    P --> AD["AD⁺ = ABCDE"]
    P --> BD["BD⁺ = ABCDE"]
    P --> CD["CD⁺ = ABCDE"]
    P --> DE["DE⁺ = ABCDE"]
    AD --> K["Check minimality and sufficiency"]
    BD --> K
    CD --> K
    DE --> K
    K --> A["Candidate keys: AD, BD, CD, DE"]
```

## 7. Strategy for finding candidate keys in small examples

Enumerating every subset of `U` certainly finds the answer, yet there are `2^n` subsets for `n` attributes. As attributes grow, brute-force enumeration quickly becomes expensive.

In small exercises, apply the following steps.

### Step 1 — Write the attribute set and FD set accurately

```text
U = {A, B, C, D, E}
F = { A → B, B → C, CD → E, E → A }
```

Use **sets** without duplicate symbols. Clarify if `AB` denotes two attributes `A` and `B`.

### Step 2 — Find attributes absent from the right-hand side

```text
M = U \ RHS(F)
```

All attributes in `M` must appear in every candidate key. If `M = ∅`, it does not mean "there are no candidate keys"; it only means this shortcut **does not force any attribute** upfront.

### Step 3 — Compute `M⁺`

- If `M⁺ = U`, then `M` is the candidate key (barring degenerate empty-attribute theoretical cases; normal exercises use relations with identifying attributes).
- If `M⁺ ≠ U`, additional attributes must be added from the remaining candidates.

In the section 6 example, `M = {D}` and `D⁺ = {D}`, so we must test additions.

### Step 4 — Test smallest additions first

Examine sets of the form:

```text
M ∪ S
```

where `S` is a subset of the remaining attributes. Try `|S| = 0, 1, 2, ...` in increasing size order. Compute closure; once it reaches `U`, check minimality.

### Step 5 — Prune sets containing an already-known key

Once `AD` is found to be a candidate key, any set like `ABD`, `ACD`, or `ADE` cannot be a **candidate key**, because it contains `AD` as a subset. We can **prune** them from minimal-key enumeration.

Never prune a set just because it "has many attributes"; check whether it **contains an already-found candidate key**.

### Step 6 — Prove completeness

When reporting the answer, explain why **no other candidate keys exist**: which mandatory attributes covered all cases, which smaller combinations were tested, and which larger combinations were eliminated for containing smaller keys.

Pseudocode for finding all keys in small problems:

```text
INPUT: U, F

M := U \ union_of_all_RHS(F)
candidate_keys := ∅

FOR size FROM 0 TO |U \ M|:
    FOR EACH subset S ⊆ (U \ M) WITH |S| = size:
        K := M ∪ S

        IF K contains any already-known candidate key:
            CONTINUE

        IF closure(K, F) = U:
            IF no single attribute in K can be removed
               while retaining closure = U:
                add K to candidate_keys

OUTPUT: candidate_keys
```

Because we search in **increasing attribute count**, skipping supersets of known keys reduces the number of cases to compute. Still, the number of candidate keys can grow large with schema size; no trick guarantees the problem always takes only a few checks.

## 8. Business example: finding the key of a course enrollment table

Consider a flat summary table with attributes:

```text
R(
    student_id,       S
    course_id,        C
    student_name,     SN
    course_title,     CT
    instructor_id,    I
    instructor_name   IN
)
```

For brevity:

```text
U = {S, C, SN, CT, I, IN}
```

Suppose the business rules specify:

1. Each `student_id` determines one `student_name`.
2. Each `course_id` determines `course_title` and **one** assigned `instructor_id` in this simplified schema.
3. Each `instructor_id` determines `instructor_name`.
4. Each student enrolls in a course **at most once**.

From these we have the FDs:

```text
F = {
    S → SN,
    C → CT,
    C → I,
    I → IN
}
```

Question: **Which attribute set uniquely identifies an enrollment row?**

### 8.1. Find mandatory attributes

Attributes appearing on the right-hand side:

```text
RHS(F) = {SN, CT, I, IN}
U \ RHS(F) = {S, C}
```

Neither `S` nor `C` **can be derived from other attributes under F**. Therefore **every candidate key must contain both S and C**.

### 8.2. Compute closure `(SC)⁺`

```text
Init:   {S,C}
S → SN: {S,C,SN}
C → CT: {S,C,SN,CT}
C → I:  {S,C,SN,CT,I}
I → IN: {S,C,SN,CT,I,IN}

(SC)⁺ = U
```

We have a superkey. Check minimality:

```text
S⁺ = {S,SN}
C⁺ = {C,CT,I,IN}
```

Neither set reaches `U`. Since `S,C` is also mandatory in every key, we conclude:

```text
CandidateKeys(R) = { (S,C) }
```

**This result relies on the business rule** "each student enrolls in a course at most once." If each course has multiple **term-based offerings**, `course_id → instructor_id` may fail; `offering_id` or another identifier is needed. If students can retake courses, `(S,C)` no longer suffices to identify **each attempt**. A correct algorithm cannot rescue a **wrong input FD set**.

### 8.3. Matching sample data

| S | C | SN | CT | I | IN |
| ---: | ---: | --- | --- | ---: | --- |
| 101 | 201 | An | Intro to SQL | 7 | Mai |
| 101 | 202 | An | Data Normalization | 8 | Lan |
| 102 | 201 | Bình | Intro to SQL | 7 | Mai |

`S=101` appears twice because student An takes two courses. `C=201` appears twice because the SQL course has two students. Yet the pair `(101,201)` appears only once in the table.

**Do not conclude `S → C` just because on day one in real data each student happened to enroll in only one course.** When the business allows multiple enrollments, that dependency must not be treated as a constraint.

## 9. Key-finding results help detect data anomalies

The flat table in section 8 contains repetition:

- `student_name` repeats on every enrollment row for the same `student_id`.
- `course_title` and `instructor_id` repeat on every enrollment row for the same `course_id`.
- `instructor_name` repeats on every row with the same `instructor_id`.

These values **do not depend fully on the composite key `(S,C)`**. For instance, `S → SN` and `C → CT` are **partial dependencies** on part of the candidate key. `I → IN` forms a **transitive** dependency path from `C` to the instructor's name.

Possible anomalies:

| Anomaly | Scenario |
| --- | --- |
| **Update anomaly** | Instructor Mai changes display name; multiple enrollment rows must be updated, easy to miss one |
| **Insert anomaly** | Want to create a new course with no students yet, but the flat table requires a row with `student_id` |
| **Delete anomaly** | Deleting the last enrollment of a course can erase the course and instructor info too |
| **Redundancy** | Same student, course, and instructor names stored repeatedly across rows |

Finding candidate keys is not the end goal; it is the basis for judging **which functional dependencies place information at the wrong level of detail** and how tables should be split.

### 9.1. Splitting into tables by entity

Given the example's business assumptions, we can use:

```text
STUDENTS(S, SN)
    S → SN
    PK: S

INSTRUCTORS(I, IN)
    I → IN
    PK: I

COURSES(C, CT, I)
    C → CT, I
    PK: C
    FK: I → INSTRUCTORS(I)

ENROLLMENTS(S, C)
    PK: (S,C)
    FK: S → STUDENTS(S)
    FK: C → COURSES(C)
```

Now:

- Changing a student's name updates **one row** in `STUDENTS`.
- Changing an instructor's name updates **one row** in `INSTRUCTORS`.
- Changing a course title updates **one row** in `COURSES`.
- A new enrollment only inserts **one key pair** into `ENROLLMENTS`.

This is an example of relational decomposition reducing redundancy. **Proper decomposition** must also verify **lossless join** and **dependency preservation** when studying normalization thoroughly; simply splitting into more tables is not automatically right.

### 9.2. PostgreSQL illustration

The following SQL statements are for a learning schema that does not already have tables with these names:

```sql
CREATE TABLE students (
    student_id BIGINT PRIMARY KEY,
    student_name TEXT NOT NULL
);

CREATE TABLE instructors (
    instructor_id BIGINT PRIMARY KEY,
    instructor_name TEXT NOT NULL
);

CREATE TABLE courses (
    course_id BIGINT PRIMARY KEY,
    course_title TEXT NOT NULL,
    instructor_id BIGINT NOT NULL
                  REFERENCES instructors(instructor_id)
);

CREATE TABLE enrollments (
    student_id BIGINT NOT NULL
               REFERENCES students(student_id),
    course_id BIGINT NOT NULL
              REFERENCES courses(course_id),
    PRIMARY KEY (student_id, course_id)
);
```

Insert data:

```sql
INSERT INTO students (student_id, student_name) VALUES
    (101, 'An'),
    (102, 'Bình');

INSERT INTO instructors (instructor_id, instructor_name) VALUES
    (7, 'Mai'),
    (8, 'Lan');

INSERT INTO courses (
    course_id, course_title, instructor_id
) VALUES
    (201, 'Intro to SQL', 7),
    (202, 'Data Normalization', 8);

INSERT INTO enrollments (student_id, course_id) VALUES
    (101, 201),
    (101, 202),
    (102, 201);
```

Query recombining columns like the flat table example:

```sql
SELECT
    e.student_id,
    e.course_id,
    s.student_name,
    c.course_title,
    i.instructor_id,
    i.instructor_name
FROM enrollments AS e
JOIN students AS s
    ON s.student_id = e.student_id
JOIN courses AS c
    ON c.course_id = e.course_id
JOIN instructors AS i
    ON i.instructor_id = c.instructor_id
ORDER BY e.student_id, e.course_id;
```

The result matches the three sample rows in section 8. The tables are decomposed yet display data can be reconstructed via key-based `JOIN`s; PK/FK/`NOT NULL` constraints keep links valid in this design.

**Note on `NULL`:** in the example, `courses.instructor_id` is `NOT NULL`. If a course can exist without an assigned instructor yet, `NULL` must be allowed and `LEFT JOIN` considered instead of `JOIN` so courses are not dropped from results.

## 10. Relating candidate keys to 2NF, 3NF, and BCNF normalization

The main focus of this lesson is **computing closure and finding candidate keys**. However, key-finding results are used directly to evaluate normal forms.

### 10.1. 1NF and column values

In introductory textbooks, **1NF** is commonly phrased as each cell storing a single value from a data domain and avoiding repeating column groups or comma-separated lists to represent multiple independent values. This is a practical foundation making data easier to query and constrain; modern JSON/array types require separate explanation depending on the value domain.

**1NF is not a closure-based test.** A table with one value per cell can still suffer redundancy from functional dependencies.

### 10.2. 2NF and partial dependencies

For a relation with composite key `(S,C)`:

```text
S  → SN
C  → CT
C  → I
```

`SN`, `CT`, and `I` are non-prime attributes in this example. Some non-prime attributes depend on **only part** of the composite key. This signals a violation of 2NF's requirement of **no partial dependency of a non-prime attribute on a candidate key**.

If a table has multiple candidate keys, **all candidate keys** must be checked, not only the primary key we prefer.

### 10.3. 3NF and transitive dependencies

In the example:

```text
C → I
I → IN
```

implies `C → IN`. Instructor name belongs to the instructor entity and should not repeat directly on each student enrollment row.

A formal criterion of **3NF** is: for every non-trivial FD `X → A` (single attribute on the RHS) in `F⁺`, **at least one** condition holds: `X` is a superkey, or `A` is a **prime attribute** (present in at least one candidate key). Finding all candidate keys reveals exactly which attributes are prime.

In introductory practice, splitting `students`, `courses`, `instructors`, and `enrollments` places facts on their proper entities. Yet for tricky 3NF problems, you must use the **formal definition**, not just intuition about "seeing repeated columns."

### 10.4. BCNF demands more

A relation is in **Boyce–Codd Normal Form (BCNF)** when for every **non-trivial** functional dependency `X → Y` of the relation, `X` must be a **superkey**.

To check this, **closure X⁺** is needed again. If `X⁺` does not cover all attributes of the relation, `X` is not a superkey. Thus BCNF connects directly to the closure algorithm.

Do not jump to assuming every BCNF decomposition always **preserves all dependencies** in a way easily checked on individual tables alone. In serious design, both lossless join and dependency preservation must be weighed.

## 11. Second example: no obvious mandatory attribute

Consider:

```text
R(A, B, C, D)

F = {
    A → B,
    B → A,
    C → D,
    D → C
}
```

Attributes on the right-hand side are `{A,B,C,D}`, so:

```text
U \ RHS(F) = ∅
```

The "mandatory attribute" shortcut from RHS **identifies no column**. Yet the relation still has candidate keys.

### 11.1. Compute closures of single attributes

```text
A⁺ = {A,B}
B⁺ = {A,B}
C⁺ = {C,D}
D⁺ = {C,D}
```

No single-attribute set determines all of `U`.

### 11.2. Pair one attribute from each group

To determine `A,B`, we need either `A` or `B` in the starting set. To determine `C,D`, we need either `C` or `D`.

Test:

```text
(AC)⁺ = {A,B,C,D}
(AD)⁺ = {A,B,C,D}
(BC)⁺ = {A,B,C,D}
(BD)⁺ = {A,B,C,D}
```

All these pairs are **minimal** because no single attribute is a superkey.

The pairs `AB` and `CD` are not superkeys: each pair determines only its own group. Every 3- or 4-attribute set contains at least one of the key pairs just found, so none is minimal.

**Complete answer:**

```text
CandidateKeys(R) = { AC, AD, BC, BD }
```

This is a counterexample to the false belief that "if no attribute is outside RHS, the relation has no key." **The full attribute set can always serve as a superkey** in a relational model under given dependencies; from that finite set, minimal subsets can always be found.

## 12. Edge cases worth knowing

### 12.1. No non-trivial functional dependencies

```text
R(A, B, C)
F = ∅
```

When no FD derives another attribute, we have:

```text
A⁺   = {A}
AB⁺  = {A,B}
ABC⁺ = {A,B,C}
```

Only `ABC` covers all attributes, so **`ABC` is the sole candidate key** in this assumed model.

**Not seeing dependencies in data does not mean F is truly empty.** Ask business owners about identification rules before using that conclusion.

### 12.2. Trivial dependencies

The dependency `AB → A` is **trivial** because the RHS is a subset of the LHS. It holds by reflexivity and adds no new attributes to `AB`'s closure. During computation, steps that do not change the current set can be skipped.

### 12.3. Multiple attributes on the right-hand side

Given:

```text
A → BC
C → D
```

You can apply `A → BC` in **one step** to add both `B,C`, or split into `A → B` and `A → C`; the resulting closure is identical.

### 12.4. Multiple attributes on the left-hand side

Given:

```text
AB → C
C  → D
```

`A⁺ = {A}` and `B⁺ = {B}`. You must not trigger `AB → C` when only `A` or only `B` is present. Yet `(AB)⁺ = {A,B,C,D}`.

### 12.5. Do not infer closure by counting occurrences

An attribute appearing many times on the LHS is not guaranteed to be a key. An attribute appearing on the RHS can still belong to one or more candidate keys. **Only computing closure and checking minimality gives a reliable proof.**

### 12.6. Do not confuse functional dependencies with multivalued dependencies

In a classroom, a student can have **multiple phone numbers** and **multiple skills**. "A student has phone numbers" does not mean `student_id → phone_number` as a single-valued FD, because multiple numbers exist for the same ID. A child table or **multivalued dependency** theory (4NF) may be needed in advanced study. This lesson only finds keys under a declared **functional dependency set F**.

## 13. Quick verification tips using refutation thinking

When working exercises yourself, besides computing closures step by step, try these quick refutation checks.

**To refute superkey `X`:** find one attribute `a` **not in `X⁺`**. Then `X` cannot determine all of `U` under `F`.

**To refute minimality of `K`:** find one attribute `a ∈ K` such that `(K−{a})⁺ = U`. Then `a` is redundant; `K` is a superkey but not a candidate key.

**To refute an incomplete key list:** find a new set `K'` with `(K')⁺ = U` containing none of the listed keys as a subset, and check minimality.

**To verify whether `X → Y` is implied by F:** check:

```text
Y ⊆ X⁺
```

For example, is `A → D` implied by `{A→B, B→C, C→D}`? Yes, because `D ∈ A⁺`.

**To check if two FD sets are equivalent** (advanced direction): verify that every dependency in the first set is implied by the second and vice versa, typically via closure tests. You cannot conclude equivalence just because two lists have the same count of dependencies.

## 14. Common problem-solving errors

| Error | Why it is wrong | How to fix it |
| --- | --- | --- |
| Computing closure in a single pass | Late-triggered FDs can produce new attributes used in later rounds | Loop until no changes occur |
| Applying `CD → E` when only `C` is present | Missing part of the LHS | Trigger only if **all** LHS attributes are in the closure |
| Forgetting to include `X` in `X⁺` at initialization | Closure must contain already-known attributes | Initialize strictly with `X` |
| Seeing `X⁺ = U` and immediately calling it a candidate key | Proved superkey only, not minimality | Drop each attribute to test |
| Finding one key and stopping | A relation can have multiple candidate keys | List all minimal sets and prove completeness |
| Thinking "candidate key" means fewest columns overall | Minimality means **no proper subset is a superkey** | Apply the set-theoretic definition |
| Relying on sample data to assert FDs | Could be coincidence across a few rows | Ask business rules and test edge cases |
| Inferring `name → id` because names have not collided yet | Names can collide | Identify via real rule-backed keys |
| Confusing `X⁺` with `F⁺` | One is attributes, the other is dependencies | State clearly which output is being computed |
| Thinking an attribute absent from RHS is a key by itself | It is only **mandatory in every key**, not necessarily sufficient | Compute closure and test additions |
| Thinking every attribute appearing in RHS cannot be in a key | Multiple alternate candidate keys can exist | See the `AD, BD, CD, DE` example |
| Changing primary key and dropping business `UNIQUE` | Duplicate real records can appear | Protect remaining needed candidate keys with appropriate constraints |
| Treating `NULL` like a normal identifying value | SQL has specific `NULL` and nullable unique semantics | Use `NOT NULL` and check DBMS behavior |
| Assuming an index automatically expresses every FD | Indexes serve access and some constraints, not all rules | Distinguish business logic from physical implementation |

## 15. Applying the algorithm to key and index selection

### 15.1. Logical keys are not always the best physical primary key

Suppose a schema has two candidate keys:

```text
R(A,B,C)
F = { A → B, B → A, AC → B, BC → A }
```

With this dependency set, `C` is required because no FD derives `C`; either `A` or `B` can determine the rest. The candidate keys are `AC` and `BC`. A system might pick `AC` as `PRIMARY KEY` for more favorable query patterns, while placing `UNIQUE` and `NOT NULL` on `BC` to preserve the alternate identification rule.

Choosing a primary key also considers:

- Value stability over time.
- Key width and index overhead.
- Convenience when other tables create foreign keys referencing it.
- Query frequency by individual fields or combinations.
- Business code update policy and potential reuse over time.

**Finding candidate keys is a logical problem. Choosing a primary key and indexes is a physical/operational design decision grounded in that logic.**

### 15.2. A surrogate key does not make business dependencies vanish

If `enrollment_id` is added to the enrollments table as primary key, `student_id` and `course_id` may still need `UNIQUE (student_id, course_id)` when business rules forbid duplicate pairs.

```sql
-- ALTERNATIVE option for a model allowing
-- an auto-generated ID, not applied directly to the sample enrollments table.
CREATE TABLE enrollment_records (
    enrollment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_id BIGINT NOT NULL REFERENCES students(student_id),
    course_id BIGINT NOT NULL REFERENCES courses(course_id),
    CONSTRAINT uq_student_course
        UNIQUE (student_id, course_id)
);
```

Omitting `UNIQUE` in this option lets the DBMS permit two different `enrollment_id` rows with the same `(student_id, course_id)`; the ID primary key does not automatically protect the pair rule.

If the system allows multiple attempts, you must change the **record definition and candidate key** using `attempt_id` or additional attributes. Do not keep a pair `UNIQUE` constraint if it contradicts retake requirements.

### 15.3. Transactions and concurrency

Suppose two requests simultaneously enroll `(student_id=101, course_id=201)`. Both may read "does not exist yet" and then both attempt `INSERT`. Pre-checking in application code does not replace `PRIMARY KEY` or `UNIQUE`, because two transactions can run concurrently.

The DBMS checks the constraint on write; the application must handle duplicate errors or use an appropriate upsert mechanism. Closure proves the **required** uniqueness; declared constraints **enforce** that uniqueness when the system runs.

### 15.4. Index considerations

Composite key `(student_id, course_id)` in PostgreSQL is backed by a primary key index. Queries filtering on `course_id` alone may need an additional index such as:

```sql
CREATE INDEX idx_enrollments_course_student
ON enrollments (course_id, student_id);
```

Yet on very small tables, PostgreSQL may choose a sequential scan; measure on real volume and workload using `EXPLAIN` or suitable tools. **A valid functional dependency does not imply creating an index for every LHS**, and a non-unique index does not enforce an FD either.

## 16. Exercises on computing closures and finding candidate keys

All exercises below are theoretical relational models; **do not assume dependencies beyond those stated in the prompt**. Follow the sequence: write `U`, compute `RHS(F)`, find mandatory attributes, compute closures, test minimality, and prove the list is complete.

### Exercise 1 — Dependency chain

```text
R(A,B,C,D)
F = { A → B, B → C, C → D }
```

Find `A⁺`, `B⁺`, and all candidate keys.

**Answer:** `A⁺={A,B,C,D}`; `B⁺={B,C,D}`. `A` is the sole candidate key: `A` is absent from RHS so every key needs `A`, and `A` alone suffices.

### Exercise 2 — Two attributes on the left-hand side

```text
R(A,B,C,D)
F = { AB → C, C → D }
```

Find `A⁺`, `(AB)⁺`, and candidate keys.

**Answer:** `A⁺={A}`; `(AB)⁺={A,B,C,D}`. Since neither `A` nor `B` appears in RHS, every key needs both; **`AB` is the sole candidate key**.

### Exercise 3 — Two alternate keys

```text
R(A,B,C,D)
F = { A → B, B → A, C → D }
```

Find all candidate keys.

**Answer:** RHS consists of `B,A,D`, so `C` is mandatory. `C⁺={C,D}` is insufficient. `(AC)⁺={A,B,C,D}`; `(BC)⁺={A,B,C,D}`. Each pair is minimal, so **`AC, BC`** are all the keys.

### Exercise 4 — No mandatory attribute visible from RHS

```text
R(A,B,C,D)
F = { A → B, B → A, C → D, D → C }
```

**Answer:** `AC, AD, BC, BD`. One attribute must be chosen from `{A,B}` and one from `{C,D}`.

### Exercise 5 — Triggering multi-condition dependencies

```text
R(A,B,C,D,E)
F = { AB → C, C → D, AD → E }
```

Find `(AB)⁺` and candidate keys.

**Answer in deduction order:**

```text
AB → C  : {A,B,C}
C → D   : {A,B,C,D}
AD → E  : {A,B,C,D,E}
```

Both `A` and `B` are absent from the RHS, so both belong to every key. `AB` already suffices, so **the sole candidate key is `AB`**.

### Exercise 6 — Checking a superkey that is not minimal

```text
R(A,B,C)
F = { A → B, B → C }
```

Is `AB` a candidate key? Why?

**Answer:** no. `(AB)⁺=U` so it is a superkey; however `A⁺=U`, so dropping `B` still suffices. **`A` is the candidate key**.

### Exercise 7 — Finding all keys from a dependency cycle

```text
R(A,B,C,D,E)
F = { A → B, B → C, CD → E, E → A }
```

Without looking at section 6's solution, compute `(AD)⁺`, `(BD)⁺`, `(CD)⁺`, `(DE)⁺` yourself and check why no larger key exists.

**Answer:** all four closures equal `U`; all are minimal; every key must contain `D` and every larger set contains one of these pairs, so **AD, BD, CD, DE** is the complete list.

### Exercise 8 — Distinguishing prime attributes

Using exercise 7, which attributes are *prime*, and which are *non-prime*?

**Answer:** **all five attributes A,B,C,D,E are prime**, because each appears in at least one candidate key. There are no non-prime attributes in this example.

This is why evaluating 3NF cannot simply check whether an attribute lies in **one chosen primary key**.

### Exercise 9 — Checking if an FD is derivable

```text
R(A,B,C,D)
F = { A → B, B → C, C → D }
```

Are `A → D`, `B → D`, and `D → A` implied by F?

**Answer:** `A → D` holds because `D ∈ A⁺`; `B → D` holds because `D ∈ B⁺`; `D → A` is not derivable because `D⁺ = {D}`.

### Exercise 10 — Real enrollment data

A school has:

```text
R(student_id, section_id, student_name, section_name, room_id)
```

Rules: a `student_id` determines `student_name`; a `section_id` determines `section_name` and `room_id`; each student has at most one enrollment per **section**. Find the candidate key.

**Answer:** `(student_id, section_id)`. Both ID columns are absent from RHS; the pair's closure fully determines student name, section name, and room. If students can retake **the same section** multiple times, the key rule must change.

### Exercise 11 — A relation with no declared FDs

```text
R(X,Y,Z)
F = ∅
```

**Answer:** only **XYZ** is a candidate key given F alone. No FD helps derive a missing attribute.

### Exercise 12 — Decomposing a flat table

Use `R(S,C,SN,CT,I,IN)` from section 8. List the tables to create to avoid repeating student, course, and instructor names. Specify PK/FK and the JOIN query reconstructing the flat result.

**Hint:** `STUDENTS(S,SN)`, `INSTRUCTORS(I,IN)`, `COURSES(C,CT,I)`, `ENROLLMENTS(S,C)`; primary keys are `S`, `I`, `C`, and `(S,C)`. Fetch data via two or three FK joins, as in the SQL in section 9.

### Exercise 13 — Spotting an error in a solution

A solution states:

```text
R(A,B,C,D)
F = { AB → C, C → D }

A → B? Not given.
A⁺ = ABCD because AB → C.
Therefore A is a key.
```

Where is the mistake?

**Answer:** `AB → C` cannot be applied when the closure only has `A`; `B` has not been derived. The true closure is `A⁺={A}`, so `A` is not a key. **`AB` is the candidate key**.

### Exercise 14 — Design question, not just calculation

A system uses `enrollment_id` as primary key while also requiring each `(student_id, course_id)` pair to have at most one enrollment. Why must a uniqueness constraint still be placed on the pair? When retakes are allowed, what constraint needs review?

**Hint:** An auto-generated ID only protects uniqueness of `enrollment_id`; it does not prevent duplicate student–course pairs. When multiple attempts exist, redefine the record unit and add `attempt_no` or `attempt_id` with a corresponding unique rule.

## 17. Checklist for closure and key-finding exercises

Before finalizing a solution, verify:

- [ ] Wrote the full attribute set `U` and FD set `F` matching the prompt?
- [ ] Distinguished LHS and RHS as **attribute sets**, not character strings?
- [ ] Initialized `X⁺` with **X itself**?
- [ ] Applied each FD only when **the entire LHS** was in the closure?
- [ ] Looped until **no new attributes** remained?
- [ ] For every set called a key, proved **closure equals U**?
- [ ] Tried **removing each attribute** to verify minimality?
- [ ] Considered the possibility of **multiple candidate keys**?
- [ ] Proved the key list is **complete**, rather than stopping after one example?
- [ ] Confirmed the FDs used are real **business rules**, not coincidences in sample data?
- [ ] When implementing SQL, chose `PRIMARY KEY`, `UNIQUE`, `NOT NULL`, and FKs properly and handled `NULL` data appropriately?
- [ ] If the schema changes to store history or multiple attempts, reviewed **new identifiers and FDs**?

## 18. Summary

**Attribute closure `X⁺`** is all attributes derivable from `X` using functional dependency set `F`. To compute it, start from `X` and **repeatedly apply FDs whose left-hand side already lies in the current set**, until reaching a fixed point.

A set `K` is a **superkey** when `K⁺ = U`. It becomes a **candidate key** only when **no proper subset** remains a superkey. Thus finding candidate keys always requires **two steps: sufficiency and minimality**.

Three skills to master:

1. **Computing closure accurately:** understand that inference order does not alter the answer, yet previously skipped FDs must be rechecked after new attributes arrive.
2. **Finding all keys:** start with attributes absent from the right-hand side, test small additions first, prune supersets of known keys, and prove the list is complete.
3. **Applying results to design:** candidate keys distinguish which facts are determined by student, course, instructor, or the enrollment itself; from there select tables, PK/FK/UNIQUE constraints, and evaluate normalization.

The core lesson is **never guess keys by intuition from column names or a few sample rows**. Write functional dependencies that reflect real business rules, compute closures systematically, and verify minimality. Once a relational schema has clear keys, applying integrity constraints, designing queries, and normalizing tables rest on a firm logical foundation.
