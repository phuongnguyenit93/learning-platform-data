# Using SIZE, INDEX, and Collection Expressions in JPQL

In Java, when working with `List`, `Set`, or `Map`, we often call familiar methods like `size()`, `isEmpty()`, `contains()`, and `get(index)`. However, when a collection is a **persistent attribute of a JPA entity**, what you usually want is not to load the entire collection into Java and process it there, but to **push the question down to the database** using JPQL.

For example, a system has learning plans (`LearningPlan`), each containing multiple tasks (`PlanTask`), a set of skills (`Set<String> skills`), and a settings Map (`Map<String,String> settings`). We need to answer:

- Which plans have **at least 5 tasks**?
- Which plans **have no tasks**?
- Which task is at the **3rd position** in the ordered list?
- Which plans contain the skill `"JPA"`?
- Which plans have the setting `"difficulty" = "advanced"`?
- How do we count tasks in the `DONE` status, rather than counting all tasks?
- When should we use `SIZE`, `INDEX`, `IS EMPTY`, `MEMBER OF`, `KEY`/`VALUE`, and when should we use `JOIN`/`COUNT`/`EXISTS`?

JPQL provides specialized expressions to solve these questions:

| JPQL Expression | Main Purpose | Example |
| --- | --- | --- |
| `SIZE(collectionPath)` | Count elements in a mapped collection | `SIZE(p.tasks) >= 5` |
| `INDEX(elementAlias)` | Get an element's position in a **stored ordered List** | `INDEX(t) = 2` |
| `collectionPath IS EMPTY` | Check that a collection has zero elements | `p.tasks IS EMPTY` |
| `collectionPath IS NOT EMPTY` | Check that at least one element exists | `p.skills IS NOT EMPTY` |
| `value MEMBER OF collectionPath` | Check if a value/entity belongs to a collection | `:skill MEMBER OF p.skills` |
| `value NOT MEMBER OF collectionPath` | Check if it does not belong to a collection | `:skill NOT MEMBER OF p.skills` |
| `KEY(mapAlias)` | Get the key of a Map entry | `KEY(s) = :key` |
| `VALUE(mapAlias)` | Get the value of a Map entry | `VALUE(s) = :value` |
| `ENTRY(mapAlias)` | Select a Map entry in a projection | `SELECT ENTRY(s)` |
| `JOIN collectionPath alias` | Iterate elements and apply separate conditions | `JOIN p.tasks t` |

**Specifically:** `SIZE` and `INDEX` **are not the same**. `SIZE(p.tasks)` is the number of tasks in a plan; `INDEX(t)` is the position of **one specific element** in that plan's list. One applies to a **collection path**, while the other applies to a **joined List element alias**.

This lesson covers syntax, entity mapping, sample data, expected results, usage with `EntityManager`, query semantics limitations, performance, and practical scenarios.

## 1. How Do JPA Collections Differ from Plain Java Collections?

Suppose Java has:

```java
List<String> values = List.of("A", "B", "C");

System.out.println(values.size());     // 3
System.out.println(values.get(1));     // B
System.out.println(values.isEmpty());  // false
System.out.println(values.contains("C")); // true
```

Here the data is already in memory, so Java performs these operations directly.

In JPA, an entity can declare:

```java
@OneToMany(mappedBy = "plan", fetch = FetchType.LAZY)
private List<PlanTask> tasks = new ArrayList<>();
```

`tasks` is a **persistent collection**. If the relationship is configured as `LAZY`, all elements are not necessarily loaded into memory when `LearningPlan` is loaded.

Suppose you need a list of plans with 5 or more tasks. There are two approaches:

**Unsuitable approach for large data:** load all LearningPlans, access each `plan.getTasks()`, and call `size()` in Java. This can cause the provider to query additional collections, leading to N+1 or loading many unnecessary entities.

**Database-side filtering approach:**

```jpql
SELECT p
FROM LearningPlan p
WHERE SIZE(p.tasks) >= :minimum
```

The provider translates the expression into appropriate SQL so the database checks the element count. The application does not need to loop over each plan and load all tasks just to know how many elements it has.

> JPQL expressions operate on the **persistent data model** visible to the provider/database. They are not direct calls to Java methods `List.size()`, `List.get()`, or `Set.contains()`.

## 2. Illustrative Model: LearningPlan, PlanTask, skills, and settings

We use four components:

- `LearningPlan`: root entity, with `id` and `name`.
- `PlanTask`: child entity, with `id`, `title`, `status`, belonging to a plan.
- `LearningPlan.tasks`: **`List<PlanTask>` with `@OrderColumn`** to persist position.
- `LearningPlan.skills` and `settings`: two **`@ElementCollection`** fields holding basic values and key/value pairs.

Diagram:

```text
                       LearningPlan#10
                      +------------------+
                      | name = "JPA Core"|
                      +------------------+
                        |       |       |
        tasks (List) ---+       |       +--- settings (Map)
        with @OrderColumn       |            "level" -> "advanced"
                                |
                            skills (Set)
                          {"Java", "JPA"}

               tasks:
               index 0 -> PlanTask#101 "Mapping"
               index 1 -> PlanTask#102 "JPQL"
               index 2 -> PlanTask#103 "Transactions"
```

This model makes clear:

- **`SIZE(p.tasks)`** counts tasks: 3.
- **`INDEX(t)`** with `t = PlanTask#102` returns 1.
- **`"JPA" MEMBER OF p.skills`** checks membership.
- **`KEY(s)`** and **`VALUE(s)`** enable querying entries of the settings Map.

### 2.1. Relational Schema

Illustrative PostgreSQL DDL:

```sql
CREATE TABLE learning_plans (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    name VARCHAR(160) NOT NULL,
    version BIGINT NOT NULL
);

CREATE TABLE plan_tasks (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    plan_id BIGINT NOT NULL REFERENCES learning_plans(id),
    position_idx INTEGER,
    title VARCHAR(200) NOT NULL,
    status VARCHAR(16) NOT NULL
);

CREATE TABLE plan_skills (
    plan_id BIGINT NOT NULL REFERENCES learning_plans(id),
    skill VARCHAR(80) NOT NULL,
    PRIMARY KEY (plan_id, skill)
);

CREATE TABLE plan_settings (
    plan_id BIGINT NOT NULL REFERENCES learning_plans(id),
    setting_key VARCHAR(80) NOT NULL,
    setting_value VARCHAR(200),
    PRIMARY KEY (plan_id, setting_key)
);
```

`position_idx` is the **ordering column managed by `@OrderColumn`**. It is not the primary key of `PlanTask`; the primary key remains `id`.

In the DDL example, `position_idx` is left nullable so it does not rely on assuming the provider writes the position on the very first INSERT. After a successful flush, List positions are managed by JPA per the mapping. If `NOT NULL` or `UNIQUE(plan_id, position_idx)` constraints are desired, check the provider's INSERT/UPDATE/reorder strategy and real migrations.

`PlanTask` has an independent primary key. The skills and settings collections do not have separate entities for each `String` or Map entry.

### 2.2. LearningPlan Entity

```java
package com.example.learning;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import jakarta.persistence.*;

@Entity
@Table(name = "learning_plans")
public class LearningPlan {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 160)
    private String name;

    @Version
    @Column(nullable = false)
    private Long version;

    @OneToMany(
        mappedBy = "plan",
        fetch = FetchType.LAZY,
        cascade = {
            CascadeType.PERSIST,
            CascadeType.MERGE,
            CascadeType.REMOVE
        },
        orphanRemoval = true
    )
    @OrderColumn(name = "position_idx")
    private List<PlanTask> tasks = new ArrayList<>();

    @ElementCollection(fetch = FetchType.LAZY)
    @CollectionTable(
        name = "plan_skills",
        joinColumns = @JoinColumn(name = "plan_id")
    )
    @Column(name = "skill", nullable = false, length = 80)
    private Set<String> skills = new HashSet<>();

    @ElementCollection(fetch = FetchType.LAZY)
    @CollectionTable(
        name = "plan_settings",
        joinColumns = @JoinColumn(name = "plan_id")
    )
    @MapKeyColumn(name = "setting_key", length = 80)
    @Column(name = "setting_value", length = 200)
    private Map<String, String> settings = new HashMap<>();

    protected LearningPlan() {
    }

    public LearningPlan(String name) {
        this.name = Objects.requireNonNull(name);
    }

    public void addTask(PlanTask task) {
        Objects.requireNonNull(task);
        if (task.getPlan() != null) {
            throw new IllegalArgumentException(
                "Task already belongs to a plan"
            );
        }
        tasks.add(task);
        task.assignPlan(this);
    }

    public void addSkill(String skill) {
        skills.add(Objects.requireNonNull(skill));
    }

    public void setSetting(String key, String value) {
        settings.put(Objects.requireNonNull(key), value);
    }

    public Long getId() { return id; }
    public String getName() { return name; }
    public Long getVersion() { return version; }

    public List<PlanTask> getTasks() { return tasks; }
    public Set<String> getSkills() { return skills; }
    public Map<String, String> getSettings() { return settings; }
}
```

