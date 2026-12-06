# Creating Subqueries and Correlated Subqueries

When querying data with the **JPA Criteria API**, not every requirement is cleanly expressed using a `JOIN` and a few simple comparisons. Many business rules take forms like:

- Find members who **have at least one open task**.
- Find members who **have no overdue open tasks**.
- Find members whose **skill score exceeds the average of their own team**.
- Find teams with **at least two active members**.
- Find teams where **some member has a high-priority task**.

These conditions often call for a query nested inside another query: a **subquery**. When a subquery references data from the candidate row currently evaluated in the outer query, it becomes a **correlated subquery**.

In Criteria API, the core types are `Subquery<T>` and `CriteriaBuilder`, especially `subquery(...)`, `exists(...)`, `not(...)`, `correlate(...)`, `count(...)`, `avg(...)`, and comparison operators.

This lesson belongs to the **Criteria API** chapter of *Data Persistence Relational Access ORM JPA*. It progresses from fundamental syntax to a runnable Java SE Jakarta Persistence example, root/join correlation techniques, `EXISTS` vs `IN`, aggregate conditions, `NULL` pitfalls, performance, and pagination.

## 1. What is a subquery?

A **subquery** is a query nested inside another query. A subquery can serve as:

1. **An existence condition** in `WHERE EXISTS (...)`.
2. **A negated existence condition** in `WHERE NOT EXISTS (...)`.
3. **A value set source** for `IN (SELECT ...)`.
4. **A scalar expression** in comparisons when the subquery returns one value, such as `score > (SELECT AVG(...))`.
5. Part of a **`HAVING`** condition when grouped queries require extra checks.

JPQL example:

```jpql
SELECT m
FROM Member m
WHERE EXISTS (
    SELECT t.id
    FROM WorkTask t
    WHERE t.assignee = m
      AND t.status = :openStatus
)
ORDER BY m.name, m.id
```

Read it as:

> For each `Member m`, check whether there exists a `WorkTask t` assigned to **this exact `m`** with status `OPEN`.

The part:

```jpql
t.assignee = m
```

is the **correlation condition**: alias `m` belongs to the outer query, yet is referenced inside the inner query. Because the subquery result can vary per `m`, this is a correlated subquery.

### Mental model diagram

```mermaid
flowchart TD
    Q["Outer query: SELECT Member m"] --> R["Evaluate candidate Members"]
    R --> S["Subquery: look up WorkTask t"]
    S --> C{"t.assignee = m and t.status = OPEN?"}
    C -->|"At least one t"| Y["EXISTS = true: keep m"]
    C -->|"No matching t"| N["EXISTS = false: discard m"]
```

The diagram uses "evaluate candidate Members" to explain semantics, **not to claim the database literally runs the subquery once per row**. SQL optimizers often rewrite correlated subqueries into semi-joins, anti-joins, or other plans.

## 2. How do regular and correlated subqueries differ?

Compare two questions:

**A. Who has a skill score higher than the company-wide average?**

```jpql
SELECT m
FROM Member m
WHERE m.skillScore > (
    SELECT AVG(x.skillScore)
    FROM Member x
)
```

The subquery references only its own `x`. It **does not depend** on outer `m`. This is an **uncorrelated subquery**.

**B. Who has a skill score higher than their own team's average?**

```jpql
SELECT m
FROM Member m
WHERE m.skillScore > (
    SELECT AVG(x.skillScore)
    FROM Member x
    WHERE x.team = m.team
)
```

This time the subquery references `m.team`. The average varies per member's team: this is a **correlated subquery**.

| Characteristic | Uncorrelated subquery | Correlated subquery |
|---|---|---|
| References outer query alias attributes? | No | Yes |
| Logical subquery result depends on outer row? | No | May depend |
| Example | Company-wide average score | Average score of the candidate member's team |
| Typical uses | `IN`, comparisons, uncorrelated `EXISTS` when genuinely needed | `EXISTS`, `NOT EXISTS`, per-group scalar subquery |
| Criteria construction | `cq.subquery(...)` with its own root | `cq.subquery(...)` referencing outer root or `subquery.correlate(...)` |

**Caution:** merely creating a `Subquery` does not make it correlated. Correlation must be established via an expression referencing an outer node or via `correlate`.

## 3. Essential types and methods

Criteria API lives in the `jakarta.persistence.criteria` namespace.

| API | Purpose |
|---|---|
| `CriteriaBuilder` | Creates predicates, comparisons, aggregates, and queries |
| `CriteriaQuery<T>` | Outer query with result type `T` |
| `Root<X>` | Entity root within a query |
| `Subquery<T>` | Subquery, also acting as a typed expression `T` |
| `CriteriaQuery.subquery(Class<T>)` | Creates a subquery belonging to the outer query |
| `Subquery.select(Expression<T>)` | Specifies the subquery's result expression |
| `Subquery.from(EntityClass.class)` | Adds a separate root to the subquery |
| `CriteriaBuilder.exists(Subquery<?>)` | Predicate evaluating true when subquery returns rows |
| `CriteriaBuilder.not(predicate)` | Negates a predicate, often paired with `EXISTS` |
| `Subquery.correlate(rootOrJoin)` | Creates a correlated root/join from a parent query's root/join |
| `CriteriaBuilder.count(expression)` | Counts rows/values per `COUNT` semantics |
| `CriteriaBuilder.avg(expression)` | Computes average of numeric expression |
| `Expression.in(subquery)` | Checks membership of an expression in subquery results |

Minimal example:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<Member> cq =
    cb.createQuery(Member.class);

Root<Member> member = cq.from(Member.class);

Subquery<Long> sq = cq.subquery(Long.class);
Root<WorkTask> task = sq.from(WorkTask.class);

sq.select(task.get("id"))
  .where(cb.equal(task.get("assignee"), member));

cq.select(member)
  .where(cb.exists(sq));
