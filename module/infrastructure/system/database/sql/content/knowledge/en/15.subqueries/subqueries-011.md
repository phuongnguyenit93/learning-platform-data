# Expressing "For All" Requirements with Nested NOT EXISTS

In many SQL problems, the question is not "does this entity have **at least one** matching relationship?" but rather **"has this entity satisfied all required items?"** For example:

- Find **candidates who hold every required skill** for a role.
- Find **students who have completed all mandatory courses**.
- Find **suppliers that can supply every item** on a procurement list.
- Find **customers who have purchased every product** in a specified bundle.
- Find **teams that have completed every assigned task**.

This is a **universal quantification** query: "for **every** item in the required set, a valid match must exist." SQL has no universal `FOR ALL` keyword in the `WHERE` clause to express this directly. An especially clear solution is **two nested `NOT EXISTS` clauses**:

> **There does not exist any required item for which the entity under evaluation lacks a qualifying record.**

This lesson belongs to the **Subqueries** topic in the **Database SQL** module. Hands-on examples run in **PostgreSQL**; the `EXISTS`, `NOT EXISTS`, and correlated subquery patterns apply across other SQL DBMSs as well.

## 1. From "At Least One" to "All"

Distinguish three questions:

1. "Does the candidate have **at least one** required skill?"
2. "Does the candidate have **none** of the required skills?"
3. "Does the candidate have **all** of the required skills?"

They mean different things.

| Requirement | Plain-language phrasing | SQL hint |
|---|---|---|
| **At least one** | There exists a requirement the candidate satisfies | `EXISTS (...)` |
| **None** | There does not exist any requirement the candidate satisfies | `NOT EXISTS (...)` |
| **All** | There does not exist any requirement the candidate **fails** to satisfy | `NOT EXISTS (... NOT EXISTS (...))` |

For example, a position requires **SQL, Java, and Git**:

| Candidate | SQL | Java | Git | Has at least one? | Has all? |
|---|---|---|---|---|---|
| An | Yes | Yes | Yes | Yes | **Yes** |
| Bình | Yes | Yes | No | Yes | **No** |
| Chi | Yes | Yes | Yes | Yes | **Yes** |
| Dũng | No | No | No | No | **No** |

A single `EXISTS` suffices to check **at least one skill**. To verify **every skill in a dynamic requirement set**, we need to check whether any **required skill is missing**.

The key is not counting how many times `NOT` appears, but understanding **what is being negated** at each level.

## 2. Logical Idea: "All" Equals "No Counterexample"

Notation:

- `C` is the set of candidates.
- `R` is the set of required skills.
- `P(c, r)` means "candidate `c` satisfies skill `r`."

The goal is to find candidates `c` satisfying:

\[
\forall r \in R,\;P(c,r).
\]

Read: **For every skill `r` in the required set, candidate `c` satisfies `r`**.

Logically equivalent to:

\[
\neg\exists r\in R:\neg P(c,r).
\]

Read: **There does not exist any required skill that the candidate fails to satisfy**.

If "satisfying a skill" is represented by **the existence of a valid verified row**, then:

\[
P(c,r)
\equiv
\exists s:\bigl(s.candidate\_id=c.id
\land s.skill\_id=r.id
\land s.verified=true\bigr).
\]

Substituting into the expression above:

\[
\neg\exists r\in R:
\neg\exists s:\text{matching\_verified\_skill}(s,c,r).
\]

This becomes the two layers of negation in SQL:

```sql
SELECT ...
FROM candidates AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM required_skills AS r
    WHERE NOT EXISTS (
        SELECT 1
        FROM candidate_skills AS cs
        WHERE cs.candidate_id = c.candidate_id
          AND cs.skill_id = r.skill_id
          AND cs.is_verified = TRUE
    )
);
```

Here `required_skills` is a **conceptual name for the requirement source**, not yet the practice table. Next, we draw that source from `lesson199_skills` with `is_required = TRUE`.

### 2.1. Reading the Query from the Inside Out

1. **Inner `NOT EXISTS`**: for candidate `c` and required skill `r`, checks that **no valid verification record exists**.
2. **`WHERE NOT EXISTS (inner)`** on the required skills table: retains only skills `r` that are **missing**.
3. **Outer `NOT EXISTS`**: selects the candidate only when the set of **missing** skills is empty.

Thus:

```text
Candidate c
    │
    ├─ Check each skill r in required set R
    │      │
    │      └─ Is there a valid candidate_skills row for (c, r)?
    │                  │
    │                  ├─ Yes → not a missing skill
    │                  └─ No  → found a counterexample
    │
    └─ Does any counterexample exist?
               │
               ├─ Yes → exclude candidate
               └─ No  → select candidate
```

**No `ELSE` branch or count-equals-zero check is needed:** `NOT EXISTS` returns a boolean based purely on **whether the subquery row set is empty**.

## 3. Setting Up PostgreSQL Practice Data

We design three tables:

- `lesson199_candidates`: list of candidates.
- `lesson199_skills`: skill catalog, with an `is_required` flag marking mandatory skills.
- `lesson199_candidate_skills`: which skills each candidate holds and whether verification is complete.

Use a **practice database** and run table creation and inserts once.

### 3.1. Creating the Tables

```sql
CREATE TABLE lesson199_candidates (
    candidate_id INTEGER PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL
);

CREATE TABLE lesson199_skills (
    skill_id INTEGER PRIMARY KEY,
    skill_name VARCHAR(100) NOT NULL UNIQUE,
    is_required BOOLEAN NOT NULL
);

CREATE TABLE lesson199_candidate_skills (
    candidate_id INTEGER NOT NULL
        REFERENCES lesson199_candidates(candidate_id),
    skill_id INTEGER NOT NULL
        REFERENCES lesson199_skills(skill_id),
    is_verified BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (candidate_id, skill_id)
);
```

The composite primary key `(candidate_id, skill_id)` guarantees each candidate–skill pair appears **at most once** in this table. In a system allowing multiple verification attempts, you might have a separate history table; `EXISTS` would still simply check for **at least one passing record**.

### 3.2. Inserting the Dataset

```sql
INSERT INTO lesson199_candidates (candidate_id, full_name)
VALUES
    (1, 'An'),
    (2, 'Bình'),
    (3, 'Chi'),
    (4, 'Dũng'),
    (5, 'Hà'),
    (6, 'Lan');

INSERT INTO lesson199_skills (
    skill_id, skill_name, is_required
)
VALUES
    (10, 'SQL',    TRUE),
    (20, 'Java',   TRUE),
    (30, 'Git',    TRUE),
    (40, 'Docker', FALSE);

INSERT INTO lesson199_candidate_skills (
    candidate_id, skill_id, is_verified
)
VALUES
    -- An: all three required skills; Docker is an extra skill.
    (1, 10, TRUE),
    (1, 20, TRUE),
    (1, 30, TRUE),
    (1, 40, TRUE),

    -- Bình: missing Git.
    (2, 10, TRUE),
    (2, 20, TRUE),

    -- Chi: exactly the three required skills.
    (3, 10, TRUE),
    (3, 20, TRUE),
    (3, 30, TRUE),

    -- Dũng: no skill rows at all.

    -- Hà: has a Git row, but Git is not verified yet.
    (5, 10, TRUE),
    (5, 20, TRUE),
    (5, 30, FALSE),

    -- Lan: all three required skills;
    -- has a Docker row, but Docker is not verified yet.
    (6, 10, TRUE),
    (6, 20, TRUE),
    (6, 30, TRUE),
    (6, 40, FALSE);
```