Several key points:

1. `tasks` is a `List` with `@OrderColumn`. JPA stores element indices, enabling `INDEX(t)` when joining the List.
2. `skills` is a `Set<String>`. It has membership and size, but no 0th or 1st position like a List.
3. `settings` is a `Map<String,String>`. Map keys are not List indices; query keys with `KEY`, not `INDEX`.
4. `orphanRemoval = true` and cascades are merely lifecycle choices in the example. They **do not determine how `SIZE` or `INDEX` work**.
5. `@Version` illustrates how applications guard against concurrent modifications; it does not replace row-level ordering or all collection constraints.

### 2.3. PlanTask Entity

```java
package com.example.learning;

import jakarta.persistence.*;

@Entity
@Table(name = "plan_tasks")
public class PlanTask {

    public enum Status {
        TODO, DONE
    }

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "plan_id", nullable = false)
    private LearningPlan plan;

    @Column(nullable = false, length = 200)
    private String title;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 16)
    private Status status = Status.TODO;

    protected PlanTask() {
    }

    public PlanTask(String title) {
        this.title = title;
    }

    void assignPlan(LearningPlan plan) {
        this.plan = plan;
    }

    public Long getId() { return id; }
    public LearningPlan getPlan() { return plan; }
    public String getTitle() { return title; }
    public Status getStatus() { return status; }

    public void complete() {
        status = Status.DONE;
    }
}
```

`PlanTask` **does not declare a Java attribute `positionIdx`** because the position sits in the `@OrderColumn` annotation on LearningPlan's collection. In JPQL, to access this position in the List-order sense, use `INDEX(t)` after joining `p.tasks t`.

### 2.4. Sample Dataset

Suppose the following rows have been persisted and committed:

| Plan | name | Ordered Tasks | Skills | Settings |
| --- | --- | --- | --- | --- |
| 10 | JPA Core | 101 Mapping, 102 JPQL, 103 Transactions | Java, JPA | level=advanced, language=vi |
| 20 | Java Web | 201 Servlet, 202 REST | Java, HTTP | level=intermediate |
| 30 | New Plan | *(empty)* | *(empty)* | *(empty)* |
| 40 | SQL Practice | 401 SELECT, 402 JOIN, 403 GROUP BY, 404 Index | SQL, Database | level=advanced |

List positions start from **0**:

| plan_id | task_id | position_idx | title |
| ---: | ---: | ---: | --- |
| 10 | 101 | 0 | Mapping |
| 10 | 102 | 1 | JPQL |
| 10 | 103 | 2 | Transactions |
| 20 | 201 | 0 | Servlet |
| 20 | 202 | 1 | REST |
| 40 | 401 | 0 | SELECT |
| 40 | 402 | 1 | JOIN |
| 40 | 403 | 2 | GROUP BY |
| 40 | 404 | 3 | Index |

The examples below mostly rely on this sample data. Explicitly inserting SQL rows with fixed IDs in a database using an identity generator is solely for illustration; real applications should persist entities and let JPA assign keys and manage positions.

## 3. SIZE(collectionPath): Getting Element Count

Syntax:

```jpql
SIZE(collection_valued_path_expression)
```

Example:

```jpql
SELECT p
FROM LearningPlan p
WHERE SIZE(p.tasks) >= 3
```

Meaning: select LearningPlans with **at least 3 elements** in the `tasks` collection.

Per the sample data, the result includes:

- LearningPlan#10 (3 tasks).
- LearningPlan#40 (4 tasks).

LearningPlan#20 has 2 tasks, #30 has 0, so both are excluded.

### 3.1. SIZE Returns a Numeric Value

`SIZE(p.tasks)` represents an integer value, so it can be used in comparisons:

```jpql
WHERE SIZE(p.tasks) = 0
WHERE SIZE(p.tasks) > 0
WHERE SIZE(p.tasks) >= :minimum
WHERE SIZE(p.tasks) BETWEEN :min AND :max
```

Parameterized example:

```java
List<LearningPlan> plans = em.createQuery(
        "SELECT p FROM LearningPlan p " +
        "WHERE SIZE(p.tasks) >= :minimum",
        LearningPlan.class
    )
    .setParameter("minimum", 3)
    .getResultList();
```

**Do not write `p.tasks.size()` in JPQL** as if JPQL were Java source code. The syntax is the `SIZE(...)` function, not an instance method call.

### 3.2. SIZE on Set or Value Collections

`skills` is a `Set<String>`:

```jpql
SELECT p
FROM LearningPlan p
WHERE SIZE(p.skills) >= 2
```

With the sample data, #10, #20, and #40 all have at least 2 skills.

`SIZE` operates on a **collection-valued persistent path**; elements can be entities like `PlanTask` or value types like `String` in `@ElementCollection`.

In mappings/version scopes permitting Map-valued collections, `SIZE(p.settings)` means the number of Map entries. However, for portable use cases or across different providers, confirm Map path handling under the exact Jakarta Persistence version your application uses.

### 3.3. SIZE for an Empty Collection

When a collection has no elements, `SIZE` returns **0**.

```jpql
SELECT p
FROM LearningPlan p
WHERE SIZE(p.tasks) = 0
```

Per the sample data, the query returns `LearningPlan#30`.

Because in a relational database an empty relationship collection is represented by **zero linked rows**, rather than an SQL column containing `NULL`, in JPQL an **empty collection differs from a null reference**.

### 3.4. SIZE in SELECT

`SIZE` is not limited to WHERE:

```jpql
SELECT p.id, p.name, SIZE(p.tasks)
FROM LearningPlan p
ORDER BY p.id
```

Conceptual result:

| p.id | p.name | SIZE(p.tasks) |
| ---: | --- | ---: |
| 10 | JPA Core | 3 |
| 20 | Java Web | 2 |
| 30 | New Plan | 0 |
| 40 | SQL Practice | 4 |

Java receives scalar tuples:

```java
List<Object[]> rows = em.createQuery(
        "SELECT p.id, p.name, SIZE(p.tasks) " +
        "FROM LearningPlan p ORDER BY p.id",
        Object[].class
    )
    .getResultList();

for (Object[] row : rows) {
    Long id = (Long) row[0];
    String name = (String) row[1];
    Integer taskCount = (Integer) row[2];

    System.out.println(id + " | " + name + " | " + taskCount);
}
```

If data returned by a specific provider differs from the expected numeric class, check the result type against the `SIZE` function/JPA provider contract. In common JPA mappings, `SIZE` yields an integer value.

### 3.5. DTO Projection Using SIZE

Suppose a DTO:

```java
package com.example.learning.dto;

public record PlanSizeSummary(
    Long planId,
    String planName,
    Integer taskCount
) {}
```

Query:

```jpql
SELECT new com.example.learning.dto.PlanSizeSummary(
    p.id,
    p.name,
    SIZE(p.tasks)
)
FROM LearningPlan p
```

DTO projection is useful when a screen only needs ID, name, and task count. We avoid loading the `tasks` collection into entities merely to display a number.

### 3.6. Should You ORDER BY SIZE?

When wanting to order plans by task count, you can use a scalar result variable:

```jpql
SELECT p.id, p.name, SIZE(p.tasks) AS taskCount
FROM LearningPlan p
ORDER BY taskCount DESC, p.id ASC
```

Support for certain expressions in `ORDER BY` depends on the JPQL/provider version; using a selected expression with a result variable like `taskCount` makes intent clear. If queries must be portable across providers, verify against target providers.

## 4. How Is SIZE Executed in the Database?

JPQL operates on mapped collections, whereas a relational database stores relationships in child or join tables. For `LearningPlan.tasks`, one SQL equivalent is a correlated subquery:

```sql
SELECT p.*
FROM learning_plans p
WHERE (
    SELECT COUNT(*)
    FROM plan_tasks t
    WHERE t.plan_id = p.id
) >= ?;
```

Or the SQL query optimizer/provider may use a JOIN, GROUP BY, or another subquery form.

**There is no requirement that `SIZE(p.tasks)` must emit an exact nested `SELECT COUNT(*)` like the example.** SQL shape depends on provider, mapping, version, and database dialect.

Semantically, however:

- The provider must determine the **number of persistent elements** linked to each plan.
- It does not need to initialize `p.getTasks()` in Java to answer the condition.
- If `SIZE` is used across many plans, the database may have to count many row groups; performance depends on indexes, statistics, and query plans.

### 4.1. Indexes Supporting SIZE

If the child table has `plan_id`, you should usually consider:

```sql
CREATE INDEX idx_plan_tasks_plan
ON plan_tasks(plan_id);
```

An index can help the database count/filter tasks per plan. Yet having an index does not guarantee every `SIZE` query is fast: with large datasets, many plans, and complex filters, the optimizer may pick another plan.

### 4.2. SIZE Is Not Always a "Zero-Cost" Measurement

A query:

```jpql
SELECT p
FROM LearningPlan p
WHERE SIZE(p.tasks) > 1000
```

may require the database to compute task counts across many plans. If run frequently over millions of tasks, measure SQL, analyze indexes, and consider statistics/optimizations tailored to the workload.