```

This snippet builds the query object tree; SQL executes only when calling `em.createQuery(cq).getResultList()` or an equivalent execution method.

### Why is the subquery typed as Long?

Because `sq.select(task.get("id"))` selects `id` of type `Long`. Inside `EXISTS`, the projected value is never returned to the outer query, yet the subquery still requires a **valid SELECT expression**.

Never pick `String` randomly for `Subquery<String>` and select a `Long`. Criteria's generics help prevent such mismatches.

## 4. Practice domain model: Team, Member, and WorkTask

We use a task-management application:

- `Team`: a team.
- `Member`: an employee belonging to one team, with `skillScore` and `active`.
- `WorkTask`: a task assigned to one member, with `status`, `priority`, and `dueDate`.

```mermaid
erDiagram
    TEAM ||--o{ MEMBER : "has members"
    MEMBER ||--o{ WORK_TASK : "assigned to"
    TEAM {
        bigint id PK
        varchar name UK
    }
    MEMBER {
        bigint id PK
        bigint team_id FK
        varchar name
        integer skill_score
        boolean active
    }
    WORK_TASK {
        bigint id PK
        bigint assignee_id FK
        varchar title
        varchar status
        integer priority
        date due_date
    }
```

Expected sample dataset:

| Team | Member | Skill score | Active | Tasks |
|---|---|---:|---|---|
| Backend | An | 90 | Yes | 1 overdue OPEN, 1 DONE |
| Backend | Bình | 70 | Yes | 1 DONE |
| Backend | Chi | 80 | No | 1 non-overdue OPEN |
| Frontend | Dung | 85 | Yes | 1 non-overdue OPEN |
| Frontend | Em | 95 | Yes | No tasks |
| Infrastructure | Giang | 50 | Yes | No tasks |

The reference date is fixed at **2026-11-15** so examples stay reproducible.

From this dataset we predict:

- Has an `OPEN` task: **An, Chi, Dung**.
- No overdue `OPEN` tasks: **Bình, Chi, Dung, Em, Giang**.
- Score above team average: **An, Em**.
- Team with >= 2 active members: **Backend, Frontend**.
- Team with >= 1 `OPEN` task: **Backend, Frontend**.

Every list-returning query in these examples adds an explicit `ORDER BY`; without `ORDER BY`, databases make no ordering guarantees.

## 5. Building EXISTS with an independent root in Subquery

Find members having at least one `OPEN` task:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<Member> cq =
    cb.createQuery(Member.class);

Root<Member> member = cq.from(Member.class);

Subquery<Long> sq = cq.subquery(Long.class);
Root<WorkTask> task = sq.from(WorkTask.class);

sq.select(task.get("id"))
  .where(
      cb.equal(task.get("assignee"), member),
      cb.equal(task.get("status"), TaskStatus.OPEN)
  );

cq.select(member)
  .where(cb.exists(sq))
  .orderBy(
      cb.asc(member.get("name")),
      cb.asc(member.get("id"))
  );

List<Member> result = em.createQuery(cq).getResultList();
```

This is a **correlated subquery referencing the outer root**. `task` is the subquery's own root; `member` belongs to the outer query and is referenced inside `cb.equal(task.get("assignee"), member)`.

Equivalent JPQL:

```jpql
SELECT m
FROM Member m
WHERE EXISTS (
    SELECT t.id
    FROM WorkTask t
    WHERE t.assignee = m
      AND t.status = :status
)
ORDER BY m.name, m.id
```

Result: **An, Chi, Dung**.

### No outer-query JOIN needed

This query selects `Member`, not `WorkTask`. Hence there is no need to `JOIN m.tasks` in the outer query and apply `DISTINCT` to deduplicate members with multiple tasks.

If task details are also needed, a `JOIN` with a DTO may fit better.

### Missing correlation flips query meaning

Wrong logic:

```java
sq.select(task.get("id"))
  .where(cb.equal(task.get("status"), TaskStatus.OPEN));
// Never links task to outer member!
```

If even one `OPEN` task exists anywhere in the database, `EXISTS(sq)` evaluates true for **every Member**, including those with zero tasks. To test tasks belonging to each member, add `task.assignee = member`.

## 6. NOT EXISTS: no violating tasks

To find members **with no overdue `OPEN` tasks**:

```java
LocalDate today = LocalDate.of(2026, 11, 15);

CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Member> cq = cb.createQuery(Member.class);
Root<Member> member = cq.from(Member.class);

Subquery<Long> sq = cq.subquery(Long.class);
Root<WorkTask> task = sq.from(WorkTask.class);

sq.select(task.get("id"))
  .where(
      cb.equal(task.get("assignee"), member),
      cb.equal(task.get("status"), TaskStatus.OPEN),
      cb.lessThan(task.<LocalDate>get("dueDate"), today)
  );

cq.select(member)
  .where(cb.not(cb.exists(sq)))
  .orderBy(
      cb.asc(member.get("name")),
      cb.asc(member.get("id"))
  );

List<Member> result = em.createQuery(cq).getResultList();
```

Result: **Bình, Chi, Dung, Em, Giang**.

`cb.not(cb.exists(sq))` expresses `NOT EXISTS (...)`.

### Do not confuse "no overdue tasks" with "has on-time tasks"

Two distinct requirements:

1. **Has zero overdue `OPEN` tasks**: members with zero tasks satisfy this too.
2. **Has at least one `OPEN` task AND no overdue `OPEN` tasks**: members with zero tasks do not satisfy this.

To express the second requirement, use **two subqueries**:

```java
Subquery<Long> hasOpen = cq.subquery(Long.class);
Root<WorkTask> openTask = hasOpen.from(WorkTask.class);

hasOpen.select(openTask.get("id"))
    .where(
        cb.equal(openTask.get("assignee"), member),
        cb.equal(openTask.get("status"), TaskStatus.OPEN)
    );

Subquery<Long> hasOverdue = cq.subquery(Long.class);
Root<WorkTask> overdueTask = hasOverdue.from(WorkTask.class);

hasOverdue.select(overdueTask.get("id"))
    .where(
        cb.equal(overdueTask.get("assignee"), member),
        cb.equal(overdueTask.get("status"), TaskStatus.OPEN),
        cb.lessThan(overdueTask.<LocalDate>get("dueDate"), today)
    );

cq.where(
    cb.exists(hasOpen),
    cb.not(cb.exists(hasOverdue))
);
```

On the sample data, this returns **Chi and Dung**. Members lacking `OPEN` tasks drop out; An drops out due to having an overdue `OPEN` task.

This is a common pattern for **"exists at least one element and none violate rule X"**. Dropping the first `EXISTS` lets empty sets satisfy `NOT EXISTS`.

## 7. Building correlated subqueries with Subquery.correlate(Root)

Criteria API offers two common ways to tie a subquery to the outer query:

**Approach A — reference the outer root inside WHERE:**

```java
Root<Member> member = cq.from(Member.class);
Subquery<Long> sq = cq.subquery(Long.class);
Root<WorkTask> task = sq.from(WorkTask.class);

sq.select(task.get("id"))
  .where(cb.equal(task.get("assignee"), member));
```

**Approach B — correlate the outer root directly:**

```java
Root<Member> member = cq.from(Member.class);

Subquery<Long> sq = cq.subquery(Long.class);

Root<Member> correlatedMember = sq.correlate(member);

Join<Member, WorkTask> task =
    correlatedMember.join("tasks");

sq.select(task.get("id"))
  .where(cb.equal(task.get("status"), TaskStatus.OPEN));

cq.where(cb.exists(sq));
```

In Approach B, `sq.correlate(member)` creates a **correlated root** bound to the outer `member`. The subquery then joins across `tasks` from that correlated root.

Equivalent in JPQL intent:

```jpql
SELECT m
FROM Member m
WHERE EXISTS (
    SELECT t.id
    FROM m.tasks t
    WHERE t.status = :status
)
```

This illustrates the logical relationship; whether JPQL permits referencing an outer identification variable directly as a collection root in `FROM` depends on spec/provider syntax. A clearer and typically more portable JPQL form is `FROM WorkTask t WHERE t.assignee = m`, as in section 5.

### correlate is not JOIN FETCH

`correlate` never loads associations into the JVM and is not `JOIN FETCH`. It builds a **logical link between child and parent query** for database evaluation.

When only checking `EXISTS`, `member.tasks` need not be loaded into the persistence context; the provider translates Criteria into SQL existence checks.

### Never treat a correlated root as an independent root

A root from `sq.correlate(member)` is anchored to parent `member`. It does not scan all `Member`s independently like `sq.from(Member.class)`.

Keep both intents distinct:

- Need an independent `Member` scan for company-wide `AVG` → `sq.from(Member.class)`.
- Need to navigate from the **current candidate `Member`** to tasks → `sq.correlate(member)` then join.

## 8. Correlating a Join when the outer query already has a JOIN

`Subquery` also provides `correlate` overloads for `Join` and collection join types.

Suppose the outer query already joins `Team` → `Member`:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Team> cq = cb.createQuery(Team.class);

Root<Team> team = cq.from(Team.class);
Join<Team, Member> member = team.join("members");

Subquery<Long> sq = cq.subquery(Long.class);

// Correlate from the existing outer Join.
Join<Team, Member> correlatedMember =
    sq.correlate(member);

Join<Member, WorkTask> task =
    correlatedMember.join("tasks");

sq.select(task.get("id"))
  .where(
      cb.equal(task.get("status"), TaskStatus.OPEN),
      cb.ge(task.<Integer>get("priority"), 7)
  );

cq.select(team)
  .distinct(true)
  .where(cb.exists(sq))
  .orderBy(cb.asc(team.get("name")));
```

This finds teams having at least one member with an `OPEN` task of priority >= 7. Sample data returns **Backend** (An) and **Frontend** (Dung).

Because the outer query joins `team.members`, it can emit **multiple rows per Team**. `distinct(true)` states the intent to return each `Team` once.

### When should you avoid correlating a Join?

If the outer query **needs only `Team`** and never uses `Member` in outer select, filter, or order clauses, joining `Team` → `Member` early just to correlate it is redundant. Correlating the `Team` root directly inside the subquery and joining downward is simpler.

`correlate(Join)` shines when the outer query **genuinely needs that join already** and the subquery must bind to that exact logical alias. Never add pointless outer joins merely to exercise the API.

## 9. Multi-level correlation across relationships

To find teams with at least one `OPEN` task, correlate the `Team` root:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Team> cq = cb.createQuery(Team.class);

Root<Team> team = cq.from(Team.class);

Subquery<Long> sq = cq.subquery(Long.class);
Root<Team> correlatedTeam = sq.correlate(team);

Join<Team, Member> member =
    correlatedTeam.join("members");

Join<Member, WorkTask> task =
    member.join("tasks");

sq.select(task.get("id"))
  .where(cb.equal(task.get("status"), TaskStatus.OPEN));

cq.select(team)
  .where(cb.exists(sq))
  .orderBy(cb.asc(team.get("name")));
```

Correlation diagram:

```mermaid
flowchart LR
    OUT["Outer query: Team team"] --> COR["Subquery.correlate(team)"]
    COR --> M["JOIN members"]
    M --> T["JOIN tasks"]
    T --> P["status = OPEN?"]
    P --> E["EXISTS"]
```

Unlike collection `JOIN FETCH`, this checks existence only; it does not load `Member` and `WorkTask` instances into the entity graph.

When returning only teams having matching tasks, this avoids duplicating outer root rows compared to joining two collections in the outer query with `SELECT DISTINCT team`, though exact SQL plans should still be verified.

## 10. Uncorrelated subquery: comparing against system-wide average

Suppose we want members whose `skillScore` beats the **overall average across all members**.

JPQL:

```jpql
SELECT m
FROM Member m
WHERE m.skillScore > (
    SELECT AVG(x.skillScore)
    FROM Member x
)
ORDER BY m.name
```

Criteria:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Member> cq = cb.createQuery(Member.class);
Root<Member> member = cq.from(Member.class);

Subquery<Double> average = cq.subquery(Double.class);
Root<Member> anyMember = average.from(Member.class);

average.select(
    cb.avg(anyMember.<Integer>get("skillScore"))
);

cq.select(member)
  .where(cb.gt(member.<Integer>get("skillScore"), average))
  .orderBy(
      cb.asc(member.get("name")),
      cb.asc(member.get("id"))
  );
```

Because the subquery **does not reference outer `member`**, `AVG` spans the whole company.

On our dataset, total points are `90 + 70 + 80 + 85 + 95 + 50 = 470` across 6 members, averaging roughly **78.33**. Result: **An, Chi, Dung, Em**.

### Why use Subquery<Double>?

In Criteria API, `CriteriaBuilder.avg(...)` returns an expression of type `Double`. Even when `skillScore` is `Integer`, the average can be fractional. Typing the subquery as `Double` avoids truncating `AVG` to `Long` or `Integer`.

In monetary problems, never blindly rely on `Double` for financial settlement amounts. Here `skillScore` is a simple illustrative score; financial contexts require explicit precision and rounding rules.

## 11. Correlated subquery: comparing against own Team average

New requirement:

> Find members whose skill score exceeds **their own team's average score**.

JPQL:

```jpql
SELECT m
FROM Member m
WHERE m.skillScore > (
    SELECT AVG(peer.skillScore)
    FROM Member peer
    WHERE peer.team = m.team
)
ORDER BY m.name
```

Criteria:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Member> cq = cb.createQuery(Member.class);
Root<Member> member = cq.from(Member.class);

Subquery<Double> teamAverage = cq.subquery(Double.class);
Root<Member> peer = teamAverage.from(Member.class);

teamAverage.select(
    cb.avg(peer.<Integer>get("skillScore"))
);

teamAverage.where(
    cb.equal(peer.get("team"), member.get("team"))
);

cq.select(member)
  .where(
      cb.gt(member.<Integer>get("skillScore"), teamAverage)
  )
  .orderBy(
      cb.asc(member.get("name")),
      cb.asc(member.get("id"))
  );
```

Results:

| Team | Member scores | Average | Above average |
|---|---|---:|---|
| Backend | An 90, Bình 70, Chi 80 | 80 | **An** |
| Frontend | Dung 85, Em 95 | 90 | **Em** |
| Infrastructure | Giang 50 | 50 | None |

Overall result: **An, Em**.

### The correlation condition defines the problem

If you forget:

```java
teamAverage.where(
    cb.equal(peer.get("team"), member.get("team"))
);
```

the query silently reverts to **company-wide average**, pulling Chi and Dung into the result — a logical bug even though the query runs cleanly.

### Watch out for NULLs

If `skillScore` were nullable, SQL `AVG` skips `NULL` values. When a team has no non-null scores, `AVG` returns `NULL`; `score > NULL` evaluates to `UNKNOWN`, dropping those members.

This lesson keeps `skillScore NOT NULL` to avoid ambiguity. In production schemas, decide whether missing scores should be ignored, defaulted, or cause the group to drop.

## 12. Subqueries with COUNT and quantity thresholds

Find teams with **at least two active members**. This counts **members belonging to the candidate team**.

JPQL:

```jpql
SELECT t
FROM Team t
WHERE (
    SELECT COUNT(m)
    FROM Member m
    WHERE m.team = t
      AND m.active = true
) >= 2
ORDER BY t.name
```

Criteria with correlated root:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Team> cq = cb.createQuery(Team.class);
Root<Team> team = cq.from(Team.class);

Subquery<Long> activeCount = cq.subquery(Long.class);

Root<Team> sameTeam = activeCount.correlate(team);
Join<Team, Member> member = sameTeam.join("members");

activeCount.select(cb.count(member))
    .where(cb.isTrue(member.<Boolean>get("active")));

cq.select(team)
  .where(cb.ge(activeCount, 2L))
  .orderBy(
      cb.asc(team.get("name")),
      cb.asc(team.get("id"))
  );
```

Result: **Backend, Frontend**.

`cb.count(member)` returns `Long`, so the subquery uses `Subquery<Long>`. `cb.ge(activeCount, 2L)` expresses `COUNT >= 2`.

### Comparison with GROUP BY + HAVING

You could write a grouped query instead:

```jpql
SELECT t
FROM Team t
JOIN t.members m
WHERE m.active = true
GROUP BY t
HAVING COUNT(m) >= 2
ORDER BY t.name
```

Here the active check sits in `WHERE` before grouping, so `COUNT` counts active members only. This works well; subqueries are not always the sole option.

The strength of a correlated subquery is cleanly attaching a count filter onto an outer query that already carries diverse criteria, without converting the entire outer query into `GROUP BY`.

### Does COUNT load Members into the JVM?

No. `cb.count(...)` translates to an SQL aggregate; Java does not instantiate `Member` entities merely to count them. The database still executes the count work, so when checking only for >= 1 member, `EXISTS` expresses intent more directly.

## 13. IN (subquery): filtering by an ID set

`EXISTS` is not the only way to test relationships. You can select IDs from a subquery and check membership with `IN`.

Find members having an `OPEN` `WorkTask`:

```jpql
SELECT m
FROM Member m
WHERE m.id IN (
    SELECT t.assignee.id
    FROM WorkTask t
    WHERE t.status = :openStatus
)
ORDER BY m.name
```

Criteria:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Member> cq = cb.createQuery(Member.class);
Root<Member> member = cq.from(Member.class);

Subquery<Long> assigneeIds = cq.subquery(Long.class);
Root<WorkTask> task = assigneeIds.from(WorkTask.class);

assigneeIds.select(
    task.<Long>get("assignee").get("id")
);

assigneeIds.where(
    cb.equal(task.get("status"), TaskStatus.OPEN)
);

cq.select(member)
  .where(member.get("id").in(assigneeIds))
  .orderBy(
      cb.asc(member.get("name")),
      cb.asc(member.get("id"))
  );
```

Result: **An, Chi, Dung**.

### EXISTS and IN differ in expression style

| Aspect | EXISTS | IN |
|---|---|---|
| Checking for matching related row | Very direct | Works by selecting matching ID |
| Subquery references outer entity? | Usually uses correlated predicate | Often uncorrelated |
| Subquery column count? | Needs any valid subquery, commonly one column | Requires one compatible value type here |
| NULLs in ID set? | Negated existence stays cleaner | `NOT IN` suffers from three-valued logic |
| SQL optimizer | Can turn into semi-join | Can also turn into semi-join |
| Natural fit | "Does a matching element exist?" | "Does key belong to this set of values?" |

Never assume `EXISTS` is unconditionally faster than `IN`; databases frequently optimize both equivalently. Inspect execution plans on real data.

### Warning on NOT IN and NULLs

`m.id NOT IN (subquery)` breaks down as "no link exists" whenever the subquery returns any `NULL` value. For optional relations or legacy schemas, correlated `NOT EXISTS` is far safer to express "no matching `WorkTask` exists".

In our sample schema `WorkTask.assignee` is mandatory (`optional=false`, `NOT NULL` FK), yet understanding `NULL` rules remains vital on other schemas.

## 14. Subqueries with ANY, ALL, and SOME

Alongside `EXISTS` and `IN`, JPQL supports quantified comparisons against subquery results via `ALL` and `ANY`/`SOME`. `CriteriaBuilder` offers matching methods accepting `Subquery<Y>`.

Conceptual example:

> Find members whose `skillScore` exceeds **every other member in the same team**.

JPQL:

```jpql
SELECT m
FROM Member m
WHERE m.skillScore > ALL (
    SELECT peer.skillScore
    FROM Member peer
    WHERE peer.team = m.team
      AND peer.id <> m.id
)
```

Mind **empty-set semantics**: if no peers exist, `> ALL (empty set)` evaluates true under universal quantification. Hence a sole member of a team qualifies.

In Criteria:

```java
Subquery<Integer> peerScores =
    cq.subquery(Integer.class);

Root<Member> peer = peerScores.from(Member.class);

peerScores.select(peer.<Integer>get("skillScore"))
    .where(
        cb.equal(peer.get("team"), member.get("team")),
        cb.notEqual(peer.get("id"), member.get("id"))
    );

cq.where(
    cb.greaterThan(
        member.<Integer>get("skillScore"),
        cb.all(peerScores)
    )
);
```

`ANY` or `SOME` means "satisfies comparison with **at least one** value". `ALL` means "satisfies comparison with **every** value" (watch empty sets and NULLs).

In many cases, `NOT EXISTS` searching for a **counterexample** reads clearer than `ALL`:

```jpql
SELECT m
FROM Member m
WHERE NOT EXISTS (
    SELECT peer.id
    FROM Member peer
    WHERE peer.team = m.team
      AND peer.skillScore >= m.skillScore
      AND peer.id <> m.id
)
```

This finds members strictly outscoring everyone else on their team; behavior differs from `ALL` when NULLs or differing bounds apply. On ties, both co-leaders eliminate each other as counterexamples. If business wants **all tied top scorers**, check "no peer has a strictly higher score" (`peer.skillScore > m.skillScore`) instead of `>=`.

## 15. Multi-level nested subqueries

Find teams having at least one member who has at least one `OPEN` task:

```jpql
SELECT team
FROM Team team
WHERE EXISTS (
    SELECT member.id
    FROM Member member
    WHERE member.team = team
      AND EXISTS (
          SELECT task.id
          FROM WorkTask task
          WHERE task.assignee = member
            AND task.status = :status
      )
)
```

Criteria nesting a subquery inside a subquery:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Team> cq = cb.createQuery(Team.class);
Root<Team> team = cq.from(Team.class);

Subquery<Long> memberSq = cq.subquery(Long.class);
Root<Member> member = memberSq.from(Member.class);

Subquery<Long> taskSq = memberSq.subquery(Long.class);
Root<WorkTask> task = taskSq.from(WorkTask.class);

taskSq.select(task.get("id"))
    .where(
        cb.equal(task.get("assignee"), member),
        cb.equal(task.get("status"), TaskStatus.OPEN)
    );

memberSq.select(member.get("id"))
    .where(
        cb.equal(member.get("team"), team),
        cb.exists(taskSq)
    );

cq.select(team)
  .where(cb.exists(memberSq))
  .orderBy(cb.asc(team.get("name")));
```

Result: **Backend, Frontend**.

Here:

- `memberSq` is a subquery of the `Team` query.
- `taskSq` is a subquery of `memberSq`.
- `taskSq` references `member` from its direct parent query.
- `memberSq` references `team` from the outermost query.

This demonstrates **two levels of correlation**. You could also write it more concisely using one subquery `Team` → `Member` → `WorkTask` via `correlate(team)` and `JOIN`s, as in section 9.

**Principle:** choose the clearest form for business readability. Deeply nested subqueries become hard to read and optimize; skip extra nesting when a `JOIN` inside one subquery suffices.

## 16. API lifecycle: which parent query owns a Subquery?

A `Subquery` is created from its parent query:

```java
CriteriaQuery<Member> outer =
    cb.createQuery(Member.class);

Subquery<Long> sq = outer.subquery(Long.class);
```

The subquery belongs to this parent tree; never build it on query A and drop it into query B expecting the provider to reconcile scopes and aliases.

Key facts:

- `Subquery<T>` shares query-building methods covering `select`/`from`/`where`/`groupBy`/`having`.
- `Subquery.correlate(...)` applies only to roots/joins belonging to an **enclosing parent query**.
- Roots/joins from unrelated queries cannot be referenced across scopes.
- `getParent()` retrieves a subquery's parent query when inspecting tree structure.
- `getCorrelatedJoins()` and `isCorrelated()` help when building dynamic query tools or AST analyzers, though application code rarely needs them directly.

### Never create subqueries with em.createQuery

`em.createQuery(...)` compiles/prepares a complete top-level executable query, not a subquery inside another `CriteriaQuery`. Subqueries are built from `CriteriaQuery.subquery(...)` or `Subquery.subquery(...)` (when nesting deeper).

```java
CriteriaQuery<Member> cq =
    cb.createQuery(Member.class);

Subquery<Long> sq = cq.subquery(Long.class);
```

Execute only after assembling the full outer query:

```java
List<Member> result =
    em.createQuery(cq).getResultList();
```

## 17. Subqueries in HAVING and grouping

A subquery condition can combine with grouping and `HAVING`. For example, listing teams whose active member count exceeds a threshold derived from other data using `GROUP BY`/`HAVING` and an aggregate subquery.

Compact example:

```jpql
SELECT t.name, COUNT(m)
FROM Team t
JOIN t.members m
WHERE m.active = true
GROUP BY t.id, t.name
HAVING COUNT(m) > (
    SELECT AVG(x.skillScore) / 50
    FROM Member x
)
ORDER BY t.name
```

Here the company-wide `AVG` subquery is **uncorrelated**; the snippet illustrates syntactic placement of a scalar subquery in `HAVING`, not a real-world HR rule.

For a practical rule like "teams with at least two active members", `HAVING COUNT(m) >= 2` is cleaner; never invent subqueries needlessly just to showcase API features.

### Rules limiting subquery placement

In portable JPQL/Criteria, place subqueries in **`WHERE` or `HAVING`**. Never assume arbitrary SQL derived tables work in `FROM`:

```sql
-- Native SQL; not guaranteed portable JPQL.
SELECT *
FROM (SELECT ... ) x
```

Certain providers offer extensions allowing subqueries elsewhere, yet those must not be treated as standard across every JPA version.

## 18. Building a runnable Java SE project

We use **Java 17**, **Jakarta Persistence 3.1**, **Hibernate ORM 6.x**, and **H2**. These form a compatible illustrative stack, not a claim of latest release versions.

Directory structure:

```text
criteria-subquery-demo/
├── pom.xml
└── src/
    └── main/
        ├── java/demo/
        │   ├── Team.java
        │   ├── Member.java
        │   ├── TaskStatus.java
        │   ├── WorkTask.java
        │   └── Main.java
        └── resources/
            └── META-INF/
                └── persistence.xml
```

File `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo</groupId>
    <artifactId>criteria-subquery-demo</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>jakarta.persistence</groupId>
            <artifactId>jakarta.persistence-api</artifactId>
            <version>3.1.0</version>
        </dependency>
        <dependency>
            <groupId>org.hibernate.orm</groupId>
            <artifactId>hibernate-core</artifactId>
            <version>6.6.4.Final</version>
        </dependency>
        <dependency>
            <groupId>com.h2database</groupId>
            <artifactId>h2</artifactId>
            <version>2.3.232</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.4.1</version>
                <configuration>
                    <mainClass>demo.Main</mainClass>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
```

File `src/main/resources/META-INF/persistence.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
             xsi:schemaLocation="
               https://jakarta.ee/xml/ns/persistence
               https://jakarta.ee/xml/ns/persistence/persistence_3_1.xsd"
             version="3.1">

    <persistence-unit name="workPU" transaction-type="RESOURCE_LOCAL">
        <provider>org.hibernate.jpa.HibernatePersistenceProvider</provider>

        <class>demo.Team</class>
        <class>demo.Member</class>
        <class>demo.WorkTask</class>
        <exclude-unlisted-classes>true</exclude-unlisted-classes>

        <properties>
            <property name="jakarta.persistence.jdbc.driver"
                      value="org.h2.Driver"/>
            <property name="jakarta.persistence.jdbc.url"
                      value="jdbc:h2:mem:workdb;DB_CLOSE_DELAY=-1"/>
            <property name="jakarta.persistence.jdbc.user"
                      value="sa"/>
            <property name="jakarta.persistence.jdbc.password"
                      value=""/>
            <property name="jakarta.persistence.schema-generation.database.action"
                      value="drop-and-create"/>
        </properties>
    </persistence-unit>
</persistence>
```

**Warning:** `drop-and-create` drops schemas and destroys data. Use it strictly for demos and tests. In production, rely on controlled migrations, indexes, constraints, and safe deployment practices.

## 19. Team entity — parent of Member

File `src/main/java/demo/Team.java`:

```java
package demo;

import jakarta.persistence.CascadeType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.OneToMany;
import jakarta.persistence.Table;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

@Entity
@Table(name = "work_team")
public class Team {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "name", nullable = false, unique = true, length = 120)
    private String name;

    @OneToMany(mappedBy = "team", cascade = CascadeType.PERSIST)
    private List<Member> members = new ArrayList<>();

    protected Team() {
        // JPA constructor.
    }

    public Team(String name) {
        this.name = Objects.requireNonNull(name, "name");
        if (name.isBlank()) {
            throw new IllegalArgumentException("name is blank");
        }
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public List<Member> getMembers() {
        return Collections.unmodifiableList(members);
    }

    public void addMember(Member member) {
        Objects.requireNonNull(member, "member");

        if (member.getTeam() != null
                && member.getTeam() != this) {
            throw new IllegalArgumentException(
                "Member belongs to another team");
        }

        for (Member existing : members) {
            if (existing == member) {
                return;
            }
        }

        members.add(member);
        member.linkToTeam(this);
    }
}
```

Here `Team.members` is the inverse side (`mappedBy`), while `Member.team` is the owning side holding the `team_id` FK. Helper `addMember` keeps both sides in sync.

`cascade = PERSIST` solely simplifies seeding sample `Team` and `Member` graphs. Do not blindly enable `CascadeType.REMOVE` in HR domains where historical records must remain intact.

## 20. Member entity — belongs to Team, has many WorkTasks

File `src/main/java/demo/Member.java`:

```java
package demo;

import jakarta.persistence.CascadeType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.OneToMany;
import jakarta.persistence.Table;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Objects;

@Entity
@Table(name = "work_member")
public class Member {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "name", nullable = false, length = 100)
    private String name;

    @Column(name = "skill_score", nullable = false)
    private Integer skillScore;

    @Column(name = "active", nullable = false)
    private boolean active;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "team_id", nullable = false)
    private Team team;

    @OneToMany(mappedBy = "assignee", cascade = CascadeType.PERSIST)
    private List<WorkTask> tasks = new ArrayList<>();

    protected Member() {
        // JPA constructor.
    }

    public Member(String name, int skillScore, boolean active) {
        this.name = Objects.requireNonNull(name, "name");

        if (name.isBlank()) {
            throw new IllegalArgumentException("name is blank");
        }
        if (skillScore < 0 || skillScore > 100) {
            throw new IllegalArgumentException(
                "skillScore must be between 0 and 100");
        }

        this.skillScore = skillScore;
        this.active = active;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public Integer getSkillScore() {
        return skillScore;
    }

    public boolean isActive() {
        return active;
    }

    public Team getTeam() {
        return team;
    }

    public List<WorkTask> getTasks() {
        return Collections.unmodifiableList(tasks);
    }

    void linkToTeam(Team next) {
        team = next;
    }

    public void addTask(WorkTask task) {
        Objects.requireNonNull(task, "task");

        if (task.getAssignee() != null
                && task.getAssignee() != this) {
            throw new IllegalArgumentException(
                "Task belongs to another member");
        }

        for (WorkTask existing : tasks) {
            if (existing == task) {
                return;
            }
        }

        tasks.add(task);
        task.linkToAssignee(this);
    }
}
```

`Member.tasks` enables examples using `sq.correlate(member).join("tasks")`. It **never needs to be fetched** to evaluate existence predicates; Criteria API generates SQL directly from association metadata.

## 21. WorkTask entity and TaskStatus enum

File `src/main/java/demo/TaskStatus.java`:

```java
package demo;

public enum TaskStatus {
    OPEN,
    DONE,
    BLOCKED
}
```

File `src/main/java/demo/WorkTask.java`:

```java
package demo;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

import java.time.LocalDate;
import java.util.Objects;

@Entity
@Table(name = "work_task")
public class WorkTask {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "title", nullable = false, length = 200)
    private String title;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 20)
    private TaskStatus status;

    @Column(name = "priority", nullable = false)
    private Integer priority;

    @Column(name = "due_date", nullable = false)
    private LocalDate dueDate;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "assignee_id", nullable = false)
    private Member assignee;

    protected WorkTask() {
        // JPA constructor.
    }

    public WorkTask(
            String title,
            TaskStatus status,
            int priority,
            LocalDate dueDate) {

        this.title = Objects.requireNonNull(title, "title");
        this.status = Objects.requireNonNull(status, "status");
        this.dueDate = Objects.requireNonNull(dueDate, "dueDate");

        if (title.isBlank()) {
            throw new IllegalArgumentException("title is blank");
        }
        if (priority < 1 || priority > 10) {
            throw new IllegalArgumentException(
                "priority must be between 1 and 10");
        }

        this.priority = priority;
    }

    public Long getId() {
        return id;
    }

    public Member getAssignee() {
        return assignee;
    }

    public TaskStatus getStatus() {
        return status;
    }

    public LocalDate getDueDate() {
        return dueDate;
    }

    public Integer getPriority() {
        return priority;
    }

    void linkToAssignee(Member next) {
        assignee = next;
    }
}
```

`WorkTask.assignee` holds the `assignee_id` FK. `EnumType.STRING` persists enum names (`OPEN`, `DONE`, `BLOCKED`), making stored values readable while requiring a data migration if constants are ever renamed.

## 22. Main: seeding data and running queries

File `src/main/java/demo/Main.java`:

```java
package demo;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;
import jakarta.persistence.Persistence;
import jakarta.persistence.criteria.CriteriaBuilder;
import jakarta.persistence.criteria.CriteriaQuery;
import jakarta.persistence.criteria.Join;
import jakarta.persistence.criteria.Root;
import jakarta.persistence.criteria.Subquery;