These pairs are **illustrative sample data**, not real personal information.

### 3.3. Viewing the Data as a Matrix

`✓` in the matrix below means a row exists with `is_verified = TRUE`. `–` means either no row exists or it is unverified; when testing "satisfies skill," both count as **not met**.

| Candidate | SQL (required) | Java (required) | Git (required) | Docker (optional) | Has all required skills? |
|---|---|---|---|---|---|
| An | ✓ | ✓ | ✓ | ✓ | **Yes** |
| Bình | ✓ | ✓ | – | – | No |
| Chi | ✓ | ✓ | ✓ | – | **Yes** |
| Dũng | – | – | – | – | No |
| Hà | ✓ | ✓ | – (unverified) | – | No |
| Lan | ✓ | ✓ | ✓ | – (unverified) | **Yes** |

The expected answer for "**all required skills verified**" is **An, Chi, and Lan**.

Having Docker or not **has no effect** on this requirement because `is_required = FALSE`.

## 4. Writing the Complete Nested NOT EXISTS Query

```sql
SELECT
    c.candidate_id,
    c.full_name
FROM lesson199_candidates AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM lesson199_skills AS r
    WHERE r.is_required = TRUE
      AND NOT EXISTS (
          SELECT 1
          FROM lesson199_candidate_skills AS cs
          WHERE cs.candidate_id = c.candidate_id
            AND cs.skill_id = r.skill_id
            AND cs.is_verified = TRUE
      )
)
ORDER BY c.candidate_id;
```

Result:

| candidate_id | full_name |
|---:|---|
| 1 | An |
| 3 | Chi |
| 6 | Lan |

### 4.1. Outer Layer: One Row per Candidate to Evaluate

```sql
FROM lesson199_candidates AS c
WHERE NOT EXISTS (...)
```

Each candidate from `c` is tested against the entire required skill set. Columns of `c` remain accessible inside the innermost subquery—making it a **correlated subquery**.

### 4.2. Middle Layer: Finding Missing Required Skills

```sql
SELECT 1
FROM lesson199_skills AS r
WHERE r.is_required = TRUE
  AND NOT EXISTS (...)
```

Source `r` is the required skills catalog. A row `r` enters this subquery's output only if:

- The skill is actually required, **and**
- **No valid verified row exists** for that skill and the current candidate.

In other words, the middle query produces the **list of counterexamples**: required skills the candidate has not met.

### 4.3. Inner Layer: Does a Row Prove the Skill Is Satisfied?

```sql
SELECT 1
FROM lesson199_candidate_skills AS cs
WHERE cs.candidate_id = c.candidate_id
  AND cs.skill_id = r.skill_id
  AND cs.is_verified = TRUE
```

All three predicates must hold together:

1. `cs.candidate_id = c.candidate_id`: matches the **candidate** under evaluation.
2. `cs.skill_id = r.skill_id`: matches the required **skill** under evaluation.
3. `cs.is_verified = TRUE`: that skill is **verified**.

If at least one row satisfies all three, `EXISTS` is TRUE, so inner `NOT EXISTS` is FALSE. The skill is **not a counterexample**.

If zero rows match, inner `NOT EXISTS` is TRUE: the candidate is **missing this required skill**.

### 4.4. Why Are There Two NOTs?

```sql
WHERE NOT EXISTS (                -- There is no missing requirement.
    SELECT 1
    FROM lesson199_skills AS r
    WHERE r.is_required = TRUE
      AND NOT EXISTS (            -- Is requirement r missing?
          SELECT 1
          FROM lesson199_candidate_skills AS cs
          WHERE cs.candidate_id = c.candidate_id
            AND cs.skill_id = r.skill_id
            AND cs.is_verified = TRUE
      )
)
```

**The inner NOT** flags a requirement **lacking proof of completion**. **The outer NOT** enforces that **zero missing requirements exist**.

Keeping only one of the two negations changes the relationship completely. Never "cancel out two NOTs into one" intuitively; the two negations apply to **two different existential checks**.

## 5. Tracing Each Candidate to Understand the Output

For **An**:

1. SQL: verified → not missing.
2. Java: verified → not missing.
3. Git: verified → not missing.
4. No missing required skills → outer `NOT EXISTS` is TRUE → **An selected**.

For **Bình**:

1. SQL: present.
2. Java: present.
3. Git: no matching row.
4. At least one missing required skill (Git) found → outer `NOT EXISTS` is FALSE → **Bình excluded**.

For **Hà**:

1. SQL: verified.
2. Java: verified.
3. Git: **row exists** yet `is_verified = FALSE`.
4. Inner query finds no **valid** Git row, so Git is still missing → **Hà excluded**.

For **Dũng**:

1. SQL missing.
2. Java missing.
3. Git missing.
4. Plenty of counterexamples exist → **Dũng excluded**.

For **Lan**:

1. SQL, Java, and Git are all valid.
2. Docker is optional and unverified.
3. Zero counterexamples in the **required set** → **Lan selected**.

**Satisfying all** does not mean holding every skill in the entire database; it means satisfying **every element in the required set defined by the query**.

## 6. Diagnostic Query: Listing Exactly Which Requirements Are Missing

Before adding the outer negation, you can inspect the exact list of **candidate – missing required skill** pairs. This step makes double `NOT EXISTS` crystal clear.

```sql
SELECT
    c.candidate_id,
    c.full_name,
    r.skill_id,
    r.skill_name AS missing_skill
FROM lesson199_candidates AS c
CROSS JOIN lesson199_skills AS r
WHERE r.is_required = TRUE
  AND NOT EXISTS (
      SELECT 1
      FROM lesson199_candidate_skills AS cs
      WHERE cs.candidate_id = c.candidate_id
        AND cs.skill_id = r.skill_id
        AND cs.is_verified = TRUE
  )
ORDER BY c.candidate_id, r.skill_id;
```

Expected output:

| Candidate | Missing skill |
|---|---|
| Bình | Git |
| Dũng | SQL |
| Dũng | Java |
| Dũng | Git |
| Hà | Git |

An, Chi, and Lan **do not appear** in the missing-skills list.

Here `CROSS JOIN` generates **candidate × skill** pairs to inspect every requirement. On tiny learning datasets this is great for visualization. With large candidate and skill counts, you do not need to materialize the full Cartesian product in production; the nested `NOT EXISTS` lets the optimizer choose an efficient plan.

### 6.1. Same Idea Using LEFT JOIN to Find Missing Pairs