Do not scatter `SIZE` across queries just because it is short; ask whether you truly need an **exact full count** or only need to know **whether at least one element exists**.

## 5. IS EMPTY and IS NOT EMPTY

JPQL has two special forms for collections:

```jpql
collectionPath IS EMPTY
collectionPath IS NOT EMPTY
```

Example:

```jpql
SELECT p
FROM LearningPlan p
WHERE p.tasks IS EMPTY
```

Returns plans with no tasks; in the sample data, `LearningPlan#30`.

Business-equivalent to:

```jpql
WHERE SIZE(p.tasks) = 0
```

To find plans with at least one task:

```jpql
SELECT p
FROM LearningPlan p
WHERE p.tasks IS NOT EMPTY
```

This matches the intent of `SIZE(p.tasks) > 0`.

### 5.1. When to Prefer IS EMPTY?

If the problem only asks "is the collection empty?", `IS EMPTY` expresses intent more directly:

```jpql
WHERE p.tasks IS EMPTY
```

The database may execute it via `NOT EXISTS` or another plan without necessarily counting every element. Still, do not claim `IS EMPTY` is always faster than `SIZE(...) = 0` across every DBMS/provider; inspect real execution plans.

### 5.2. Collection Emptiness Differs from Single-Valued Association Null

An optional relationship:

```java
@ManyToOne
private Customer reviewer;
```

can be checked using:

```jpql
WHERE p.reviewer IS NULL
```

For collection `p.tasks`, however, to check for zero tasks, use:

```jpql
WHERE p.tasks IS EMPTY
```

Do not express "has no children" with `p.tasks IS NULL`. A persistent collection represents **many or zero elements**, not a nullable single-valued association.

## 6. MEMBER OF: Checking Whether an Element Belongs to a Collection

Syntax:

```jpql
value MEMBER OF collectionPath
value NOT MEMBER OF collectionPath
```

The `OF` keyword can sometimes be omitted in supported syntax variants, but always write the full `MEMBER OF` and `NOT MEMBER OF` for readability.

### 6.1. With Set<String> skills

```jpql
SELECT p
FROM LearningPlan p
WHERE :skill MEMBER OF p.skills
```

Parameter:

```java
List<LearningPlan> plans = em.createQuery(
        "SELECT p FROM LearningPlan p " +
        "WHERE :skill MEMBER OF p.skills",
        LearningPlan.class
    )
    .setParameter("skill", "JPA")
    .getResultList();
```

With the sample data, the result is `LearningPlan#10`.

We do not have to load `skills` for all plans and run `getSkills().contains("JPA")`. Membership is evaluated in the database against the collection table.

### 6.2. With Entity Collection PlanTask

```jpql
SELECT p
FROM LearningPlan p
WHERE :task MEMBER OF p.tasks
```

When passing `:task`, use a `PlanTask` with a valid JPA identity that is managed/in the appropriate context.

```java
PlanTask task = em.find(PlanTask.class, taskId);

if (task == null) {
    return List.of();
}

List<LearningPlan> owners = em.createQuery(
        "SELECT p FROM LearningPlan p " +
        "WHERE :task MEMBER OF p.tasks",
        LearningPlan.class
    )
    .setParameter("task", task)
    .getResultList();
```

In a model where `PlanTask.plan` is required and one task belongs to only one plan, there is normally at most one matching owner.

If only the ID is known and you do not want to load the task, express it with a JOIN:

```jpql
SELECT DISTINCT p
FROM LearningPlan p
JOIN p.tasks t
WHERE t.id = :taskId
```

This does not require a `PlanTask` entity parameter.

### 6.3. NOT MEMBER OF

Find plans **not containing the JPA skill**:

```jpql
SELECT p
FROM LearningPlan p
WHERE :skill NOT MEMBER OF p.skills
```

With `:skill = "JPA"`, plans #20, #30, #40 satisfy the condition in the sample data.

Note the semantics of `MEMBER OF` when one side is null/unknown under three-valued logic; applications should enforce an explicit policy for `null` parameters rather than expecting null to behave like an empty string or a concrete skill. For an empty collection, no element matches, so membership is false.

### 6.4. When Can MEMBER OF and JOIN Substitute for Each Other?

Two ways to find plans having skill `"JPA"`:

**MEMBER OF:**

```jpql
SELECT p
FROM LearningPlan p
WHERE :skill MEMBER OF p.skills
```

**JOIN:**

```jpql
SELECT DISTINCT p
FROM LearningPlan p
JOIN p.skills s
WHERE s = :skill
```

In terms of goal, both ask "has at least one skill equal to this value". Yet their expressiveness differs:

- `MEMBER OF` fits when only checking **membership**.
- `JOIN` fits when needing an **element alias** for multiple conditions, projections, or aggregates.

Be mindful of duplicate handling and null semantics when combining additional joins or conditions; the two queries above are equivalent in the basic case of our sample `Set<String>`.

## 7. INDEX(elementAlias): Element Position in a Stored Ordered List

`INDEX` is used in JPQL to read the **position of an element in a mapped ordered List**, such as:

```java
@OneToMany(mappedBy = "plan")
@OrderColumn(name = "position_idx")
private List<PlanTask> tasks;
```

Here `@OrderColumn` is key: it tells the provider to store and maintain the List's **order index**.

To get the task at position 2 (the 3rd element), write:

```jpql
SELECT t
FROM LearningPlan p
JOIN p.tasks t
WHERE p.id = :planId
  AND INDEX(t) = :position
```

Usage:

```java
List<PlanTask> tasks = em.createQuery(
        "SELECT t FROM LearningPlan p " +
        "JOIN p.tasks t " +
        "WHERE p.id = :planId " +
        "AND INDEX(t) = :position",
        PlanTask.class
    )
    .setParameter("planId", 10L)
    .setParameter("position", 2)
    .getResultList();
```

Per the sample data, the result is `PlanTask#103 "Transactions"`.

### 7.1. INDEX Applies to an Alias, Not the Whole Collection

Correct:

```jpql
FROM LearningPlan p
JOIN p.tasks t
WHERE INDEX(t) = 0
```

Incorrect target syntax:

```jpql
WHERE INDEX(p.tasks) = 0
```

`INDEX(t)` here asks **the position of an element `t` in the joined List**. `p.tasks` is a collection path, not a specific element with a single position.

### 7.2. Positions Start at 0

For a List managed by JPA with `@OrderColumn`:

```text
Java List index         INDEX(t) in JPQL
----------------       -------------------
0                      0
1                      1
2                      2
3                      3
```

For example:

```java
plan.getTasks().get(0)
```

corresponds **positionally** to the task with `INDEX(t) = 0` in a query over the plan, when data is synchronized and mapped properly.

If the UI numbers "step 1, step 2, step 3", convert:

```text
UI number = INDEX + 1
```

Do not confuse "3rd task" with `INDEX(t) = 3`; it must be 2.

### 7.3. INDEX Is Not an Entity Primary Key

Suppose `PlanTask#103` is at index 2. If the user drags this task to the top of the list:

```text
Before:
0 -> Task#101
1 -> Task#102
2 -> Task#103

After:
0 -> Task#103
1 -> Task#101
2 -> Task#102
```

The entity is still **Task#103**, yet `INDEX(t)` changes from 2 to 0. Therefore:

- `Task.id` is entity identity.
- `INDEX(t)` is the **current position in the owner's list**.
- Do not use index as a persistent ID for REST APIs or foreign keys.
- If a List can be reordered, bookmarks/URLs relying solely on index will point to a different element after reordering.

### 7.4. INDEX in SELECT

```jpql
SELECT t, INDEX(t)
FROM LearningPlan p
JOIN p.tasks t
WHERE p.id = :planId
ORDER BY INDEX(t)
```

Sample result for plan #10:

| Task | INDEX(t) |
| --- | ---: |
| Task#101 Mapping | 0 |
| Task#102 JPQL | 1 |
| Task#103 Transactions | 2 |

Java snippet:

```java
List<Object[]> rows = em.createQuery(
        "SELECT t, INDEX(t) " +
        "FROM LearningPlan p JOIN p.tasks t " +
        "WHERE p.id = :planId " +
        "ORDER BY INDEX(t)",
        Object[].class
    )
    .setParameter("planId", 10L)
    .getResultList();

for (Object[] row : rows) {
    PlanTask task = (PlanTask) row[0];
    Integer position = (Integer) row[1];

    System.out.println(position + ": " + task.getTitle());
}
```

The query returns `PlanTask` and its corresponding position without requiring calling `getTasks().get(i)` on a managed plan.

### 7.5. INDEX in WHERE and ORDER BY

Example selecting tasks from position 1 onward:

```jpql
SELECT t
FROM LearningPlan p
JOIN p.tasks t
WHERE p.id = :planId
  AND INDEX(t) >= :start
ORDER BY INDEX(t)
```

Or selecting a position range:

```jpql
WHERE INDEX(t) BETWEEN :first AND :last
```

Understand that `INDEX(t)` operates on the **positions stored in the database as visible to the transaction**; it does not automatically reflect a reordering that only occurred in an unsynchronized detached List.