import java.time.LocalDate;
import java.util.List;

public class Main {

    public static void main(String[] args) {
        EntityManagerFactory emf =
            Persistence.createEntityManagerFactory("workPU");

        try {
            seed(emf);

            EntityManager em = emf.createEntityManager();
            try {
                printMembers(
                    "EXISTS OPEN",
                    membersWithOpenTasks(em)
                );

                printMembers(
                    "NOT EXISTS overdue OPEN",
                    membersWithoutOverdueOpenTasks(
                        em, LocalDate.of(2026, 11, 15))
                );

                printMembers(
                    "Above team average",
                    membersAboveTeamAverage(em)
                );

                printTeams(
                    "At least two active members",
                    teamsWithAtLeastTwoActiveMembers(em)
                );

                printTeams(
                    "Teams with OPEN tasks",
                    teamsWithOpenTasks(em)
                );
            } finally {
                em.close();
            }
        } finally {
            emf.close();
        }
    }

    private static void seed(EntityManagerFactory emf) {
        EntityManager em = emf.createEntityManager();

        try {
            EntityTransaction tx = em.getTransaction();

            try {
                tx.begin();

                Team backend = new Team("Backend");
                Team frontend = new Team("Frontend");
                Team infra = new Team("Infrastructure");

                Member an = new Member("An", 90, true);
                an.addTask(new WorkTask(
                    "Fix urgent API", TaskStatus.OPEN, 9,
                    LocalDate.of(2026, 11, 1)));
                an.addTask(new WorkTask(
                    "Review docs", TaskStatus.DONE, 2,
                    LocalDate.of(2026, 10, 20)));

                Member binh = new Member("Bình", 70, true);
                binh.addTask(new WorkTask(
                    "Completed report", TaskStatus.DONE, 4,
                    LocalDate.of(2026, 11, 5)));

                Member chi = new Member("Chi", 80, false);
                chi.addTask(new WorkTask(
                    "Prepare migration", TaskStatus.OPEN, 4,
                    LocalDate.of(2026, 12, 1)));

                Member dung = new Member("Dung", 85, true);
                dung.addTask(new WorkTask(
                    "Build UI", TaskStatus.OPEN, 7,
                    LocalDate.of(2026, 12, 15)));

                Member emMember = new Member("Em", 95, true);
                Member giang = new Member("Giang", 50, true);

                backend.addMember(an);
                backend.addMember(binh);
                backend.addMember(chi);

                frontend.addMember(dung);
                frontend.addMember(emMember);

                infra.addMember(giang);

                // Cascade PERSIST across Team -> Member -> WorkTask.
                em.persist(backend);
                em.persist(frontend);
                em.persist(infra);

                tx.commit();
            } catch (RuntimeException ex) {
                if (tx.isActive()) {
                    tx.rollback();
                }
                throw ex;
            }
        } finally {
            em.close();
        }
    }