```sql
SELECT
    c.candidate_id,
    c.full_name,
    r.skill_name AS missing_skill
FROM lesson199_candidates AS c
CROSS JOIN lesson199_skills AS r
LEFT JOIN lesson199_candidate_skills AS cs
    ON cs.candidate_id = c.candidate_id
   AND cs.skill_id = r.skill_id
   AND cs.is_verified = TRUE
WHERE r.is_required = TRUE
  AND cs.candidate_id IS NULL
ORDER BY c.candidate_id, r.skill_id;
```

`cs.is_verified = TRUE` sits inside `ON` so that only a **valid** verification counts as a match. Since Hà has Git with `is_verified = FALSE`, `LEFT JOIN` finds no valid match, and `cs.candidate_id IS NULL` catches the missing skill.

Here `cs.candidate_id` is part of the **`NOT NULL` primary key**, so `IS NULL` reliably identifies **unmatched** rows. In other schemas, pick a right-hand column guaranteed non-`NULL` whenever a match exists.

## 7. The "All" Query Can Evaluate to True When the Required Set Is Empty

This is a very important edge case.

If the set of required skills **has zero rows**, does a candidate "have all required skills"?

Under standard mathematical logic:

\[
\forall r \in \varnothing,\;P(c,r)
\]

is **TRUE**. This is called **vacuous truth**: no required element exists to act as a counterexample.

Nested `NOT EXISTS` behaves the exact same way:

1. The middle query checks required skills `r`: **zero rows**.
2. `NOT EXISTS (middle query)` is TRUE for **every candidate**.
3. Thus **all six candidates** are selected, including Dũng.

### 7.1. Testing an Empty Required Set Without Modifying Base Data

```sql
WITH required_skills AS (
    SELECT skill_id
    FROM lesson199_skills
    WHERE is_required = TRUE
      AND 1 = 0                 -- Force an empty set for demonstration.
)
SELECT
    c.candidate_id,
    c.full_name
FROM lesson199_candidates AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM required_skills AS r
    WHERE NOT EXISTS (
        SELECT 1
        FROM lesson199_candidate_skills AS cs
        WHERE cs.candidate_id = c.candidate_id
          AND cs.skill_id = r.skill_id
          AND cs.is_verified = TRUE
    )
)
ORDER BY c.candidate_id;
```

The result is **An, Bình, Chi, Dũng, Hà, Lan**.

This is **logically true for "every element in the empty set,"** yet may **violate business rules** if a hiring pipeline must never have an empty required-skills list.

### 7.2. When Business Rules Require a Non-Empty Required Set

Add `EXISTS` to verify the required set has at least one row:

```sql
WITH required_skills AS (
    SELECT skill_id
    FROM lesson199_skills
    WHERE is_required = TRUE
      AND 1 = 0
)
SELECT
    c.candidate_id,
    c.full_name
FROM lesson199_candidates AS c
WHERE EXISTS (
    SELECT 1
    FROM required_skills
)
AND NOT EXISTS (
    SELECT 1
    FROM required_skills AS r
    WHERE NOT EXISTS (
        SELECT 1
        FROM lesson199_candidate_skills AS cs
        WHERE cs.candidate_id = c.candidate_id
          AND cs.skill_id = r.skill_id
          AND cs.is_verified = TRUE
    )
);
```

Because `required_skills` is empty, the result is now **0 candidates**.

**The business rule must be explicitly defined:**

- If zero requirements means every candidate passes by default, keep plain double `NOT EXISTS`.
- If zero requirements means the job posting is **misconfigured**, add a **non-empty requirement set** guard—or even better, validate the configuration upstream.

### 7.3. What If the Candidates Table Is Empty?

If `lesson199_candidates` has zero rows, the query returns zero candidates even when the required set is empty. `NOT EXISTS` never "invents" candidates: it only filters rows **already present** in the outer table.

## 8. ALL Required vs. EXACTLY Required

Distinguish two requirements:

1. **Has all required skills**: may also hold extra skills outside the required list.
2. **Has strictly and only the required skills**: misses no required skills AND holds no valid skills outside the required set.

Our main problem is type **(1)**. On the sample data, An has verified Docker yet still meets **all requirements**.

To express type **(2)**, add a symmetric negation:

- Missing zero required skills.
- Holding zero verified skills **outside the required set**.

PostgreSQL example:

```sql
SELECT
    c.candidate_id,
    c.full_name
FROM lesson199_candidates AS c
WHERE
    -- (A) Missing no required skill.
    NOT EXISTS (
        SELECT 1
        FROM lesson199_skills AS r
        WHERE r.is_required = TRUE
          AND NOT EXISTS (
              SELECT 1
              FROM lesson199_candidate_skills AS cs
              WHERE cs.candidate_id = c.candidate_id
                AND cs.skill_id = r.skill_id
                AND cs.is_verified = TRUE
          )
    )
    AND
    -- (B) Holds no verified skill outside the required set.
    NOT EXISTS (
        SELECT 1
        FROM lesson199_candidate_skills AS cs
        WHERE cs.candidate_id = c.candidate_id
          AND cs.is_verified = TRUE
          AND NOT EXISTS (
              SELECT 1
              FROM lesson199_skills AS r
              WHERE r.skill_id = cs.skill_id
                AND r.is_required = TRUE
          )
    )
ORDER BY c.candidate_id;
```

On the sample data, this returns **Chi and Lan**:

- **An** is excluded for having **verified** Docker, which is outside the required set.
- **Chi** has exactly the three verified required skills.
- **Lan** has a Docker row with `is_verified = FALSE`, so Docker **does not count** as a verified extra skill.

This checks **set equality of valid skills**, whereas "has all" checks **superset inclusion**.

Never add extra-skill exclusion predicates if the business only asked "meets all requirements"—you would unfairly reject overqualified candidates.

## 9. One Level of NOT EXISTS or Two Levels of NOT EXISTS?

Not every question containing the word **"all"** needs two `NOT EXISTS` clauses.

### 9.1. When Every Item to Check Already Exists as a Row: One Level Suffices

Suppose a table `tasks(task_id, team_id, status)` exists, and you want teams where **all assigned tasks are done**. Each `tasks` row is already an item to test. Simply check for **unfinished tasks**:

```sql
-- Design illustration; assumes teams(team_id) and
-- tasks(task_id, team_id, status) exist.
SELECT
    t.team_id
FROM teams AS t
WHERE NOT EXISTS (
    SELECT 1
    FROM tasks AS x
    WHERE x.team_id = t.team_id
      AND (
          x.status <> 'DONE'
          OR x.status IS NULL
      )
);
```

One `NOT EXISTS` is enough: it says "**no task is currently not done**."

Note that a team with **zero tasks** also passes under empty-set vacuous truth. To require at least one task, add `EXISTS (SELECT 1 FROM tasks ...)`.

### 9.2. When You Must Match Evidence Against Each Requirement: Two Levels Are Natural

For "every required skill has a verification," each requirement `r` needs an existential check for a **matching evidence row** `cs`. Thus the logic reads:

```text
THERE DOES NOT EXIST a required skill r
    FOR WHICH THERE DOES NOT EXIST a matching valid verification cs.
```

Two nested `NOT EXISTS` clauses mirror this structure directly.

**Negation depth is not a mechanical rule counting the word "all."** Ask:

- Does the set of items to check already exist as individual rows on the target entity?
- Is "satisfied" represented by **another row having to exist**?
- What exact counterexample are you ruling out?

## 10. Correlated Subqueries and Alias Scope

The two-level `NOT EXISTS` pattern uses **three aliases across three scopes**:

```sql
SELECT c.candidate_id
FROM lesson199_candidates AS c          -- Level 0: candidate.
WHERE NOT EXISTS (
    SELECT 1
    FROM lesson199_skills AS r          -- Level 1: required skill.
    WHERE r.is_required = TRUE
      AND NOT EXISTS (
          SELECT 1
          FROM lesson199_candidate_skills AS cs -- Level 2: verification.
          WHERE cs.candidate_id = c.candidate_id
            AND cs.skill_id = r.skill_id
            AND cs.is_verified = TRUE
      )
);
```

Inside the deepest subquery:

- `cs` is the current row of `lesson199_candidate_skills`.
- `r` comes from the **parent subquery**, representing one required skill.
- `c` comes from the **outermost query**, representing one candidate.

SQL allows inner subqueries to **reference columns from enclosing outer scopes**. That is the foundation of a **correlated subquery**.

### 10.1. Missing the Candidate Correlation Predicate

A dangerous bug:

```sql
-- WRONG: forgot to bind to candidate c.
SELECT c.candidate_id, c.full_name
FROM lesson199_candidates AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM lesson199_skills AS r
    WHERE r.is_required = TRUE
      AND NOT EXISTS (
          SELECT 1
          FROM lesson199_candidate_skills AS cs
          WHERE cs.skill_id = r.skill_id
            AND cs.is_verified = TRUE
      )
);
```

`cs.candidate_id = c.candidate_id` was dropped. Now the query merely asks:

> "For each required skill, has **someone in the system** verified it?"

Because someone in the sample data holds SQL, Java, and Git, this buggy query selects **all six candidates**, including Dũng. It never verifies that **each candidate** holds every skill.

### 10.2. Missing the Skill Correlation Predicate

Another bug:

```sql
-- WRONG: forgot to bind to the current skill r.
SELECT c.candidate_id, c.full_name
FROM lesson199_candidates AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM lesson199_skills AS r
    WHERE r.is_required = TRUE
      AND NOT EXISTS (
          SELECT 1
          FROM lesson199_candidate_skills AS cs
          WHERE cs.candidate_id = c.candidate_id
            AND cs.is_verified = TRUE
      )
);
```

`cs.skill_id = r.skill_id` was dropped. Now as long as a candidate has **any single verified skill**, the inner query returns a row for **every required skill**, letting underqualified candidates pass.

The two essential correlation predicates are:

```sql
cs.candidate_id = c.candidate_id
AND cs.skill_id = r.skill_id
```

With composite keys or requirements scoped by **department, program, or time period**, include those scoping predicates too.

## 11. Is Replacing with NOT IN or Inequality Safe?

### 11.1. The NULL Trap with NOT IN

Someone might try writing "skill IDs not among existing skills" using `NOT IN`. However, `NOT IN` behaves surprisingly whenever the subquery returns **`NULL`**.

Standalone example:

```sql
SELECT
    30 NOT IN (10, 20) AS without_null,
    30 NOT IN (10, 20, NULL) AS with_null;
```

In PostgreSQL:

- `30 NOT IN (10, 20)` is `TRUE`.
- `30 NOT IN (10, 20, NULL)` is **`NULL`/UNKNOWN**, not `TRUE`.

Inside `WHERE`, UNKNOWN is filtered out just like FALSE. Thus a single unexpected `NULL` in the comparison set can break "not in set" filters.

In our practice schema, `skill_id` is a `NOT NULL` primary key in skills and a `NOT NULL` foreign key in candidate_skills, so a `NOT IN` version might avoid that specific trap here. Still, for general data sources, **`NOT EXISTS` with explicit correlation predicates is safer and clearer for missing-relationship checks**.

### 11.2. Inequality (`<>`) Does Not Test "Missing"

Another mistake:

```sql
-- Wrong way to check if skill r is missing.
WHERE cs.skill_id <> r.skill_id
```

If a candidate has SQL and we are testing Git, `SQL <> Git` is TRUE. That **does not prove** the candidate lacks Git: they might also hold Git in another row.

To prove a relationship is missing, test that **no matching row exists**, not that some **non-matching row exists**.

That is why `NOT EXISTS (... WHERE cs.skill_id = r.skill_id ...)` is the right formulation.

## 12. Duplicate Data and the Role of EXISTS

`EXISTS` cares only whether the subquery produces **at least one row**:

- Zero rows → FALSE.
- One row → TRUE.
- Ten rows → still TRUE.

Thus if a system keeps verification history and a candidate has multiple passing records for the same skill, inner `NOT EXISTS` still accurately tests whether **at least one valid proof exists**.

Hypothetical history-table example:

```sql
-- Assumes verification_history can have multiple rows per pair.
SELECT
    c.candidate_id,
    c.full_name
FROM lesson199_candidates AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM lesson199_skills AS r
    WHERE r.is_required = TRUE
      AND NOT EXISTS (
          SELECT 1
          FROM verification_history AS h
          WHERE h.candidate_id = c.candidate_id
            AND h.skill_id = r.skill_id
            AND h.verification_status = 'PASSED'
      )
);
```

If a candidate passed the same skill twice, `EXISTS` is still TRUE. No `DISTINCT` is needed to express "at least one."

Conversely, if you use a counting approach, guard against multiple verification rows inflating `COUNT(*)` above the number of **distinct** skills achieved.

### 12.1. Duplicates in the Required Set Itself

If the required set comes from a query that could emit **the same skill multiple times**, double `NOT EXISTS` still expresses **no required row missing** accurately; repeating the same skill does not alter whether matching verification exists.

By contrast, `COUNT(*)`-based alternatives must **deduplicate the required set** first, otherwise requirements get double-counted.

In our practice schema, `lesson199_skills.skill_id` is a primary key so no duplicate skills exist in the base table. Still, a `JOIN` building requirements from other tables can easily introduce duplicates.

## 13. Comparing Against GROUP BY and HAVING COUNT(DISTINCT)

Another way to verify "has all required skills" is **counting required skills**, **counting distinct verified required skills per candidate**, and checking equality.

Example:

```sql
WITH required_skills AS (
    SELECT skill_id
    FROM lesson199_skills
    WHERE is_required = TRUE
),
required_count AS (
    SELECT COUNT(*) AS required_total
    FROM required_skills
)
SELECT
    c.candidate_id,
    c.full_name
FROM lesson199_candidates AS c
CROSS JOIN required_count AS rc
LEFT JOIN lesson199_candidate_skills AS cs
    ON cs.candidate_id = c.candidate_id
   AND cs.is_verified = TRUE
   AND cs.skill_id IN (
       SELECT skill_id
       FROM required_skills
   )
GROUP BY
    c.candidate_id,
    c.full_name,
    rc.required_total
HAVING COUNT(DISTINCT cs.skill_id) = rc.required_total
ORDER BY c.candidate_id;
```