### 7.6. INDEX Is Not Equivalent to @OrderBy

JPA has two annotations that are very easy to confuse:

- **`@OrderColumn`**: stores the physical order of List elements in a provider-managed column; works with `INDEX`.
- **`@OrderBy`**: specifies read ordering based on entity/embeddable attributes, e.g. `title ASC`; does not create a `0,1,2,...` position column.

Example:

```java
@OneToMany(mappedBy = "plan")
@OrderBy("title ASC")
private List<PlanTask> tasks;
```

Even though Java receives a `List`, this mapping **does not provide the persistent index mechanism of `@OrderColumn`**. Do not expect `INDEX(t)` to be portable on a List annotated only with `@OrderBy`.

If you only need to display ordered by title, use `@OrderBy` or `ORDER BY t.title`. If the business needs drag-and-drop and saving arbitrary order, use `@OrderColumn` or an explicitly modeled position field.

### 7.7. INDEX Does Not Apply to Set

`Set<String> skills` has no first/second element under the default `Set` ordering contract.

This is not valid intent:

```jpql
-- Do not use INDEX on Set:
SELECT INDEX(s)
FROM LearningPlan p JOIN p.skills s
```

If business rules require persistent order, choose an explicitly ordered storage model, such as a `List` with `@OrderColumn`.

### 7.8. INDEX Does Not Apply to Map Keys

With `Map<String,String> settings`, retrieve keys using `KEY(s)`, not `INDEX(s)`:

```jpql
SELECT KEY(s), VALUE(s)
FROM LearningPlan p
JOIN p.settings s
```

A Map key identifies a Map entry per mapping; it is not a 0-based List position.

## 8. When a List Changes, How Does INDEX Change?

Suppose plan #10 has three tasks:

```text
0: Mapping
1: JPQL
2: Transactions
```

Inside a transaction, Java code executes:

```java
LearningPlan plan = em.find(LearningPlan.class, 10L);

PlanTask moved = plan.getTasks().remove(2);
plan.getTasks().add(0, moved);
```

After the provider synchronizes successfully, positions become:

```text
0: Transactions
1: Mapping
2: JPQL
```

This can trigger **multiple UPDATEs** on the order column, not just on the moved element.

### 8.1. INDEX Can Require Updating Many Rows

If a list has 10,000 elements and a task is inserted at the front, JPA may have to renumber positions for many rows. Thus `@OrderColumn` is semantically convenient yet can be expensive when reordering frequently.

For large lists with continuous drag-and-drop reordering, a custom ordering design such as sparse ranks, sort keys, or domain-managed ordering is sometimes needed; such designs **no longer automatically correspond to `@OrderColumn` standard `INDEX`**.

### 8.2. Uniqueness Constraints During Reordering

A schema having:

```sql
UNIQUE (plan_id, position_idx)
```

prevents two tasks from sharing the same position within a plan. However, some position UPDATE strategies can temporarily produce duplicates before reordering finishes, depending on database/provider. If applying a unique constraint, test how the provider executes position changes and whether deferred constraints or a specific update strategy is needed.

**Do not simply add a unique index and assume `list.add(0, ...)` and `list.remove(...)` always pass the constraint across every DBMS.**

### 8.3. Concurrency When Two Users Reorder Simultaneously

If two transactions read the same order and both move tasks, lost updates or position conflicts can occur. `@Version` on LearningPlan can help in certain collection update modes, yet version increment behavior across collection mappings/providers must be verified; do not rely on it as an absolute guarantee against non-JPA writers.

If ordering is business-critical, plan-level locking or conditional order-update mechanisms inside transactions may be needed.

## 9. KEY, VALUE, and ENTRY for Map-Valued Associations

A Map is a **key → value** collection. JPA lets you map a Map using `@ElementCollection` or appropriate associations.

In our example:

```java
@ElementCollection
@CollectionTable(
    name = "plan_settings",
    joinColumns = @JoinColumn(name = "plan_id")
)
@MapKeyColumn(name = "setting_key")
@Column(name = "setting_value")
private Map<String, String> settings = new HashMap<>();
```

Data:

| plan_id | setting_key | setting_value |
| ---: | --- | --- |
| 10 | level | advanced |
| 10 | language | vi |
| 20 | level | intermediate |
| 40 | level | advanced |

### 9.1. Joining a Map and Using KEY()

```jpql
SELECT p
FROM LearningPlan p
JOIN p.settings s
WHERE KEY(s) = :key
```

With `:key = "language"`, the query finds plans having a setting with key `language` — in the sample data, plan #10.

### 9.2. VALUE() Is the Map Value

```jpql
SELECT p
FROM LearningPlan p
JOIN p.settings s
WHERE KEY(s) = :key
  AND VALUE(s) = :value
```

With `:key = "level"` and `:value = "advanced"`, the results are #10 and #40.

Some providers allow using the Map entry alias directly as the value in certain contexts; however, `KEY(s)` and `VALUE(s)` express intent clearly and suit advanced JPQL teaching.

### 9.3. ENTRY() in SELECT

```jpql
SELECT ENTRY(s)
FROM LearningPlan p
JOIN p.settings s
WHERE p.id = :planId
```

`ENTRY(s)` selects the Map entry — a key/value pair — rather than the `LearningPlan` entity.

The result is typically handled via JPA's supported entry structure, such as `Map.Entry` for projections:

```java
List<?> entries = em.createQuery(
        "SELECT ENTRY(s) " +
        "FROM LearningPlan p JOIN p.settings s " +
        "WHERE p.id = :planId"
    )
    .setParameter("planId", 10L)
    .getResultList();

for (Object entry : entries) {
    System.out.println(entry);
}
```

If only scalar data is needed for display, `SELECT KEY(s), VALUE(s)` with `Object[]` or a DTO can be handier. Restrictions on using `ENTRY` outside `SELECT` vary by JPQL/provider version; do not assume `ENTRY(s)` works like an entity alias in every clause.

### 9.4. Map of Entities

If a plan has:

```java
@OneToMany(mappedBy = "plan")
@MapKey(name = "code")
private Map<String, PlanTask> tasksByCode;
```

and `PlanTask` adds a persistent `code` attribute, then:

```jpql
SELECT t
FROM LearningPlan p
JOIN p.tasksByCode t
WHERE KEY(t) = :code
```

`t` remains a `PlanTask` entity with `@Id`, while `KEY(t)` is the Map key. `@MapKey(name = "code")` uses an entity attribute as key, differing from `@MapKeyColumn` which stores keys in a separate column of a collection table.

This is a **mapping variant**; there is no need to duplicate PlanTask or put both `tasks` and `tasksByCode` on one concrete entity unless the domain requires it. The main examples continue using `List<PlanTask> tasks`.

## 10. IS EMPTY and MEMBER OF Across Different Collections

Collection expressions do not require using the same Java type. A system might store:

```java
@ElementCollection
private Set<String> tags;

@OneToMany
private List<PlanTask> tasks;

@ManyToMany
private Set<Course> courses;
```

Checks:

```jpql
WHERE p.tags IS EMPTY
WHERE p.tasks IS NOT EMPTY
WHERE :course MEMBER OF p.courses
```

all rely on mapped **collection-valued paths**.

However:

- `SIZE` counts elements.
- `IS EMPTY` checks whether elements exist.
- `MEMBER OF` checks a specific element.
- `INDEX` applies only when ordered List index semantics exist.
- `KEY`/`VALUE` belong to Map joins, not ordinary Sets/Lists.

Do not pick a function just because its syntax is short; choose according to **collection type and business question**.

### 10.1. Entity Collections vs Value Collections in MEMBER OF Parameters

With a basic collection:

```jpql
:skill MEMBER OF p.skills
```

The parameter is typically `String`.

With an entity collection:

```jpql
:task MEMBER OF p.tasks
```

The parameter is a `PlanTask` entity with identity. If you only have an ID and do not need the object, `JOIN ... WHERE t.id = :id` or `EXISTS` can be clearer and avoid constructing an entity parameter.

### 10.2. If the Collection Is a Set, Where Does Display Order Come From?

`Set` expresses uniqueness via `equals()/hashCode()`, not positional access order. To display skills alphabetically, use `ORDER BY` on elements in the query or sort in the presentation layer:

```jpql
SELECT s
FROM LearningPlan p
JOIN p.skills s
WHERE p.id = :planId
ORDER BY s
```

Do not use `INDEX(s)` with `Set<String>`.

## 11. SIZE Differs from COUNT When Joining a Collection

Two ways to count tasks:

**Direct SIZE on owner:**

```jpql
SELECT p.id, SIZE(p.tasks)
FROM LearningPlan p
```

**JOIN and grouped COUNT:**

```jpql
SELECT p.id, COUNT(t)
FROM LearningPlan p
LEFT JOIN p.tasks t
GROUP BY p.id
```

In the basic example, both can return the same task counts.

However, they differ in **query shape** and flexibility.