    private static List<Member> membersWithOpenTasks(
            EntityManager em) {

        CriteriaBuilder cb = em.getCriteriaBuilder();
        CriteriaQuery<Member> cq =
            cb.createQuery(Member.class);

        Root<Member> member = cq.from(Member.class);

        Subquery<Long> sq = cq.subquery(Long.class);
        Root<WorkTask> task = sq.from(WorkTask.class);

        sq.select(task.get("id"))
          .where(
              cb.equal(task.get("assignee"), member),
              cb.equal(task.get("status"), TaskStatus.OPEN)
          );

        cq.select(member)
          .where(cb.exists(sq))
          .orderBy(
              cb.asc(member.get("name")),
              cb.asc(member.get("id"))
          );

        return em.createQuery(cq).getResultList();
    }

    private static List<Member> membersWithoutOverdueOpenTasks(
            EntityManager em, LocalDate today) {

        CriteriaBuilder cb = em.getCriteriaBuilder();
        CriteriaQuery<Member> cq =
            cb.createQuery(Member.class);

        Root<Member> member = cq.from(Member.class);

        Subquery<Long> sq = cq.subquery(Long.class);
        Root<WorkTask> task = sq.from(WorkTask.class);

        sq.select(task.get("id"))
          .where(
              cb.equal(task.get("assignee"), member),
              cb.equal(task.get("status"), TaskStatus.OPEN),
              cb.lessThan(
                  task.<LocalDate>get("dueDate"), today)
          );

        cq.select(member)
          .where(cb.not(cb.exists(sq)))
          .orderBy(
              cb.asc(member.get("name")),
              cb.asc(member.get("id"))
          );

        return em.createQuery(cq).getResultList();
    }