On the sample data, this also returns **An, Chi, Lan**.

### 13.1. Why Must You Count DISTINCT?

If each skill can have **multiple verification records**, `COUNT(*)` or `COUNT(cs.skill_id)` counts **verification rows**, not distinct required skills completed.

For instance, a candidate with:

| Skill | PASSED records |
|---|---:|
| SQL | 2 |
| Java | 1 |
| Git | 0 |

has **3 PASSED rows**, yet only **2 distinct skills met**. With 3 required skills, `COUNT(*) = 3` would falsely accept the candidate. `COUNT(DISTINCT skill_id) = 2` measures distinct skills met, preventing row counts from masquerading as requirement coverage.

In our practice table, the composite primary key already forbids duplicates; `DISTINCT` keeps the generalized query accurate if the source schema changes.

### 13.2. Filter to the Exact Required Set Before Counting

If you forget to restrict `cs.skill_id` to the required set, a candidate with **SQL, Java, Docker** would count 3 skills and falsely pass a requirement for **SQL, Java, Git**.

Two sets having the same size **does not mean they contain the same elements**. Counting is valid only when:

1. Every counted element belongs to the **required set**.
2. Each required element is counted **at most once**.
3. Every element in the required set is scoped identically.

Nested `NOT EXISTS` expresses **checking each requirement directly** with less room for counting bugs.

### 13.3. Empty Required-Set Case

With an empty `required_skills` CTE:

- `required_total = 0`.
- `LEFT JOIN` still yields one row per candidate with `cs.skill_id = NULL`.
- `COUNT(DISTINCT cs.skill_id) = 0`.

Thus the `HAVING` query above also selects **every candidate**, matching double `NOT EXISTS`'s vacuous truth behavior.

If business rules forbid an empty required set, add `rc.required_total > 0` in `HAVING` or `WHERE` appropriately.

### 13.4. When Is COUNT/HAVING Preferable?

`GROUP BY/HAVING` works well when you simultaneously want to output:

- Total required skills.
- Number of skills completed.
- Number of skills missing.
- Completion percentage.

When you only need a boolean **"meets all requirements or not,"** double `NOT EXISTS` expresses the logic directly without count comparisons and handles duplicates automatically.

Never assume one approach is universally faster than the other. Optimizers can rewrite subqueries to anti-joins, leverage indexes, or choose different execution strategies depending on data and DBMS.

## 14. Using EXCEPT for Set Difference

In PostgreSQL, the `EXCEPT` set operator returns elements in the first set **that do not appear in** the second set.

Idea:

```text
Required skills
      EXCEPT
Candidate's verified skills
      =
Missing skills
```

If the set difference is **empty**, the candidate satisfies every requirement:

```sql
SELECT
    c.candidate_id,
    c.full_name
FROM lesson199_candidates AS c
WHERE NOT EXISTS (
    SELECT r.skill_id
    FROM lesson199_skills AS r
    WHERE r.is_required = TRUE

    EXCEPT

    SELECT cs.skill_id
    FROM lesson199_candidate_skills AS cs
    WHERE cs.candidate_id = c.candidate_id
      AND cs.is_verified = TRUE
)
ORDER BY c.candidate_id;
```

The result is again **An, Chi, Lan**.

`EXCEPT` (without `ALL`) uses **set** semantics, removing duplicates. This closely mirrors **relational division** in relational algebra: finding entities related to **every** element of a divisor set.

Compatibility note: PostgreSQL, SQL Server, and SQLite support `EXCEPT`; Oracle traditionally uses `MINUS` (newer versions support expanded syntax). `EXCEPT` support in MySQL/MariaDB depends on version. Double `NOT EXISTS` is generally more portable across engines.

## 15. Relational Division: Why Does This Problem Have Its Own Name?

In relational algebra, suppose:

- `CandidateSkills(candidate_id, skill_id)` is the relation of satisfied skills.
- `RequiredSkills(skill_id)` is the set of required skills.

Requirement:

> Find `candidate_id`s such that for **every `skill_id` in `RequiredSkills`**, the pair `(candidate_id, skill_id)` belongs to `CandidateSkills`.

This is **relational division**: a set of `(candidate, skill)` pairs is "divided" by the skill set to obtain candidates satisfying every element.

SQL's double `NOT EXISTS` expresses relational division **without SQL needing a dedicated `DIVIDE` operator**.

### 15.1. Three-Set Model

```text
C = {An, Bình, Chi, Dũng, Hà, Lan}

R = {SQL, Java, Git}

Verified skills:
An   → {SQL, Java, Git, Docker}
Bình → {SQL, Java}
Chi  → {SQL, Java, Git}
Dũng → {}
Hà   → {SQL, Java}
Lan  → {SQL, Java, Git}

Find c where R is a subset of c's verified skills:
→ {An, Chi, Lan}
```

Set formula:

\[
R \subseteq Skills(c)
\iff
R \setminus Skills(c)=\varnothing.
\]

Both double `NOT EXISTS` and `EXCEPT` work by proving the **set difference is empty**.

## 16. Entity-Dependent Requirements: Roles, Cohorts, or Periods

In the initial example, **every candidate shared one required set**. Real systems often vary requirements by entity:

- Backend roles require SQL, Java, Git.
- Data Analyst roles require SQL, Python.
- Courses A and B have different mandatory prerequisites.
- Rules change by year or department.

Here set `R` depends on candidate `c` rather than being a single global list.

### 16.1. Hypothetical Role-Based Example

Suppose we have:

```text
candidates(candidate_id, role_id, full_name)
role_requirements(role_id, skill_id)
candidate_skills(candidate_id, skill_id, is_verified)
```

Requirement: **candidates satisfying every required skill of the role they applied for**.

```sql
-- Design illustration; tables here are hypothetical,
-- not the lesson199_... tables created above.
SELECT
    c.candidate_id,
    c.full_name,
    c.role_id
FROM candidates AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM role_requirements AS r
    WHERE r.role_id = c.role_id
      AND NOT EXISTS (
          SELECT 1
          FROM candidate_skills AS cs
          WHERE cs.candidate_id = c.candidate_id
            AND cs.skill_id = r.skill_id
            AND cs.is_verified = TRUE
      )
);
```

The crucial predicate is:

```sql
r.role_id = c.role_id
```

It ensures each candidate is checked only against **their own role's requirements**. Omitting it would require candidates to satisfy **skills for every role in the entire system**.

### 16.2. Time-Bounded Validity

Suppose verifications count only if **unexpired**, and the table has `expires_on DATE` (hypothetical model). The evidence check must enforce validity as of the evaluation date:

```sql
-- Design illustration with expires_on; not runnable directly
-- against Section 3's lesson199_candidate_skills table.
WHERE cs.candidate_id = c.candidate_id
  AND cs.skill_id = r.skill_id
  AND cs.is_verified = TRUE
  AND (
       cs.expires_on IS NULL
       OR cs.expires_on >= DATE '2026-11-14'
  )
```

If `expires_on` means the **last valid day**, `>=` fits. If it means an **exclusive end boundary**, use `>`. Always confirm business boundary definitions.

Key point: **every condition defining "valid verification" belongs inside the innermost evidence subquery**, otherwise an expired certificate could falsely count as meeting the requirement.

## 17. "Every Order Has at Least One Line Item": Same Template

Another example outside skills: check **customers whose every order has at least one line item**.

Assume three tables exist:

```text
customers(customer_id, customer_name)
orders(order_id, customer_id)
order_items(item_id, order_id)
```

Logical specification:

- For each customer `c`,
- **There is no order `o` belonging to that customer** for which
- **There is no line item `i` belonging to order `o`**.

SQL:

```sql
-- Hypothetical schema example; does not use lesson199_... tables.
SELECT
    c.customer_id,
    c.customer_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND NOT EXISTS (
          SELECT 1
          FROM order_items AS i
          WHERE i.order_id = o.order_id
      )
);
```

Note that **customers with zero orders** also pass via empty-set logic: they have zero orders acting as counterexamples ("order without line items").

If business rules require the customer to have **at least one order** AND every order to have line items:

```sql
SELECT
    c.customer_id,
    c.customer_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
)
AND NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND NOT EXISTS (
          SELECT 1
          FROM order_items AS i
          WHERE i.order_id = o.order_id
      )
);
```

This is a textbook combination of **"at least one"** and **"every single one."**

## 18. "Suppliers Carrying Every Needed Product": Common Variant

Suppose we have:

- `suppliers(supplier_id, supplier_name)`.
- `required_products(product_id)`.
- `supplier_products(supplier_id, product_id, is_available)`.

Requirement: suppliers that **have every product on the procurement list available**.

```sql
-- Hypothetical schema example; tables are not created in this lesson.
SELECT
    s.supplier_id,
    s.supplier_name
FROM suppliers AS s
WHERE NOT EXISTS (
    SELECT 1
    FROM required_products AS r
    WHERE NOT EXISTS (
        SELECT 1
        FROM supplier_products AS sp
        WHERE sp.supplier_id = s.supplier_id
          AND sp.product_id = r.product_id
          AND sp.is_available = TRUE
    )
);
```

Only entity names change; the logical skeleton stays identical:

```text
There does not exist a required product r
    for which there does not exist an available row (supplier s, product r).
```

To enforce stricter criteria like sufficient **order quantity**, replace `sp.is_available` with a quantity check at the right grain, such as `sp.available_quantity >= r.required_quantity`. If one supplier holds stock across multiple warehouses or inventory rows per product, sum stock first before checking; a single `sp` row may not represent total available stock.

## 19. Performance and Indexes for Double NOT EXISTS

Two nested subqueries **do not mean the DBMS inevitably runs nested loops at fixed depth cost**. Optimizers can rewrite parts into **anti-joins**, leverage indexes, or pick alternative plans.

Still, these correlation keys are central:

```sql
cs.candidate_id = c.candidate_id
AND cs.skill_id = r.skill_id
```

Our practice table already declares:

```sql
PRIMARY KEY (candidate_id, skill_id)
```

In PostgreSQL, the primary key builds a unique index supporting rapid lookups by **`(candidate_id, skill_id)` pair**, ideal for the innermost evidence probe.

Depending on skill catalog size and the ratio of required skills, you can also consider an index filtering `is_required`. PostgreSQL example:

```sql
-- Consider when skills table is large and queries filter required skills.
CREATE INDEX lesson199_required_skills_idx
    ON lesson199_skills (skill_id)
    WHERE is_required = TRUE;
```

This is a **partial index**, specific to PostgreSQL. On our 4-skill sample table, adding this index brings zero speedup; a sequential scan is faster.

### 19.1. Inspecting the Plan with EXPLAIN

```sql
EXPLAIN
SELECT c.candidate_id
FROM lesson199_candidates AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM lesson199_skills AS r
    WHERE r.is_required = TRUE
      AND NOT EXISTS (
          SELECT 1
          FROM lesson199_candidate_skills AS cs
          WHERE cs.candidate_id = c.candidate_id
            AND cs.skill_id = r.skill_id
            AND cs.is_verified = TRUE
      )
);
```

`EXPLAIN` shows the estimated plan. `EXPLAIN ANALYZE` **executes the query** to measure timings; run it only in an appropriate environment. Never conclude that double `NOT EXISTS` is always slower than `GROUP BY/HAVING` purely from surface syntax.

### 19.2. Narrow the Required Set Before Testing

If there are thousands of skills yet a role requires only three, filter `r` by **role, program, effective dates, and required flag** before checking for gaps.

Omitting a filter in the middle query hurts not just performance—it **changes the entire question**, demanding candidates hold every skill in the database regardless of relevance.

## 20. DBMS Differences and SQL Three-Valued Logic Notes

### 20.1. EXISTS and NOT EXISTS Are Universal SQL

`EXISTS (subquery)` and `NOT EXISTS (subquery)` work across PostgreSQL, MySQL/MariaDB, SQL Server, Oracle Database, SQLite, and most other engines. Both depend strictly on **whether the subquery returns any rows**.

When writing `SELECT 1` inside, the `1` **is not compared against anything**. `SELECT 1` simply emits an arbitrary value per matching row; `EXISTS` tests **row presence**, ignoring selected column values.

```sql
-- Both check whether at least one matching row exists.
EXISTS (SELECT 1 FROM lesson199_candidate_skills AS cs WHERE ...)
EXISTS (SELECT cs.skill_id FROM lesson199_candidate_skills AS cs WHERE ...)
```

Using `1` signals to readers that no column data is being consumed.

### 20.2. BOOLEAN Types Vary Across Engines

PostgreSQL examples write:

```sql
WHERE r.is_required = TRUE
  AND cs.is_verified = TRUE
```

In SQL Server, schemas often use `BIT` and compare `= 1` instead of boolean literals. In MySQL or SQLite, boolean flags often align with `0`/`1` numeric representations depending on schema. When porting across DBMSs, adapt flag predicates to the **actual column type** while keeping the nested `NOT EXISTS` structure intact.

### 20.3. EXISTS Is Not Broken by NULL the Way NOT IN Is

`EXISTS` returns TRUE whenever the subquery emits a row, **even if the selected column on that row is `NULL`**. In our pattern, matching evidence is decided inside `WHERE`; a `NULL` in some other column never turns `EXISTS` into UNKNOWN.

Conversely, `NOT IN` can return UNKNOWN whenever the inner set contains `NULL`. Thus for finding **missing keyed relationships**, `NOT EXISTS` is much more resilient.

### 20.4. Correlation Is Logical Semantics, Not a Physical Execution Mandate