| Criterion | SIZE | JOIN + COUNT |
| --- | --- | --- |
| Expressing element count of a collection | Very direct | Requires JOIN and aggregation |
| Counting by condition on child | No internal predicate parameter | Use `JOIN ... ON` or appropriate WHERE/HAVING |
| Keeping parent with 0 children | SIZE returns 0 | Requires `LEFT JOIN` to keep parent |
| Combining multiple different aggregates | Can be awkward | GROUP BY/CASE/subquery is more flexible |
| Multiplication risk from multiple collection joins | Independent of outer JOIN in simple questions | Must mind row counts and DISTINCT |

### 11.1. Counting All Tasks Accurately with LEFT JOIN

```jpql
SELECT p.id, p.name, COUNT(t)
FROM LearningPlan p
LEFT JOIN p.tasks t
GROUP BY p.id, p.name
ORDER BY p.id
```

For plan #30 with no tasks, `COUNT(t)` returns 0 because `t` is null on the unmatched left join row.

If written as inner join:

```jpql
FROM LearningPlan p
JOIN p.tasks t
```

plan #30 has no rows left to GROUP BY.

### 11.2. SIZE Always Counts the Entire Collection

`SIZE(p.tasks)` has no argument for "count only DONE tasks". If you need:

> How many `DONE` tasks does each plan have?

use a conditional JOIN:

```jpql
SELECT p.id, COUNT(t)
FROM LearningPlan p
LEFT JOIN p.tasks t ON t.status = :done
GROUP BY p.id
```

With matching status data, plans without DONE tasks still appear with count 0.

If you replace `ON t.status = :done` with `WHERE t.status = :done` after LEFT JOIN, plans with no DONE tasks can be dropped instead of returning count 0. That is a vital distinction between filtering **join-participating elements** and filtering **result rows**.

### 11.3. COUNT(DISTINCT t) with Multiple Joins

If the same query joins both `p.tasks` and `p.skills`:

```jpql
SELECT p.id, COUNT(t)
FROM LearningPlan p
JOIN p.tasks t
JOIN p.skills s
GROUP BY p.id
```

a plan with 3 tasks and 2 skills can produce 6 join rows. `COUNT(t)` then returns 6, not 3.

To count unique task entities:

```jpql
SELECT p.id, COUNT(DISTINCT t)
FROM LearningPlan p
JOIN p.tasks t
JOIN p.skills s
GROUP BY p.id
```

Yet inner joining skills still excludes plans without skills. If all plans must be kept, evaluate LEFT JOIN, separate aggregate queries, or subqueries. Do not use `DISTINCT` as a magic switch to cure every flaw in a join model.

## 12. EXISTS: Checking for Elements Meeting a Condition

Suppose the requirement is:

> Which plans have at least one DONE task?

`SIZE(p.tasks) > 0` is insufficient because it counts TODOs too. `MEMBER OF` is also unsuitable when no specific task entity is known beforehand.

Use `EXISTS`:

```jpql
SELECT p
FROM LearningPlan p
WHERE EXISTS (
    SELECT t.id
    FROM PlanTask t
    WHERE t.plan = p
      AND t.status = :done
)
```

Or JOIN:

```jpql
SELECT DISTINCT p
FROM LearningPlan p
JOIN p.tasks t
WHERE t.status = :done
```

Both share a similar goal. `EXISTS` is useful when only needing to know **whether a matching element exists**, without selecting child fields and while avoiding multiplying root rows in the main query's FROM.

### 12.1. NOT EXISTS Differs from SIZE = 0

```jpql
WHERE SIZE(p.tasks) = 0
```

means **zero tasks at all**.

```jpql
WHERE NOT EXISTS (
    SELECT t.id
    FROM PlanTask t
    WHERE t.plan = p AND t.status = :done
)
```

means **no DONE tasks**, while the plan may still have plenty of TODO tasks.

Do not swap one condition for the other merely because both say "no / none".

### 12.2. Conditional Counting via Subquery in WHERE

Want plans with at least 2 DONE tasks:

```jpql
SELECT p
FROM LearningPlan p
WHERE (
    SELECT COUNT(t)
    FROM PlanTask t
    WHERE t.plan = p
      AND t.status = :done
) >= :minimum
```

Or a suitable JOIN/GROUP BY/HAVING query:

```jpql
SELECT p
FROM LearningPlan p
JOIN p.tasks t
WHERE t.status = :done
GROUP BY p
HAVING COUNT(t) >= :minimum
```

With `GROUP BY p`, entity grouping support and SQL details vary by provider/version, especially if the entity has LOB/eager fields; for better portability, group by the entity's key and query IDs or an appropriate projection.

**Main idea:** `SIZE` is convenient for **total element counts**; COUNT/HAVING/EXISTS are more flexible when conditions apply to individual elements.

## 13. IS EMPTY Can Be Expressed via NOT EXISTS

Two queries:

```jpql
SELECT p FROM LearningPlan p
WHERE p.tasks IS EMPTY
```

and:

```jpql
SELECT p FROM LearningPlan p
WHERE NOT EXISTS (
    SELECT t.id
    FROM PlanTask t
    WHERE t.plan = p
)
```

both express finding plans with no tasks.

SQL may typically use:

```sql
SELECT p.*
FROM learning_plans p
WHERE NOT EXISTS (
    SELECT 1
    FROM plan_tasks t
    WHERE t.plan_id = p.id
);
```

This is an illustrative SQL pattern. Not every provider generates this exact SQL from `IS EMPTY`.

### 13.1. When to Choose Which?

- **`IS EMPTY`:** concise and readable when only checking emptiness.
- **`NOT EXISTS`:** useful when adding child conditions, such as "no DONE tasks" or "no overdue tasks".

If a query only needs to know whether at least one element exists without exact counting, `EXISTS`/`IS NOT EMPTY` lets the optimizer consider early-stop plans. Yet never claim one syntax is universally faster than another.

## 14. Accessing Element Fields Must Go Through JOIN, Not Collection Path

`LearningPlan.tasks` is a collection-valued path. You cannot chain through it with a dot like a single entity:

```jpql
-- Invalid collection navigation semantics:
SELECT p
FROM LearningPlan p
WHERE p.tasks.status = :done
```

Replace with:

```jpql
SELECT DISTINCT p
FROM LearningPlan p
JOIN p.tasks t
WHERE t.status = :done
```

Or `EXISTS` as shown earlier.

Key distinctions:

| Question | Expression |
| --- | --- |
| How many tasks? | `SIZE(p.tasks)` |
| Are there any tasks? | `p.tasks IS NOT EMPTY` |
| Is a specific task in the plan? | `:task MEMBER OF p.tasks` |
| What is the task at index 2? | `JOIN p.tasks t WHERE INDEX(t) = 2` |
| Is there a DONE task? | `JOIN ... WHERE t.status = DONE` or `EXISTS` |
| How many DONE tasks? | `JOIN/COUNT` or COUNT subquery |
| Fetch each task's title | `JOIN p.tasks t SELECT t.title` |

Do not use `SIZE` to access element fields, nor `INDEX` to count the whole collection.

## 15. INDEX and Element Count Do Not Always Share One Business Rule

Suppose a plan has 3 tasks:

```text
index 0 -> Task A
index 1 -> Task B
index 2 -> Task C
```

Then:

```jpql
SIZE(p.tasks) = 3
```

and the largest index is 2.

However, do not write business logic assuming **the last Task always has `INDEX = SIZE - 1`** at every uncontrolled moment:

- The collection might be modified in memory before flushing.
- External SQL writes outside JPA could corrupt positions or create gaps.
- Queries may be affected by transaction isolation/auto-flush.
- The List could be reordered concurrently.
- Provider/database behavior can produce unexpected ordering under incorrect mappings.

In a valid, fully synchronized ordered List, positions normally run consecutively from 0 via `@OrderColumn`. Still, **index is a mutable ordering attribute**, not the task's identity rule.

### 15.1. Finding the Last Task in the List

One way to express it:

```jpql
SELECT t
FROM LearningPlan p
JOIN p.tasks t
WHERE p.id = :planId
  AND INDEX(t) = SIZE(p.tasks) - 1
```

Conceptually, this selects the last element in a valid ordered List. However, not every provider optimizes expressions combining INDEX and SIZE identically; if portability or performance is prioritized, query positions with `ORDER BY INDEX(t) DESC` and `setMaxResults(1)` in an appropriate context.

Remember to handle an empty List: no task exists at index -1, so the result will be empty.

### 15.2. Finding the First Element

```jpql
SELECT t
FROM LearningPlan p
JOIN p.tasks t
WHERE p.id = :planId
  AND INDEX(t) = 0
```

This query **does not** look at alphabetical order or creation time; it gets the element at the start of the persisted List.

## 16. Empty Collections and Three-Valued Logic

Several JPQL expressions obey SQL null/unknown logic. This matters especially with nullable parameters or LEFT JOINs.

Example:

```jpql
SELECT p
FROM LearningPlan p
LEFT JOIN p.tasks t
WHERE t.status <> :done
```