    private static List<Member> membersAboveTeamAverage(
            EntityManager em) {

        CriteriaBuilder cb = em.getCriteriaBuilder();
        CriteriaQuery<Member> cq =
            cb.createQuery(Member.class);

        Root<Member> member = cq.from(Member.class);

        Subquery<Double> average =
            cq.subquery(Double.class);

        Root<Member> peer = average.from(Member.class);

        average.select(
            cb.avg(peer.<Integer>get("skillScore"))
        );
        average.where(
            cb.equal(peer.get("team"), member.get("team"))
        );

        cq.select(member)
          .where(
              cb.gt(member.<Integer>get("skillScore"), average)
          )
          .orderBy(
              cb.asc(member.get("name")),
              cb.asc(member.get("id"))
          );

        return em.createQuery(cq).getResultList();
    }

    private static List<Team> teamsWithAtLeastTwoActiveMembers(
            EntityManager em) {

        CriteriaBuilder cb = em.getCriteriaBuilder();
        CriteriaQuery<Team> cq =
            cb.createQuery(Team.class);

        Root<Team> team = cq.from(Team.class);

        Subquery<Long> count = cq.subquery(Long.class);
        Root<Team> sameTeam = count.correlate(team);

        Join<Team, Member> member =
            sameTeam.join("members");

        count.select(cb.count(member))
             .where(
                 cb.isTrue(member.<Boolean>get("active"))
             );

        cq.select(team)
          .where(cb.ge(count, 2L))
          .orderBy(
              cb.asc(team.get("name")),
              cb.asc(team.get("id"))
          );

        return em.createQuery(cq).getResultList();
    }

    private static List<Team> teamsWithOpenTasks(
            EntityManager em) {

        CriteriaBuilder cb = em.getCriteriaBuilder();
        CriteriaQuery<Team> cq =
            cb.createQuery(Team.class);

        Root<Team> team = cq.from(Team.class);

        Subquery<Long> sq = cq.subquery(Long.class);
        Root<Team> sameTeam = sq.correlate(team);

        Join<Team, Member> member =
            sameTeam.join("members");

        Join<Member, WorkTask> task =
            member.join("tasks");

        sq.select(task.get("id"))
          .where(
              cb.equal(task.get("status"), TaskStatus.OPEN)
          );

        cq.select(team)
          .where(cb.exists(sq))
          .orderBy(
              cb.asc(team.get("name")),
              cb.asc(team.get("id"))
          );

        return em.createQuery(cq).getResultList();
    }

    private static void printMembers(
            String label, List<Member> members) {

        String names = members.stream()
            .map(Member::getName)
            .reduce((a, b) -> a + ", " + b)
            .orElse("(none)");

        System.out.println(label + " => " + names);
    }

    private static void printTeams(
            String label, List<Team> teams) {

        String names = teams.stream()
            .map(Team::getName)
            .reduce((a, b) -> a + ", " + b)
            .orElse("(none)");

        System.out.println(label + " => " + names);
    }
}
```

Run from the directory containing `pom.xml`:

```bash
mvn compile exec:java
```

Expected logical output (ignoring Hibernate startup logs):

```text
EXISTS OPEN => An, Chi, Dung
NOT EXISTS overdue OPEN => Bình, Chi, Dung, Em, Giang
Above team average => An, Em
At least two active members => Backend, Frontend
Teams with OPEN tasks => Backend, Frontend
```

Outputs are derived from the sample dataset and fixed reference date. Providers and dialects may generate slightly different SQL implementing the same semantics.

## 23. Mapping to equivalent SQL to understand correlated subqueries

Criteria query finding members with an `OPEN` task:

```java
sq.select(task.get("id"))
  .where(
      cb.equal(task.get("assignee"), member),
      cb.equal(task.get("status"), TaskStatus.OPEN)
  );
cq.where(cb.exists(sq));
```

Conceptual SQL:

```sql
SELECT m.*
FROM work_member m
WHERE EXISTS (
    SELECT 1
    FROM work_task t
    WHERE t.assignee_id = m.id
      AND t.status = 'OPEN'
);
```

Query counting active members per team:

```sql
SELECT t.*
FROM work_team t
WHERE (
    SELECT COUNT(*)
    FROM work_member m
    WHERE m.team_id = t.id
      AND m.active = TRUE
) >= 2;
```

Query comparing skill score against team average:

```sql
SELECT m.*
FROM work_member m
WHERE m.skill_score > (
    SELECT AVG(peer.skill_score)
    FROM work_member peer
    WHERE peer.team_id = m.team_id
);
```

This SQL illustrates the **relationship between outer and inner aliases**. It does not prescribe exact Hibernate-generated SQL, parameter counts, alias naming, `AVG` casting, or execution plans.

### SQL optimizers may rewrite subqueries

Databases often rewrite:

```sql
WHERE EXISTS (SELECT 1 FROM work_task ...)
```

into a semi-join, or `NOT EXISTS` into an anti-join. Placing a subquery inside Criteria **does not force the database to execute an N+1 query loop** over the network.

A JPQL/Criteria query with a correlated subquery remains **a single SQL statement**, never automatically spawning one SQL query per returned entity. Never confuse database subquery evaluation cost with ORM N+1 caused by application-triggered lazy loading per entity.

## 24. Comparing correlated EXISTS with JOIN + DISTINCT

Finding members with `OPEN` tasks can also use a join:

```java
CriteriaQuery<Member> cq =
    cb.createQuery(Member.class);