"Correlated" simply means the subquery **references a column from an outer query**. It does not force SQL to physically re-run the subquery from scratch for each row in fixed order. The engine is free to optimize however it chooses while preserving semantic results.

## 21. Common Mistakes and How to Fix Them

### Mistake 1: Using Single EXISTS and Selecting Partially Qualified Candidates

```sql
-- Only proves at least one required skill is verified.
WHERE EXISTS (
    SELECT 1
    FROM lesson199_skills AS r
    JOIN lesson199_candidate_skills AS cs
        ON cs.skill_id = r.skill_id
    WHERE cs.candidate_id = c.candidate_id
      AND r.is_required = TRUE
      AND cs.is_verified = TRUE
)
```

On the sample data, Bình and Hà still get selected because they have SQL/Java. To require **all** skills, use `NOT EXISTS (missing requirement)`.

### Mistake 2: Forgetting Either Correlation Key

Omitting `cs.candidate_id = c.candidate_id` checks whether **anyone in the company** knows each skill. Omitting `cs.skill_id = r.skill_id` checks whether the candidate knows **any skill at all**, not the specific required skill.

### Mistake 3: Failing to Filter the Required Set Properly

```sql
-- Risk of bug: requires EVERY skill, including optional Docker.
FROM lesson199_skills AS r
WHERE NOT EXISTS (...)
```

Add:

```sql
WHERE r.is_required = TRUE
  AND NOT EXISTS (...)
```

Or filter through the role/program requirements table.

### Mistake 4: Counting Unverified Rows as Valid

If you omit `cs.is_verified = TRUE`, Hà appears to have Git simply because a Git row exists, even though it is unverified. **Validity predicates** belong inside the innermost evidence query alongside the two correlation keys.

### Mistake 5: Thinking an Empty Required Set Rejects Everyone

Under universal logic, **an empty required set makes every candidate in the outer table pass**. If business rules forbid that, enforce that the required set has at least one row.

### Mistake 6: Comparing Counts Without Checking Exact Elements

Having any three skills does not mean having SQL, Java, and Git. When using `COUNT`, count only skills **in the required set** and use `DISTINCT` if multiple records per skill can exist.

### Mistake 7: Using NOT IN Without Checking for NULL

`NOT IN` can yield UNKNOWN when the reference set contains `NULL`. Use `NOT EXISTS` with correlation predicates to express missing records, while still ensuring keys and comparisons make semantic sense.

### Mistake 8: Trying to Use `<>` to Prove Absence

Having a skill **different from** Git does not prove **not having Git**. Check that **no row exists with `skill_id = Git`**.

### Mistake 9: Confusing "Has All" with "Has Exactly the Set"

An has all three required skills **plus Docker**, so An still passes "has all." Exclude An only if the rule asks for **exact set equality** using an extra negation check.

### Mistake 10: Dropping Data-Less Candidates via INNER JOIN Before Checking ALL

Starting from an `INNER JOIN` between candidates and skills drops candidates without skills (like Dũng) up front. On a **non-empty** required set Dũng fails anyway—yet on an **empty** required set, dropping Dũng upfront violates universal logic because Dũng ought to pass by vacuous truth.

Always start from the **full outer entity set under evaluation**, then filter via quantifiers rather than narrowing the candidate pool prematurely with another JOIN.

### Mistake 11: Assuming Outer SELECT DISTINCT Fixes Bad Logic

`SELECT DISTINCT` only deduplicates output rows. It **cannot fix** missing correlation predicates, wrong requirement sets, unverified records, or confusing "at least one" with "all."

## 22. Practice Exercises with Solutions

Exercises 1–8 use the three `lesson199_...` tables from Section 3. Others use standalone CTEs or hypothetical schemas as noted.

### Exercise 1. Predicting the Result of Double NOT EXISTS

Run:

```sql
SELECT c.candidate_id, c.full_name
FROM lesson199_candidates AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM lesson199_skills AS r
    WHERE r.is_required = TRUE
      AND NOT EXISTS (
          SELECT 1
          FROM lesson199_candidate_skills AS cs
          WHERE cs.candidate_id = c.candidate_id
            AND cs.skill_id = r.skill_id
            AND cs.is_verified = TRUE
      )
)
ORDER BY c.candidate_id;
```

**Answer:** **An, Chi, Lan**. Those three have SQL, Java, and Git all verified.

### Exercise 2. Candidates with at Least One Required Skill

```sql
SELECT
    c.candidate_id,
    c.full_name
FROM lesson199_candidates AS c
WHERE EXISTS (
    SELECT 1
    FROM lesson199_skills AS r
    JOIN lesson199_candidate_skills AS cs
        ON cs.skill_id = r.skill_id
    WHERE cs.candidate_id = c.candidate_id
      AND r.is_required = TRUE
      AND cs.is_verified = TRUE
)
ORDER BY c.candidate_id;
```

**Answer:** **An, Bình, Chi, Hà, Lan**; Dũng has no skills and is excluded.

Compare with Exercise 1: **having one** is weaker than **having all**.

### Exercise 3. Candidates with Zero Verified Required Skills

```sql
SELECT
    c.candidate_id,
    c.full_name
FROM lesson199_candidates AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM lesson199_skills AS r
    JOIN lesson199_candidate_skills AS cs
        ON cs.skill_id = r.skill_id
    WHERE cs.candidate_id = c.candidate_id
      AND r.is_required = TRUE
      AND cs.is_verified = TRUE
)
ORDER BY c.candidate_id;
```

**Answer:** **Dũng**.

This query **differs** from Exercise 1: it asks for **zero verified required skills**, not **all required skills**.

### Exercise 4. Listing Missing Candidate–Skill Pairs

```sql
SELECT
    c.full_name,
    r.skill_name AS missing_skill
FROM lesson199_candidates AS c
CROSS JOIN lesson199_skills AS r
WHERE r.is_required = TRUE
  AND NOT EXISTS (
      SELECT 1
      FROM lesson199_candidate_skills AS cs
      WHERE cs.candidate_id = c.candidate_id
        AND cs.skill_id = r.skill_id
        AND cs.is_verified = TRUE
  )
ORDER BY c.candidate_id, r.skill_id;
```

**Answer:** **Bình–Git**, **Dũng–SQL**, **Dũng–Java**, **Dũng–Git**, **Hà–Git**. Returns 5 missing pairs.

### Exercise 5. Who Qualifies If Only SQL and Java Are Required?

Without modifying `is_required` in the table, define the required subset in a CTE:

```sql
WITH required_skills AS (
    SELECT skill_id
    FROM lesson199_skills
    WHERE skill_id IN (10, 20)
)
SELECT
    c.candidate_id,
    c.full_name
FROM lesson199_candidates AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM required_skills AS r
    WHERE NOT EXISTS (
        SELECT 1
        FROM lesson199_candidate_skills AS cs
        WHERE cs.candidate_id = c.candidate_id
          AND cs.skill_id = r.skill_id
          AND cs.is_verified = TRUE
    )
)
ORDER BY c.candidate_id;
```