This query does not mean "plans with no DONE tasks". For a plan with no tasks, `t` can be null; `t.status <> :done` does not evaluate to TRUE. For a plan with both TODO and DONE, a single TODO row makes the plan appear even though it also has DONE tasks.

For the exact question **"has no DONE tasks"**, use:

```jpql
SELECT p
FROM LearningPlan p
WHERE NOT EXISTS (
    SELECT t.id FROM PlanTask t
    WHERE t.plan = p
      AND t.status = :done
)
```

For **"has no tasks at all"**, use:

```jpql
WHERE p.tasks IS EMPTY
```

### 16.1. MEMBER OF with Null

If you call:

```java
query.setParameter("skill", null);
```

with `:skill MEMBER OF p.skills`, the outcome depends on null/unknown expression rules and should not be assumed equivalent to membership of an empty string.

Applications should normalize/validate parameters:

```java
if (skill == null || skill.isBlank()) {
    throw new IllegalArgumentException("Skill is required");
}
```

This avoids tying search behavior to edge cases with no clear business obligation.

## 17. Querying Maps: Key Existence, Value Equality, and Entry Count

Suppose settings has `level → advanced` and `language → vi`.

Find plans with setting key `language`:

```jpql
SELECT DISTINCT p
FROM LearningPlan p
JOIN p.settings s
WHERE KEY(s) = :key
```

Find plans with exact key/value pair:

```jpql
SELECT DISTINCT p
FROM LearningPlan p
JOIN p.settings s
WHERE KEY(s) = :key
  AND VALUE(s) = :value
```

Fetch all keys/values of a plan:

```jpql
SELECT KEY(s), VALUE(s)
FROM LearningPlan p
JOIN p.settings s
WHERE p.id = :planId
```

Do not confuse `KEY(s)` with `INDEX(s)`:

- `KEY` is for Map entries.
- `INDEX` is for ordered List elements.
- `SIZE` returns element/entry count on a collection path per mapping.
- `MEMBER OF` is not the general way to check Map keys; joining the Map and using `KEY` is clearest.

### 17.1. Map Entries with Null Values

When `setting_value` is nullable, querying:

```jpql
WHERE VALUE(s) = :value
```

does not use equality to match null. To find entries with null values, use:

```jpql
SELECT p
FROM LearningPlan p
JOIN p.settings s
WHERE VALUE(s) IS NULL
```

Distinguish **a Map lacking a key** from **a Map having the key with a null value**. To distinguish them specifically, filter with `KEY(s) = :key` and inspect `VALUE(s)`; do not infer from a null equality check.

## 18. Criteria API Equivalents for SIZE and INDEX

JPQL suits many string-based queries. When building type-checked queries from APIs or dynamic filters, the JPA Criteria API offers corresponding constructs.

### 18.1. CriteriaBuilder.size

Example constructing a query selecting plans with at least three tasks:

```java
import jakarta.persistence.criteria.CriteriaBuilder;
import jakarta.persistence.criteria.CriteriaQuery;
import jakarta.persistence.criteria.Root;

CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<LearningPlan> cq =
    cb.createQuery(LearningPlan.class);

Root<LearningPlan> plan = cq.from(LearningPlan.class);

cq.select(plan)
  .where(cb.ge(cb.size(plan.get("tasks")), 3));

List<LearningPlan> results =
    em.createQuery(cq).getResultList();
```

This corresponds conceptually to:

```jpql
SELECT p
FROM LearningPlan p
WHERE SIZE(p.tasks) >= 3
```

In projects using static metamodels, `"tasks"` can be replaced with the metamodel attribute to prevent string typo bugs. Criteria API generics may require explicit typing depending on JPA/compiler version for complex mappings.

### 18.2. CriteriaBuilder.isEmpty and isNotEmpty

Idea:

```java
cq.select(plan)
  .where(cb.isEmpty(plan.get("tasks")));
```

corresponds to:

```jpql
WHERE p.tasks IS EMPTY
```

Similarly, `cb.isNotEmpty(...)` for `IS NOT EMPTY`.

### 18.3. CriteriaBuilder.isMember

```java
cq.select(plan)
  .where(cb.isMember("JPA", plan.get("skills")));
```

corresponds to:

```jpql
WHERE 'JPA' MEMBER OF p.skills
```

For dynamic parameters, create a `ParameterExpression<String>` and pass it with `setParameter` instead of hardcoding.

### 18.4. ListJoin.index()

In the Criteria API, `ListJoin` provides `index()`:

```java
import jakarta.persistence.criteria.CriteriaQuery;
import jakarta.persistence.criteria.CriteriaBuilder;
import jakarta.persistence.criteria.ListJoin;
import jakarta.persistence.criteria.Root;
import jakarta.persistence.Tuple;

CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Tuple> cq = cb.createTupleQuery();

Root<LearningPlan> plan = cq.from(LearningPlan.class);
ListJoin<LearningPlan, PlanTask> task =
    plan.joinList("tasks");

cq.multiselect(
      task.alias("task"),
      task.index().alias("position")
  )
  .where(cb.equal(plan.get("id"), 10L))
  .orderBy(cb.asc(task.index()));

List<Tuple> rows = em.createQuery(cq).getResultList();
```

This is the Criteria version of:

```jpql
SELECT t, INDEX(t)
FROM LearningPlan p
JOIN p.tasks t
WHERE p.id = 10
ORDER BY INDEX(t)
```

For this to work, the List needs mapping with positional semantics such as `@OrderColumn`.

### 18.5. MapJoin.key/value/entry

The Criteria API also supports `MapJoin` for Map associations/element collections. Idea:

```java
var settingsJoin = plan.joinMap("settings");

cq.multiselect(
    settingsJoin.key(),
    settingsJoin.value()
);
```

This illustrates **how to construct the expression**. When integrating into a concrete CriteriaQuery, align result types and aliases with `multiselect`. Do not use `ListJoin.index()` to read Map keys.

## 19. Auto-Flush and Mutating Collection State

A frequent question:

> If we just called `plan.getTasks().add(task)` inside a transaction, does `SIZE(p.tasks)` immediately count the new element?

The answer depends on **persistent state and flush mode**, not just looking at the Java List.

Example:

```java
LearningPlan plan = em.find(LearningPlan.class, 10L);

plan.addTask(new PlanTask("Criteria API"));

Integer count = em.createQuery(
        "SELECT SIZE(p.tasks) FROM LearningPlan p " +
        "WHERE p.id = :id",
        Integer.class
    )
    .setParameter("id", 10L)
    .getSingleResult();
```

If the query runs in a transaction with `FlushModeType.AUTO`, the provider may need to flush relevant changes to ensure query semantics conform to the JPA contract. The count can then include the new task, provided cascade persist and synchronization succeed validly.

If unflushed or using detached entities/improper transactions, do not assume the query automatically reflects changes sitting solely in Java memory.

**Distinguish:**

- `plan.getTasks().size()`: size of the Java collection on the object held by the application, which may trigger lazy loading.
- `SELECT SIZE(p.tasks)`: size per persistent collection semantics evaluated by a JPA query; may execute SQL and depends on flush/isolation.
- `SELECT COUNT(t) FROM ... JOIN ...`: an aggregate expression over joined query rows.

Do not use these two numbers as a synchronization check without understanding transactions and auto-flush.

## 20. FetchType.LAZY and N+1

The `tasks` collection in our example has:

```java
@OneToMany(fetch = FetchType.LAZY, ...)
private List<PlanTask> tasks;
```

If you do:

```java
List<LearningPlan> plans = em.createQuery(
    "SELECT p FROM LearningPlan p",
    LearningPlan.class
).getResultList();

for (LearningPlan plan : plans) {
    System.out.println(plan.getTasks().size());
}
```

the provider may have to issue extra queries for uninitialized collections, depending on optimizations, caches, and provider. With many plans, **N+1** risk arises.

If only counts are needed, direct projection:

```jpql
SELECT p.id, SIZE(p.tasks)
FROM LearningPlan p
```

usually expresses the requirement better than loading entities and iterating collections in Java.

However, **there is no guarantee every SIZE usage produces only one SQL query on every provider**; inspect real SQL when optimization is a priority.

### 20.1. SIZE Is Not JOIN FETCH

`SIZE(p.tasks)` returns a count; it **does not ask the provider to load all tasks into the managed LearningPlan's collection**.

`JOIN FETCH p.tasks` instead loads the association, pulling in PlanTasks and potentially generating multiple SQL rows per plan.

If a screen actually needs the list of tasks with titles and statuses, fetch join or a DTO query may be suitable. If only a number is needed, `SIZE`/COUNT aggregate is usually better.

### 20.2. Do Not Use Collection Fetch Join Just to Count

A query:

```jpql
SELECT DISTINCT p
FROM LearningPlan p
LEFT JOIN FETCH p.tasks
```

aims to load tasks, not perform a lightweight count. With many plans and tasks, memory/SQL overhead can be high.

**Choose query style by what data needs to be returned**, not out of habit using fetch join to dodge every lazy issue.

## 21. INDEX, ORDER BY, and Pagination

Suppose you need to read the first 10 tasks in a plan, preserving the order configured via `@OrderColumn`:

```jpql
SELECT t
FROM LearningPlan p
JOIN p.tasks t
WHERE p.id = :planId
ORDER BY INDEX(t)
```

Java:

```java
List<PlanTask> firstTen = em.createQuery(
        "SELECT t FROM LearningPlan p " +
        "JOIN p.tasks t " +
        "WHERE p.id = :id " +
        "ORDER BY INDEX(t)",
        PlanTask.class
    )
    .setParameter("id", planId)
    .setFirstResult(0)
    .setMaxResults(10)
    .getResultList();
```

Here `SELECT t` selects **PlanTask**, so each result is a List element rather than duplicated root plans. Paginating by task makes more sense than fetch-joining many parents' collections and applying LIMIT to parents.

### 21.1. If a Fixed Position Range Is Needed

```jpql
SELECT t
FROM LearningPlan p
JOIN p.tasks t
WHERE p.id = :planId
  AND INDEX(t) BETWEEN :start AND :end
ORDER BY INDEX(t)
```

For positions 10 through 19, the query requests elements whose index falls in that range.

This differs from offset pagination if the List has abnormal gaps or concurrent mutations. When reorders occur, two paginated requests can observe shifted elements; design consistency/locking if business rules demand a stable ordering snapshot.

### 21.2. Do Not Use Position as a REST API Identifier

An endpoint:

```text
GET /plans/10/tasks/2
```

may be read as fetching the task at **position=2**, yet if someone reorders, the URL stops pointing to the same task. If clients need a stable resource identifier, use:

```text
GET /tasks/103
```

and optionally include `position` in the DTO. `INDEX` belongs to **display order at query time**, not entity identity.

## 22. Multi-Condition Example: Plans Satisfying All Criteria

A search screen lets users filter plans by:

- At least `minimumTasks` tasks.
- Containing skill `requiredSkill`.
- Having `level = "advanced"`.
- Having no DONE tasks.

The query can be:

```jpql
SELECT DISTINCT p
FROM LearningPlan p
JOIN p.settings s
WHERE SIZE(p.tasks) >= :minimumTasks
  AND :requiredSkill MEMBER OF p.skills
  AND KEY(s) = :settingKey
  AND VALUE(s) = :settingValue
  AND NOT EXISTS (
      SELECT t.id
      FROM PlanTask t
      WHERE t.plan = p
        AND t.status = :done
  )
```

Java:

```java
List<LearningPlan> matching = em.createQuery(
        "SELECT DISTINCT p FROM LearningPlan p " +
        "JOIN p.settings s " +
        "WHERE SIZE(p.tasks) >= :minimumTasks " +
        "AND :requiredSkill MEMBER OF p.skills " +
        "AND KEY(s) = :settingKey " +
        "AND VALUE(s) = :settingValue " +
        "AND NOT EXISTS (" +
        " SELECT t.id FROM PlanTask t " +
        " WHERE t.plan = p AND t.status = :done)",
        LearningPlan.class
    )
    .setParameter("minimumTasks", 3)
    .setParameter("requiredSkill", "JPA")
    .setParameter("settingKey", "level")
    .setParameter("settingValue", "advanced")
    .setParameter("done", PlanTask.Status.DONE)
    .getResultList();
```

Reading the query:

1. `JOIN p.settings s` introduces an alias to check a key/value pair.
2. `SIZE(p.tasks) >= :minimumTasks` filters by total task count.
3. `:requiredSkill MEMBER OF p.skills` checks membership in the value Set.
4. `NOT EXISTS` excludes plans with DONE tasks.
5. `DISTINCT p` states the intent to return each plan once if joins generate multiple rows.

**You are not forced to rewrite everything as JOINs.** Combining SIZE, MEMBER OF, KEY/VALUE, and EXISTS often expresses each business condition more cleanly.

## 23. Common Syntax Mistakes

### Mistake 1 — Calling Java Methods in JPQL

```jpql
-- Wrong:
WHERE p.tasks.size() >= 3
```

Use:

```jpql
WHERE SIZE(p.tasks) >= 3
```

### Mistake 2 — Using SIZE to Get Position

```jpql
-- Wrong idea: SIZE is count, not task index.
WHERE SIZE(t) = 0
```

Use `INDEX(t)` on the alias of an element joined from an ordered List.

### Mistake 3 — Using INDEX on the Whole Collection Path

```jpql
-- Wrong:
WHERE INDEX(p.tasks) = 2
```

Use:

```jpql
JOIN p.tasks t
WHERE INDEX(t) = 2
```

### Mistake 4 — Using INDEX on a Set

```jpql
-- Invalid for collection type:
SELECT INDEX(s)
FROM LearningPlan p JOIN p.skills s
```

`skills` is a Set; it has no 0-based position stored via `@OrderColumn`.

### Mistake 5 — Using @OrderBy and Assuming INDEX Will Work

`@OrderBy("title ASC")` sorts by field. `INDEX` requires an ordered List position with suitable mapping, typically `@OrderColumn`.

### Mistake 6 — Using MEMBER OF on a Non-Collection Attribute

```jpql
-- name is a basic String, not a collection:
WHERE :name MEMBER OF p.name
```

`MEMBER OF` must be applied to a collection-valued path.

### Mistake 7 — Using MEMBER OF to Check Map Keys

For Maps, use `JOIN p.settings s WHERE KEY(s) = :key`; do not treat `MEMBER OF` as a generic Map key-value check.

### Mistake 8 — Using INDEX Instead of Map KEY

`KEY(s)` is for Map keys. `INDEX(s)` is for List element positions.

### Mistake 9 — Using p.tasks.status

`p.tasks` is a collection; you cannot traverse directly to an arbitrary task's field. Use `JOIN p.tasks t WHERE t.status = :status` or EXISTS.

### Mistake 10 — Using SIZE to Count Only DONE Tasks

`SIZE(p.tasks)` counts all tasks; it accepts no `status = DONE` condition. Use COUNT with join/subquery or EXISTS per business needs.

### Mistake 11 — Using INNER JOIN Expecting Empty Parents in Statistics

`JOIN p.tasks t` drops plans without tasks. To include 0s, use `LEFT JOIN` with `COUNT(t)` or directly `SIZE(p.tasks)`.

### Mistake 12 — LEFT JOIN + WHERE Accidentally Turning Counts into Parents-with-Children Only

`LEFT JOIN p.tasks t WHERE t.status = :done` excludes plans without DONE tasks. To preserve 0-count plans, move the status condition to `ON`.

### Mistake 13 — Joining Two Collections and Multiplying COUNT

A plan with 3 tasks and 2 skills produces up to 6 matching join rows. Calling `COUNT(t)` without DISTINCT or redesigning the query yields wrong counts.

### Mistake 14 — Treating INDEX as an Immutable ID

Reordering the List changes index without changing `@Id`. Never use index as a foreign key or stable resource ID.

### Mistake 15 — Thinking SIZE Never Emits Heavy SQL

Providers may need to count related rows, run correlated subqueries, or aggregate. On large datasets, inspect indexes and execution plans.

### Mistake 16 — Thinking SIZE Always Reflects Unmerged Detached Changes

JPQL queries current persistent/transactional state. Mutated detached Java collections do not sync automatically to the DB; use proper merge/update workflows and transactions.

### Mistake 17 — Using Fetch Join as a Way to Count Collections

`JOIN FETCH` aims to load related entities, not perform a lightweight count. Use `SIZE` or aggregates when only counts are needed.

### Mistake 18 — Ignoring Null Parameters

`MEMBER OF` and Map value comparisons obey null/unknown logic. Validate inputs or use `IS NULL` when null carries business meaning.

### Mistake 19 — Using SQL Table/Column Names in JPQL

`SIZE(plan_tasks)` is invalid if `plan_tasks` is a table name. JPQL uses `SIZE(p.tasks)` per mapped Java attributes.

### Mistake 20 — Guessing Provider SQL from a JPQL Expression

A `SIZE` query can be implemented via multiple SQL strategies. Do not hardcode assumptions about query counts or index usage without observing the actual provider.

## 24. Selection Table by Business Question

| Need | JPQL Expression to Consider | Notes |
| --- | --- | --- |
| Plan has at least N tasks | `SIZE(p.tasks) >= :n` | Counts entire collection. |
| Plan has no tasks | `p.tasks IS EMPTY` | Expresses emptiness directly. |
| Plan has at least one task | `p.tasks IS NOT EMPTY` | Exact count not needed. |
| Plan contains specific skill | `:skill MEMBER OF p.skills` | Basic value membership. |
| Plan does not contain skill | `:skill NOT MEMBER OF p.skills` | Validate null if needed. |
| Plan contains specific task entity | `:task MEMBER OF p.tasks` | Entity parameter with valid identity. |
| Task at index 2 | `JOIN p.tasks t WHERE INDEX(t) = 2` | Requires ordered List mapping. |
| Get task index and title | `SELECT INDEX(t), t.title` | 0-based index. |
| Filter Map by key | `JOIN p.settings s WHERE KEY(s) = :key` | Do not use INDEX. |
| Filter Map by key + value | `KEY(s) = :k AND VALUE(s) = :v` | Use same entry alias. |
| Query all Map entries | `SELECT ENTRY(s)` or KEY/VALUE | Choose suitable projection. |
| Count DONE tasks | `LEFT JOIN ... ON ... COUNT(t)` | SIZE takes no status predicate. |
| Find plans with DONE task | `EXISTS(...)` or JOIN DISTINCT | Asks existence, no count needed. |
| Find plans without DONE task | `NOT EXISTS(...)` | Differs from IS EMPTY. |
| Count tasks for all plans including 0 | `SIZE(p.tasks)` or LEFT JOIN COUNT | Mind GROUP BY when aggregating. |
| Load all tasks with plan | Controlled `JOIN FETCH` | Do not use when only counting. |
| Paginate ordered tasks | `SELECT t ... ORDER BY INDEX(t)` | Do not paginate root over collection fetch join. |