Root<Member> member = cq.from(Member.class);

Join<Member, WorkTask> task =
    member.join("tasks");

cq.select(member)
  .distinct(true)
  .where(
      cb.equal(task.get("status"), TaskStatus.OPEN)
  );
```

If a `Member` has many `OPEN` tasks, joining emits **multiple SQL rows** for that `Member`. `distinct(true)` expresses the intent to return each root once.

The `EXISTS` form:

```java
cq.select(member)
  .where(cb.exists(sq));
```

merely checks existence without multiplying outer query rows.

| Aspect | Correlated EXISTS | JOIN + DISTINCT |
|---|---|---|
| Primary semantics | At least one matching related entity exists | Combines root rows with related rows |
| Multiplies root rows per child? | No in the outer query thanks to `EXISTS` | Yes, often needs `DISTINCT` |
| Convenient when needing root only? | Very convenient | Can introduce redundant joins |
| Convenient when child fields are needed? | Subquery returns no child columns | `JOIN`/DTO projection fits |
| Guaranteed faster? | Cannot claim unconditionally | Cannot claim unconditionally |

When some members have tens of thousands of tasks, correlated `EXISTS` matches "has task or not" cleanly while avoiding outer deduplication. Actual performance still depends on statistics, indexes, and the optimizer.

## 25. NOT EXISTS vs LEFT JOIN IS NULL

"Has no `OPEN` task" can also be expressed via an outer join filtering on the child side. SQL example:

```sql
SELECT m.*
FROM work_member m
LEFT JOIN work_task t
  ON t.assignee_id = m.id
 AND t.status = 'OPEN'
WHERE t.id IS NULL;
```

Mistakenly moving `t.status = 'OPEN'` into `WHERE`:

```sql
SELECT m.*
FROM work_member m
LEFT JOIN work_task t
  ON t.assignee_id = m.id
WHERE t.status = 'OPEN'
  AND t.id IS NULL;
```

creates an impossible predicate or destroys outer-join semantics.

Hence `NOT EXISTS` is generally clearer for "no matching related record exists".

In Criteria, prefer:

```java
cq.where(cb.not(cb.exists(sq)));
```

over assembling `LEFT JOIN`/`ON`/`IS NULL` chains whenever child columns are unneeded.

## 26. Common mistake: multiple FROM roots causing a Cartesian product

A mistake:

```java
CriteriaQuery<Member> cq =
    cb.createQuery(Member.class);

Root<Member> member = cq.from(Member.class);
Root<WorkTask> task = cq.from(WorkTask.class);

cq.select(member)
  .where(
      cb.equal(task.get("status"), TaskStatus.OPEN)
  );
```

Here both `Member` and `WorkTask` sit as roots in **the same outer query**. Without a linking predicate `task.assignee = member`, this builds a cross product and duplicates `Member` across unrelated tasks.

When the goal is simply filtering `Member` by task existence, replace the second root with a **subquery root**:

```java
Subquery<Long> sq = cq.subquery(Long.class);
Root<WorkTask> task = sq.from(WorkTask.class);

sq.select(task.get("id"))
  .where(
      cb.equal(task.get("assignee"), member),
      cb.equal(task.get("status"), TaskStatus.OPEN)
  );

cq.where(cb.exists(sq));
```

**Root scope matters**: `cq.from(...)` adds a root to the outer query, whereas `sq.from(...)` adds a root to the subquery.

## 27. Common mistake: picking the wrong Subquery type

`Subquery<T>` is a typed expression:

```java
Subquery<Long> count = cq.subquery(Long.class);
count.select(cb.count(member));
```

By contrast:

```java
// Mismatched: AVG over Integer produces a Double expression.
Subquery<Long> wrongAverage = cq.subquery(Long.class);
wrongAverage.select(cb.avg(peer.<Integer>get("skillScore")));
```

The second snippet triggers generic/type conflicts. Use:

```java
Subquery<Double> average =
    cq.subquery(Double.class);

average.select(
    cb.avg(peer.<Integer>get("skillScore"))
);
```

When an entity attribute is `BigDecimal`, `LocalDate`, or an enum, match the subquery expression type and comparison operators cleanly rather than casting everything to `Object` or `String` to appease the compiler.

## 28. Common mistake: confusing subquery WHERE with outer query WHERE

If you write:

```java
sq.where(
    cb.equal(task.get("status"), TaskStatus.OPEN)
);

cq.where(
    cb.equal(member.get("active"), true)
);
```

these target two distinct scopes:

- `sq.where(...)` filters rows visible inside the subquery.
- `cq.where(...)` filters roots of the outer query.

To combine outer predicates:

```java
cq.where(
    cb.isTrue(member.<Boolean>get("active")),
    cb.exists(sq)
);
```

Crucial point: calling `where(...)` **multiple times on the same `CriteriaQuery`** **replaces** previous restrictions rather than appending them.

For example:

```java
cq.where(cb.isTrue(member.<Boolean>get("active")));
cq.where(cb.exists(sq)); // Overwrites the earlier active predicate.
```

Collect predicates or use `cb.and(...)` and call `where` **once**, or preserve prior predicates explicitly when extending restrictions.

```java
Predicate active =
    cb.isTrue(member.<Boolean>get("active"));

Predicate hasOpenTask =
    cb.exists(sq);

cq.where(cb.and(active, hasOpenTask));
```

Import `jakarta.persistence.criteria.Predicate` when structuring it this way.

## 29. Common mistake: subquery is never correlated

Consider:

```java
Subquery<Long> sq = cq.subquery(Long.class);
Root<WorkTask> task = sq.from(WorkTask.class);

sq.select(task.get("id"))
  .where(cb.equal(task.get("status"), TaskStatus.OPEN));

cq.where(cb.exists(sq));
```

If the database contains at least one `OPEN` task anywhere, this returns every member: An, Bình, Chi, Dung, Em, Giang.

To ask "does **this Member** have an `OPEN` task", include:

```java
cb.equal(task.get("assignee"), member)
```

or use:

```java
Root<Member> correlated = sq.correlate(member);
Join<Member, WorkTask> task =
    correlated.join("tasks");
```

An **uncorrelated subquery can still be syntactically valid**, yet it answers a completely different question.

## 30. Common mistake: confusing COUNT, EXISTS, and SIZE

Compare these alternatives:

```jpql
WHERE EXISTS (
    SELECT t.id FROM WorkTask t WHERE t.assignee = m
)
```

```jpql
WHERE SIZE(m.tasks) > 0
```

```jpql
WHERE (
    SELECT COUNT(t) FROM WorkTask t WHERE t.assignee = m
) > 0
```

All three can express "Member has at least one task" in this model, yet they need not produce identical SQL plans.

- `EXISTS` directly asks **whether at least one row exists**.
- `COUNT` computes and compares a quantity.
- `SIZE` inspects the size of a mapped collection.
- For pure boolean existence, `EXISTS` is natural.
- For minimum thresholds like 2, 3, or 10, `COUNT` reads clearer.

Never assume every database executes `EXISTS` strictly by reading one row and halting: the optimizer decides based on indexes, statistics, and predicates.

## 31. NULLs and scalar subqueries

When a subquery returns an aggregate:

```jpql
WHERE m.skillScore > (
    SELECT AVG(peer.skillScore)
    FROM Member peer
    WHERE peer.team = m.team
)
```

for a team lacking valid `skillScore` values, `AVG` returns `NULL`. Comparing against `NULL` yields `UNKNOWN` in SQL's three-valued logic, failing `WHERE`.

By contrast, `EXISTS` only asks whether the subquery returns **any row**, regardless of whether selected columns contain `NULL`.

### Scalar subqueries must guarantee at most one row

A subquery used as a **scalar value**:

```jpql
WHERE m.skillScore > (
    SELECT peer.skillScore
    FROM Member peer
    WHERE peer.team = m.team
)
```

returns multiple rows whenever a team has multiple members, causing a runtime database failure because scalar expressions accept at most one value. For "above average", use `AVG`; for "above everyone", use `ALL` or a counterexample `NOT EXISTS`.

### NULLs in NOT IN

Never assume `NOT IN (subquery)` behaves like `NOT EXISTS` when the subquery might emit `NULL`. On another schema where a `WorkTask` lacks an assignee, `NULL` in the returned ID set breaks `NOT IN` expectations. Always prefer correlated `NOT EXISTS` to check **absence of a link**.

## 32. Performance: does a correlated subquery cause N+1?

Not directly. A `CriteriaQuery` with correlated `EXISTS` usually compiles into **a single SQL statement**:

```sql
SELECT ...
FROM work_member m
WHERE EXISTS (
    SELECT ...
    FROM work_task t
    WHERE t.assignee_id = m.id
);
```

It does not make JPA fire N separate network SQL round trips when loading N members.

**ORM-layer N+1** happens afterward when the application accesses lazy associations per returned `Member`:

```java
for (Member m : members) {
    System.out.println(m.getTasks().size());
}
```

If `tasks` are unloaded, the provider fires extra queries. `EXISTS` merely filtered which `Member` rows qualified.

Nevertheless, correlated subqueries can be costly inside the DB if indexes are missing or predicates are complex. Distinguish:

- **ORM N+1 queries:** multiple SQL round trips caused by lazy loading.
- **Database subquery execution cost:** work performed by the query engine within one or a few SQL statements.

Never assume correlated `EXISTS` is always cheap; inspect execution plans.

## 33. Indexes to consider

For the query:

```sql
SELECT m.*
FROM work_member m
WHERE EXISTS (
    SELECT 1
    FROM work_task t
    WHERE t.assignee_id = m.id
      AND t.status = 'OPEN'
      AND t.due_date < ?
);
```

consider:

```sql
CREATE INDEX idx_task_assignee_status_due
ON work_task(assignee_id, status, due_date);
```

Conceptually this supports equality predicates on `assignee_id` and `status` plus the range predicate on `due_date`. Whether the optimizer picks it depends on engine and data distribution.

For counting active members per team:

```sql
CREATE INDEX idx_member_team_active
ON work_member(team_id, active);
```

This can accelerate per-team active member counts, though never create indexes on every column purely in theory: indexes consume disk, buffer pool, and write overhead.

Verify against a realistic DB:

1. Average `WorkTask` count per `Member` and skew.
2. Ratio of `OPEN` vs `DONE` tasks.
3. Team count and members per team.
4. Actual SQL emitted by the JPA provider.
5. `EXPLAIN` or `EXPLAIN ANALYZE` output.
6. Latency and lock/cache behavior under concurrent load.

Never run `EXPLAIN ANALYZE` against sensitive or high-volume production databases without evaluating its impact.

## 34. Correlated roots/joins and the first-level cache

Criteria API operates on **query metadata and expressions**. A correlated root or join is not a Java entity instance that must be loaded beforehand.

Example:

```java
Root<Member> correlatedMember = sq.correlate(member);
Join<Member, WorkTask> task =
    correlatedMember.join("tasks");