**Answer:** **An, Bình, Chi, Hà, Lan**. Dũng still fails. Hà lacks verified Git, yet Git **is not in this exercise's required set**.

### Exercise 6. How Many Qualify with an Empty Required Set?

```sql
WITH required_skills AS (
    SELECT skill_id
    FROM lesson199_skills
    WHERE is_required = TRUE
      AND 1 = 0
)
SELECT COUNT(*) AS qualified_candidates
FROM lesson199_candidates AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM required_skills AS r
    WHERE NOT EXISTS (
        SELECT 1
        FROM lesson199_candidate_skills AS cs
        WHERE cs.candidate_id = c.candidate_id
          AND cs.skill_id = r.skill_id
          AND cs.is_verified = TRUE
    )
);
```

**Answer:** **6**. No required skill is missing, so every candidate passes via empty-set logic. If business rules require a non-empty requirement list, add `EXISTS (SELECT 1 FROM required_skills)`.

### Exercise 7. Finding Candidates with "Strictly and Only" the Verified Required Skills

**Task:** must have SQL, Java, Git and **no verified skills outside the required set**.

One solution combines two `NOT EXISTS` checks:

```sql
SELECT c.candidate_id, c.full_name
FROM lesson199_candidates AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM lesson199_skills AS r
    WHERE r.is_required = TRUE
      AND NOT EXISTS (
          SELECT 1
          FROM lesson199_candidate_skills AS cs
          WHERE cs.candidate_id = c.candidate_id
            AND cs.skill_id = r.skill_id
            AND cs.is_verified = TRUE
      )
)
AND NOT EXISTS (
    SELECT 1
    FROM lesson199_candidate_skills AS cs
    WHERE cs.candidate_id = c.candidate_id
      AND cs.is_verified = TRUE
      AND NOT EXISTS (
          SELECT 1
          FROM lesson199_skills AS r
          WHERE r.skill_id = cs.skill_id
            AND r.is_required = TRUE
      )
)
ORDER BY c.candidate_id;
```

**Answer:** **Chi, Lan**. An is excluded because Docker is verified yet not required. Lan has an unverified Docker row, which does not count as a valid extra skill.

### Exercise 8. Spotting a Missing Correlation Bug

What is wrong with this query?

```sql
SELECT c.candidate_id, c.full_name
FROM lesson199_candidates AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM lesson199_skills AS r
    WHERE r.is_required = TRUE
      AND NOT EXISTS (
          SELECT 1
          FROM lesson199_candidate_skills AS cs
          WHERE cs.skill_id = r.skill_id
            AND cs.is_verified = TRUE
      )
);
```

**Answer:** missing `cs.candidate_id = c.candidate_id`. Because the inner query only checks whether **someone** has each skill, it accepts candidates with zero skills. Fix: add the candidate correlation condition to the innermost query.

### Exercise 9. Customers Whose Every Order Has Line Items

Assume `customers`, `orders`, and `order_items` from Section 17. Write a query selecting customers **who have at least one order, and every one of their orders has at least one line item**.

```sql
SELECT c.customer_id
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
)
AND NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND NOT EXISTS (
          SELECT 1
          FROM order_items AS i
          WHERE i.order_id = o.order_id
      )
);
```

**Explanation:** the first `EXISTS` filters out customers without orders; double `NOT EXISTS` ensures no order lacks line items. Together they handle the empty-order-set edge case cleanly.

### Exercise 10. Comparing NOT EXISTS and HAVING

**Task:** explain when the expression below can go wrong:

```sql
HAVING COUNT(cs.skill_id) = (
    SELECT COUNT(*)
    FROM lesson199_skills
    WHERE is_required = TRUE
)
```

**Answer:** it can fail if:

- `COUNT(cs.skill_id)` counts **optional** skills too.
- A skill has multiple verification rows, making row count exceed distinct skills met.
- `COUNT(*)` on the required set double-counts items due to a `JOIN`.
- `is_verified = TRUE` is not checked per business rules.
- A `JOIN` multiplies rows.

To use counting safely, restrict to **verified required skills only**, use `COUNT(DISTINCT cs.skill_id)`, and compare against a deduplicated required-set count as shown in Section 13.

### Exercise 11. NOT IN with NULL

```sql
SELECT 1 AS result_value
WHERE 30 NOT IN (10, 20, NULL);
```

**Answer:** in PostgreSQL, this returns zero rows because the condition evaluates to `UNKNOWN`. That is a key reason to be cautious before replacing missing-relationship queries with `NOT IN` without controlling `NULL`.

### Exercise 12. Extending Requirements by Role

Assume tables:

```text
candidates(candidate_id, role_id, full_name)
role_requirements(role_id, skill_id)
candidate_skills(candidate_id, skill_id, verified)
```

Write a query finding candidates who satisfy every skill of **the specific role they applied for**.

```sql
SELECT c.candidate_id, c.full_name
FROM candidates AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM role_requirements AS r
    WHERE r.role_id = c.role_id
      AND NOT EXISTS (
          SELECT 1
          FROM candidate_skills AS cs
          WHERE cs.candidate_id = c.candidate_id
            AND cs.skill_id = r.skill_id
            AND cs.verified = TRUE
      )
);
```

**Explanation:** `r.role_id = c.role_id` scopes requirements to the candidate's role; `cs.candidate_id = c.candidate_id` scopes evidence to that candidate; `cs.skill_id = r.skill_id` checks each required skill.

## 23. Cheat Sheet

| Question | Technique and meaning |
|---|---|
| Has at least one matching relation? | `EXISTS (matching_rows)` |
| Has zero matching relations? | `NOT EXISTS (matching_rows)` |
| Satisfies **all** requirements? | `NOT EXISTS (required r WHERE NOT EXISTS (matching evidence for r))` |
| Why two NOTs? | Inner NOT identifies **a missing requirement**; outer NOT ensures **no missing requirement exists** |
| Empty requirement set? | Every outer entity passes by **vacuous truth**, unless guarded |
| Require a non-empty requirement set? | Add `EXISTS (SELECT 1 FROM required)` |
| "Has all" vs. "has exact set"? | "Has all" allows extra items; "exact set" adds **no extra verified items outside set** |
| Duplicate verification records? | `EXISTS` needs only one row; `COUNT` usually requires `DISTINCT` |
| Comparing via `HAVING`? | Count **distinct required items met**, not arbitrary rows |
| Just checking all existing child rows pass? | Usually a single `NOT EXISTS` for any **non-passing** child row suffices |
| Buggy query returns too many entities? | Check both **entity** and **requirement** correlation predicates |
| Need performance? | Scope the required set properly, index composite keys, and inspect `EXPLAIN` |

**Mental reading sentence to remember:**

> "Select entity `c` when **there does not exist any requirement `r` for which there does not exist a valid record proving `c` satisfied `r`**."

Once that sentence clicks, you have mastered the essence of **nested `NOT EXISTS`**: turning "**every item is satisfied**" into "**no counterexample exists**." That exact reasoning applies to skills, courses, products, orders, tasks, and countless other relationships in SQL.