## 25. Practice Scenarios

### Exercise 1 — Plans with 3 or More Tasks

Write JPQL finding LearningPlans with at least 3 tasks.

**Answer:**

```jpql
SELECT p
FROM LearningPlan p
WHERE SIZE(p.tasks) >= 3
```

Per the sample data: #10 and #40.

### Exercise 2 — Empty Plans

Find plans without tasks.

**Answer:**

```jpql
SELECT p
FROM LearningPlan p
WHERE p.tasks IS EMPTY
```

`SIZE(p.tasks) = 0` can also be used if expressing the condition numerically.

### Exercise 3 — Task at Second Position

Plan #10 has tasks at indices 0, 1, 2. Find the task at the second position in user-facing numbering.

**Answer:**

```jpql
SELECT t
FROM LearningPlan p JOIN p.tasks t
WHERE p.id = 10
  AND INDEX(t) = 1
```

Result: Task#102 JPQL. The second position for users is **index 1**, not 2.

### Exercise 4 — Plans Containing Skill Java

```jpql
SELECT p
FROM LearningPlan p
WHERE :skill MEMBER OF p.skills
```

With `:skill = "Java"`: #10 and #20.

### Exercise 5 — Plans with Level Advanced

```jpql
SELECT DISTINCT p
FROM LearningPlan p
JOIN p.settings s
WHERE KEY(s) = 'level'
  AND VALUE(s) = 'advanced'
```

Result: #10 and #40.

### Exercise 6 — Count Tasks per Plan

```jpql
SELECT p.id, SIZE(p.tasks)
FROM LearningPlan p
ORDER BY p.id
```

Result: (10,3), (20,2), (30,0), (40,4).

### Exercise 7 — Why Is COUNT(t) Wrong When Also Joining Skills?

```jpql
SELECT p.id, COUNT(t)
FROM LearningPlan p
JOIN p.tasks t
JOIN p.skills s
GROUP BY p.id
```

**Explanation:** A task repeats for every skill of the same plan; `COUNT(t)` counts join rows instead of unique tasks. Use `COUNT(DISTINCT t)` or a more suitable query; note plans without skills are dropped by INNER JOIN.

### Exercise 8 — Plans Without DONE Tasks

```jpql
SELECT p
FROM LearningPlan p
WHERE NOT EXISTS (
    SELECT t.id
    FROM PlanTask t
    WHERE t.plan = p
      AND t.status = :done
)
```

This asks about **element status**, and cannot be replaced by `SIZE(p.tasks) = 0`.

### Exercise 9 — Print All Tasks in Order

```jpql
SELECT INDEX(t), t.title
FROM LearningPlan p
JOIN p.tasks t
WHERE p.id = :planId
ORDER BY INDEX(t)
```

For plan #10: (0, Mapping), (1, JPQL), (2, Transactions).

### Exercise 10 — Moving Last Task to First

Java:

```java
LearningPlan plan = em.find(LearningPlan.class, 10L);
PlanTask last = plan.getTasks().remove(2);
plan.getTasks().add(0, last);
```

**Question:** After a valid flush, what is `INDEX(t)` of the former last task?

**Explanation:** That task moves from index 2 to index 0. Its `@Id` does not change.

### Exercise 11 — Checking a Map Entry with a Null Value

```jpql
SELECT p
FROM LearningPlan p
JOIN p.settings s
WHERE KEY(s) = :key
  AND VALUE(s) IS NULL
```

**Explanation:** The query finds an entry that truly has the matching key and a null value, unlike a plan lacking the key entirely.

### Exercise 12 — Choosing a More Effective Check

The business only needs to know whether a plan has at least one task.

**Hint:** `p.tasks IS NOT EMPTY` expresses this more clearly than exact counting. `SIZE(p.tasks) > 0` also works; measure query plans if performance is critical.

## 26. Self-Check Questions

**1. Are `SIZE(p.tasks)` and `plan.getTasks().size()` the same operation?**

No. One is a JPQL expression evaluated by the provider against persistent state/database; the other is a Java collection call that may trigger lazy loading and see unsynchronized in-memory changes.

**2. What does `SIZE` return if a collection is empty?**

0.

**3. To find plans with an empty collection, which expression is clearest?**

`p.tasks IS EMPTY`.

**4. Does `INDEX(t)` apply to the `p.tasks` collection or the alias `t`?**

It applies to the **List element** alias created by `JOIN p.tasks t`.

**5. What is the index of the first element?**

0.

**6. When can `INDEX` be used portably?**

When the collection is an ordered List with persisted ordering, typically via `@OrderColumn`; do not use on Set or Map.

**7. Does `@OrderBy` replace `@OrderColumn` to create queryable positions with INDEX?**

No. `@OrderBy` describes ordering by attribute, whereas `@OrderColumn` persists List positions.

**8. How does `MEMBER OF` differ from `SIZE`?**

MEMBER OF checks whether **a specific element** belongs to a collection; SIZE counts **total elements**.

**9. Which expression finds Plans with skill JPA?**

`:skill MEMBER OF p.skills`.

**10. To check a Map key, do you use `INDEX` or `KEY`?**

Use `KEY(mapAlias)` after joining the Map.

**11. What do you use to get a Map entry's value?**

`VALUE(mapAlias)`.

**12. Can `SIZE(p.tasks)` be used to count only DONE tasks?**

Not directly; you need COUNT/EXISTS/JOIN or a subquery filtered on status.

**13. Why is LEFT JOIN needed when counting children per parent and keeping parents with 0 children?**

INNER JOIN drops parents without children; LEFT JOIN keeps parents and `COUNT(childAlias)` returns 0 for unmatched rows.

**14. Why does COUNT go wrong when joining both tasks and skills simultaneously?**

The collections can form a Cartesian product of join rows, causing a single task to be counted multiple times.

**15. Must the whole collection be fetched to use SIZE in JPQL?**

No, that is not SIZE's purpose; it can be processed in the database without instantiating every child entity in Java.

**16. If a List is reordered, how do `INDEX(t)` and `Task.id` change?**

INDEX changes according to position; entity ID remains the durable identity.

**17. Should a query finding plans without DONE tasks use `IS EMPTY`?**

No, if plans can contain TODO tasks. `NOT EXISTS` with a DONE condition is accurate.

**18. What does `ENTRY(s)` mean?**

Retrieves the Map key/value entry in supported projections, distinct from `KEY(s)` or `VALUE(s)` individually.

**19. Why must null parameters be handled explicitly when using MEMBER OF?**

Because null/unknown semantics may not match normal search intent; validate inputs or define explicit rules.

**20. Why shouldn't List index be stored as a task's ID?**

Because indices change on additions/removals/reorders; the entity `@Id` is the independent identity.

## 27. Summary

**`SIZE`, `INDEX`, `IS EMPTY`, `MEMBER OF`, and Map expressions let JPQL ask questions directly about persistent collections**, without loading all elements into Java to filter, count, or check.

Remember their distinct roles:

- **`SIZE(p.tasks)`:** collection element count, usable in `SELECT` and comparisons.
- **`p.tasks IS EMPTY / IS NOT EMPTY`:** checks whether a collection is empty or non-empty.
- **`:x MEMBER OF p.skills`:** checks whether a specific value/entity belongs to a collection.
- **`INDEX(t)`:** **0-based** position of element `t` joined from a **List with `@OrderColumn`**; positions can change and are not entity IDs.
- **`KEY(s)`, `VALUE(s)`, `ENTRY(s)`:** accesses keys, values, or entries of a joined Map.
- **`JOIN + COUNT/EXISTS/GROUP BY`:** complementary tools when filtering by individual element conditions or computing complex aggregates.

Never confuse **`SIZE` with Java's `size()`**, **`INDEX` with `@Id`**, **`@OrderBy` with `@OrderColumn`**, or **`JOIN FETCH` with collection counting**. With multiple collection joins, always check for **row multiplication**, miscounts, N+1, and query costs.

Good query design starts from the business question: **count all, check empty, check element membership, pick a position, access Map keys, or filter by child conditions?** Each question has a fitting group of JPQL expressions. When collection models, transactions, and fetch plans are clearly designed, these expressions keep relational queries both accurate and maintainable.