```

both variables represent query nodes, not real `Member` or `WorkTask` objects in memory.

Therefore:

- You do not need to call `em.find(Member.class, id)` before using `correlate`.
- You do not need `JOIN FETCH` merely to express an existence predicate.
- Once `getResultList()` returns `Member` entities, those entities enter the persistence context under its active scope and state.
- A correlated predicate does not initialize `member.tasks` on returned entities.

### Does correlate mutate data?

No. `SELECT` queries and subqueries are **read operations**. They never alter collections or foreign keys. Modifying relationships belongs to entity state management and write transactions.

## 35. Combining dynamic conditions

A search API may accept:

- `onlyActive`: active members only.
- `mustHaveOpenTasks`: must have an `OPEN` task.
- `minimumSkillScore`: minimum score.
- `teamId`: filter by team.

Criteria builds a `List<Predicate>`:

```java
public List<Member> search(
        EntityManager em,
        Boolean onlyActive,
        Boolean mustHaveOpenTasks,
        Integer minimumSkillScore,
        Long teamId) {

    CriteriaBuilder cb = em.getCriteriaBuilder();
    CriteriaQuery<Member> cq =
        cb.createQuery(Member.class);

    Root<Member> member = cq.from(Member.class);
    List<Predicate> predicates = new ArrayList<>();

    if (Boolean.TRUE.equals(onlyActive)) {
        predicates.add(
            cb.isTrue(member.<Boolean>get("active"))
        );
    }

    if (minimumSkillScore != null) {
        predicates.add(
            cb.ge(
                member.<Integer>get("skillScore"),
                minimumSkillScore
            )
        );
    }

    if (teamId != null) {
        predicates.add(
            cb.equal(member.get("team").get("id"), teamId)
        );
    }

    if (Boolean.TRUE.equals(mustHaveOpenTasks)) {
        Subquery<Long> sq = cq.subquery(Long.class);
        Root<WorkTask> task = sq.from(WorkTask.class);

        sq.select(task.get("id"))
          .where(
              cb.equal(task.get("assignee"), member),
              cb.equal(task.get("status"), TaskStatus.OPEN)
          );

        predicates.add(cb.exists(sq));
    }

    cq.select(member)
      .where(predicates.toArray(new Predicate[0]))
      .orderBy(
          cb.asc(member.get("name")),
          cb.asc(member.get("id"))
      );

    return em.createQuery(cq)
             .setMaxResults(100)
             .getResultList();
}
```

Additional imports:

```java
import jakarta.persistence.criteria.Predicate;
import java.util.ArrayList;
import java.util.List;
```

Key takeaway: `cq.where(predicates.toArray(...))` applies all conditions **once**, avoiding accidentally overwriting outer `WHERE` clauses after building a subquery.

With multiple optional subqueries, construct each `Subquery` from the active `cq` referencing the active outer `member` — never cache Criteria nodes from prior requests.

## 36. CriteriaQuery, pagination, and stable ordering

Existence queries paginate cleanly over `Member` because the outer query avoids collection joins:

```java
CriteriaQuery<Member> cq = ...;
// cq.select(member).where(cb.exists(sq));

cq.orderBy(
    cb.asc(member.get("name")),
    cb.asc(member.get("id"))
);

List<Member> page = em.createQuery(cq)
    .setFirstResult(pageIndex * pageSize)
    .setMaxResults(pageSize)
    .getResultList();
```

When multiple members share a name, `id` acts as a unique tie-breaker, creating deterministic order over a **static dataset**.

Still, if a new `WorkTask` is inserted between page requests, another `Member` can begin satisfying `EXISTS` and shift page offsets. Deterministic sorting does not freeze a snapshot across requests; use keyset pagination or appropriate snapshot isolation if scanning rapidly mutating datasets.

### Count queries during pagination

Spring Data `Page<T>` requires a total count query for matching members. Build a dedicated `CriteriaQuery<Long>` sharing **the same predicate/subquery logic**, never attempting to reuse `Root`/`Subquery` objects from the page query inside the count query.

Rebuild the Criteria tree against the new root and parent query. Extract builders into helper methods operating on **the active query's own nodes**, or use clean Specifications/DSLs.

## 37. Spring Data JPA Specifications with subqueries

In Spring Data JPA, `Specification<Member>` models composable Criteria conditions.

Example:

```java
public static Specification<Member> hasOpenTask() {
    return (root, query, cb) -> {
        Subquery<Long> sq =
            query.subquery(Long.class);

        Root<WorkTask> task =
            sq.from(WorkTask.class);

        sq.select(task.get("id"))
          .where(
              cb.equal(task.get("assignee"), root),
              cb.equal(
                  task.get("status"),
                  TaskStatus.OPEN
              )
          );

        return cb.exists(sq);
    };
}
```

Repository:

```java
public interface MemberRepository
        extends JpaRepository<Member, Long>,
                JpaSpecificationExecutor<Member> {
}
```

Service:

```java
Page<Member> page = repository.findAll(
    hasOpenTask(),
    PageRequest.of(
        0,
        20,
        Sort.by("name").ascending()
            .and(Sort.by("id").ascending())
    )
);
```

Import `Specification`, `JpaRepository`, `JpaSpecificationExecutor`, `Page`, `PageRequest`, `Sort`, and matching JPA Criteria classes.

### Mind Specification count queries

Spring Data invokes the `Specification` for both page and count queries. Therefore:

- Do not hard-code `query.orderBy(...)` inside every filter `Specification` without careful design.
- Do not assume the `Specification` lambda runs only once per call.
- Ensure `Subquery` is created on the parent `query` argument passed to the callback.
- Expect select expressions and join/fetch handling to differ between entity and count queries.
- Avoid collection `fetch join`s inside shared paginated `Specification`s unless you understand provider behavior.

The snippet above returns only a `Predicate`, letting `Pageable`/`Sort` control ordering.

## 38. Authorization and tenant filtering via EXISTS

In multi-tenant applications, correlated subqueries often express permission checks:

> Return Documents where the current user holds an appropriate access grant.

Conceptual JPQL:

```jpql
SELECT d
FROM Document d
WHERE d.tenantId = :tenantId
  AND EXISTS (
      SELECT grant.id
      FROM DocumentGrant grant
      WHERE grant.document = d
        AND grant.userId = :userId
        AND grant.permission = :permission
  )
```

Criteria builds a correlated `Subquery` matching `grant.document = documentRoot` just like earlier examples.

**Important:** subqueries merely express predicates; they never enforce authorization by themselves. Obtain `tenantId`/`userId` from trusted authentication sources, filter both roots and grants per policy, and never let clients choose another tenant's ID.

Whenever existence of a link itself leaks sensitive facts, enforce API/service permission checks before exposing boolean outcomes.

## 39. Common mistakes

### Mistake 1: Forgetting to correlate the subquery with the outer root

`sq.where(cb.equal(task.get("status"), OPEN))` never links tasks to a member. Add `task.assignee = member` or correlate the root.

### Mistake 2: Adding two roots in the outer query causing a Cartesian product

Calling `cq.from(Member.class)` and `cq.from(WorkTask.class)` does not make a subquery. Use `sq.from(WorkTask.class)`.

### Mistake 3: Iterating lazy @OneToMany collections to mimic EXISTS

`member.getTasks().stream().anyMatch(...)` loads large collections, emits N+1 queries, and wastes memory when DB-side filtering is needed.

### Mistake 4: Confusing correlated and uncorrelated subqueries

Company-wide `AVG` and per-team `AVG` answer different questions. Per-group averages must correlate `member.get("team")`.

### Mistake 5: Ignoring Subquery generic types

`COUNT` returns `Long`; `AVG` returns `Double`. Declaring `Subquery<Long>` for `AVG` fails compilation or breaks typing.

### Mistake 6: Confusing query roots with managed entities

`Root` is not a managed entity. `correlate(root)` builds a query node; you cannot invoke domain getters on it or treat it as fetched data.

### Mistake 7: Using NOT IN when the subquery set may contain NULL

`NOT IN` with `NULL` yields `UNKNOWN`. For "no link exists", correlated `NOT EXISTS` is cleaner.

### Mistake 8: Calling cq.where multiple times and losing prior conditions

`where` replaces earlier restrictions on the same query. Use `cb.and(...)` or a list of predicates.

### Mistake 9: Overlooking empty sets in NOT EXISTS and ALL

Having zero overdue tasks is true even when a member has zero tasks altogether. If having at least one task is required, add a second `EXISTS`.

### Mistake 10: Using a scalar subquery that can return multiple rows

`score > (SELECT peer.score FROM ...)` fails at runtime when multiple peers exist. Use `AVG`/`MAX` or `ALL`/`ANY`/`NOT EXISTS`.

### Mistake 11: Correlating at the wrong nesting level

Every `Root`/`Join` belongs to its own query scope. Never correlate roots from unrelated queries or wrong levels; maintain clear parent–child chains.

### Mistake 12: Assuming EXISTS is always fast

Missing indexes or poorly correlated columns can trigger full scans. Inspect SQL and execution plans.

### Mistake 13: Paginating without ORDER BY

Databases give no ordering guarantees without `ORDER BY`. Include a unique tie-breaker for deterministic pagination on static data.

### Mistake 14: Correlating across subqueries while forgetting tenant scope

Syntactically valid queries still leak data if tenant/authorization predicates are incomplete.

### Mistake 15: Writing FROM (subquery) like native SQL

Portable JPQL does not support SQL-style derived tables in `FROM`. Stick to subqueries in `WHERE`/`HAVING` or use native SQL/provider extensions deliberately.

### Mistake 16: Assuming EXISTS eliminates all N+1 queries

`EXISTS` itself causes no N+1 round trips, yet accessing lazy `tasks` on returned `Member` entities afterward still triggers N+1. These are two separate concerns.

## 40. Decision guide: EXISTS, IN, COUNT, or JOIN

| Business question | Usually clearest expression | Things to watch |
|---|---|---|
| At least one matching `WorkTask`? | `cb.exists(subquery)` | Correlate assignee with `Member` |
| Zero violating `WorkTask`s? | `cb.not(cb.exists(subquery))` | Empty sets also satisfy |
| `Member` ID in assignee ID set? | `member.get("id").in(subquery)` | Match ID type; watch `NULL` with `NOT IN` |
| At least 2 active `Member`s? | `COUNT(...) >= 2` | Correlated subquery or `GROUP BY`/`HAVING` |
| Above company-wide average? | Uncorrelated `AVG` subquery | Do not reference outer root |
| Above own team's average? | Correlated `AVG` subquery | `peer.team = member.team` |
| Need both `Member` and `Task` columns? | `JOIN` + DTO/projection | Watch row multiplication |
| Simply find Teams having an `OPEN` task? | Correlate `Team` and join `Member`/`Task` in subquery | Avoids outer `JOIN` duplication |
| Many optional criteria? | Criteria + `List<Predicate>` | Never overwrite with repeated `where` |
| Paginate roots by relation predicate? | `EXISTS` + stable sort | Concurrent mutations can still shift pages |

Decision flow:

```mermaid
flowchart TD
    A["Need predicate over related data"] --> B{"Need child entity columns in result?"}
    B -->|"Yes"| J["JOIN / DTO / projection"]
    B -->|"No"| C{"Check existence only?"}
    C -->|"Yes"| E["EXISTS / NOT EXISTS"]
    C -->|"No"| D{"Need count or aggregate value?"}
    D -->|"Yes"| G["COUNT / AVG / MAX in Subquery"]
    D -->|"No"| I["IN / ALL / ANY or other construct"]
    E --> F{"Depends on outer root?"}
    G --> F
    F -->|"Yes"| R["Reference outer Root or correlate()"]
    F -->|"No"| U["Independent root in subquery"]
```

Do not pick an API because it looks "advanced"; pick the structure that expresses **exact business logic**, then verify SQL and plans when performance matters.

## 41. Practice exercises

### Exercise 1 — EXISTS with WorkTask

From the sample dataset, write a `CriteriaQuery` returning members with at least one `OPEN` `WorkTask` using `cb.exists(...)` and `task.assignee = member`. Explain why An, Chi, and Dung qualify.

### Exercise 2 — Dropping the correlation predicate

Intentionally remove `cb.equal(task.get("assignee"), member)` from the subquery. Predict and observe how many members return, explaining why `EXISTS` turns into a database-wide check.

### Exercise 3 — NOT EXISTS overdue

Write a query returning members lacking `OPEN` tasks with `dueDate < 2026-11-15`. Explain why members with zero tasks survive.

### Exercise 4 — Has OPEN task but none overdue

Use two subqueries (`EXISTS` and `NOT EXISTS`) to find members who have an open task yet zero overdue open tasks. Verify Chi and Dung match.

### Exercise 5 — Correlate Root

Rewrite Exercise 1 using `Subquery.correlate(member)` followed by `join("tasks")`. Contrast Criteria structure against using an independent `WorkTask` root with a correlation predicate.

### Exercise 6 — Correlate Join

Have the outer query select `Team` and `JOIN members`. Call `sq.correlate(memberJoin)` and `JOIN tasks` to find teams with an `OPEN` task of priority >= 7. Include `distinct(true)` on the outer query.

### Exercise 7 — Company-wide AVG

Write an uncorrelated subquery computing `AVG(skillScore)` across all members. Filter members scoring above average and verify An, Chi, Dung, and Em.

### Exercise 8 — Per-Team AVG

Add `peer.team = member.team` to the `AVG` subquery. Confirm results narrow to An and Em, explaining how one line transforms semantics.

### Exercise 9 — Counting active Members

Use `subquery.correlate(team)` and `join("members")` to count active members, keeping teams with count >= 2. Write the equivalent `GROUP BY`/`HAVING` query.

### Exercise 10 — IN (subquery)

Select members whose ID belongs to `WorkTask.assignee.id` for `OPEN` tasks. Compare results, SQL, and execution plans with `EXISTS`.

### Exercise 11 — ALL and empty sets

Create a single-member team and filter `skillScore > ALL (other team members' scores)`. Explain why the sole member satisfies the predicate despite an empty peer set.

### Exercise 12 — Handling tied top scorers

Create a team with two members tied for highest score. Use `NOT EXISTS` to find members with no peer scoring **higher**, then switch to **higher or equal** and compare outputs.

### Exercise 13 — Nested subqueries

Use `memberSq.subquery(Long.class)` to find teams having a member with an `OPEN` task. Explain alias scopes across `Team`, `Member`, and `WorkTask`.

### Exercise 14 — Dynamic predicates

Build a Criteria query with optional `onlyActive`, `minSkillScore`, `teamId`, and `hasOpenTask`. Call `where` once with the predicate list and test all combinations.

### Exercise 15 — Pagination and count query

Seed 1,000 `Member`s and `WorkTask`s. Paginate members with `OPEN` tasks ordered by `name, id`. Write a dedicated count query reusing the conditions with fresh root/subquery instances. Insert rows between pages and explain offset drift.

### Exercise 16 — Index tuning

Inspect SQL for the overdue `OPEN` task subquery, run `EXPLAIN` on a test DB, add `(assignee_id, status, due_date)`, and compare plans and timings rather than guessing from syntax.

## 42. Self-check questions

1. **What is `Subquery<T>`?** A nested query in Criteria API that also acts as a typed expression `T` usable in enclosing conditions/queries.
2. **Which API creates a subquery?** `cq.subquery(ResultType.class)` or `parentSubquery.subquery(...)` when nesting deeper.
3. **Does placing a subquery inside an outer query make it correlated automatically?** No; it must reference an outer root/join or call `correlate`.
4. **When is `cb.exists(sq)` true?** Whenever the subquery produces at least one row.
5. **How do you negate `EXISTS` in Criteria?** `cb.not(cb.exists(sq))`.
6. **Why can forgetting `task.assignee = member` return all Members?** Because the subquery checks tasks globally rather than per outer member.
7. **What does `sq.correlate(member)` do?** Creates a correlated root from an outer root so the subquery navigates associations of the current candidate member.
8. **Does `correlate` fetch collections into the JVM?** No; it purely shapes query structure.
9. **When is `correlate(Join)` used?** When the subquery needs to reference a join already defined in the parent query.
10. **How do company-wide `AVG` and team `AVG` differ?** Team `AVG` must correlate `peer.team = member.team`.
11. **What type does `COUNT` return in Criteria?** `Long`.
12. **What type does `AVG` return in Criteria?** `Double`.
13. **Is comparing against a multi-row scalar subquery safe?** No; ensure scalar cardinality or use `ALL`/`ANY`/`EXISTS`.
14. **Does `NOT EXISTS` over an empty set evaluate to true?** Yes; if at least one valid element is also required, add an `EXISTS` predicate.
15. **How does `IN(subquery)` differ from `EXISTS`?** `IN` tests value membership in a subquery set; `EXISTS` tests whether matching rows exist, usually with correlation.
16. **Why does `NOT IN` diverge from `NOT EXISTS` with NULLs?** Three-valued SQL logic prevents `NOT IN` from returning true when any subquery value is NULL.
17. **Does calling `cq.where(...)` twice append conditions?** No; later calls overwrite earlier restrictions.
18. **Do roots from `cq.from(...)` and `sq.from(...)` share scope?** No; each belongs to its respective query.
19. **Does a correlated subquery equal a Hibernate N+1 bug?** No; it typically translates into a single SQL statement evaluated by the DB.
20. **When is a correlated subquery good for selecting roots?** Especially when checking association existence without multiplying outer root rows.
21. **What should you use when child columns are also needed?** Appropriate `JOIN`/projection/fetch, not boolean `EXISTS`.
22. **Can subqueries appear in `HAVING`?** Yes, following applicable JPQL syntax/semantics rules.
23. **Are native-SQL-style `FROM (subquery)` clauses portable?** Not by default across JPA versions/providers; prefer `WHERE`/`HAVING`.
24. **How do indexes affect subqueries?** They can accelerate FK and predicate lookups, subject to plan and workload verification.
25. **Can a `SELECT` query using `EXISTS` mutate associations?** No; it only filters read results.

**Key takeaway:** **`Subquery<T>`** builds nested queries in JPA Criteria API. When a subquery references a **root or join of an outer query**, it becomes a **correlated subquery**, written either via predicates over the outer root or **`Subquery.correlate(...)`**. Use **`cb.exists(...)`**/**`cb.not(...)`** for existence checks, **`IN`** for value sets, **`COUNT`/`AVG`** for aggregate criteria, and **`ALL`/`ANY`** for quantified comparisons. Respect query scopes, return types, empty-set rules, and `NULL` behavior — and inspect actual SQL and indexes rather than guessing performance from Criteria syntax alone.
