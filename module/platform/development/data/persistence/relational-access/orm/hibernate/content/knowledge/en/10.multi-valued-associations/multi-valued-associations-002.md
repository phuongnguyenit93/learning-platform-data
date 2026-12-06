# Unidirectional `@OneToMany` and Join Table vs. Join Column Options

In Hibernate and Jakarta Persistence, `@OneToMany` represents a relationship where **one parent entity has many child entities**. If the application only needs to navigate from parent to children, and the child entity does not need a back-reference to the parent, this is a **unidirectional association**.

There are two important ways to store a unidirectional `@OneToMany` in a relational database:

1. **Join table** (*join table/link table*): a third table containing foreign keys to the parent and child. This is the default mapping of Hibernate/Jakarta Persistence for unidirectional `@OneToMany` when no other option is specified.
2. **Foreign key column in the child table**: a column such as `project_id` residing directly in the child table; declared using `@JoinColumn` on the parent entity's collection.

Both approaches can express the same relationship in Java, yet differ in **DDL, constraints, number of executed SQL statements, and how links are modified**. Understanding this distinction helps avoid Hibernate generating unexpected intermediate tables, deleting and re-inserting many rows, or violating `NOT NULL` when persisting children.

## 1. What is unidirectional `@OneToMany`?

Suppose a project has many tasks:

```text
Project (id = 42)
  ├─ TaskItem (id = 101, title = "Design database")
  ├─ TaskItem (id = 102, title = "Write API")
  └─ TaskItem (id = 103, title = "Testing")
```

`TaskItem` is an **entity**, has an `@Id`, and can be queried/updated independently by identity. The `Project` entity holds the collection of tasks:

```java
@OneToMany
private Set<TaskItem> tasks = new HashSet<>();
```

However, `TaskItem` **does not declare**:

```java
@ManyToOne
private Project project;
```

Thus, the application can navigate from the parent:

```java
project.getTasks();
```

but has no reverse object relationship:

```java
task.getProject(); // Does not exist in the unidirectional model.
```

**Unidirectionality only describes navigability in Java.** The database can still store `task_items.project_id` as an FK to `projects.id`; the `TaskItem` entity does not need a Java `project` property for that column to exist.

### 1.1. Distinguishing from other collection types

| Mapping | Element kind | Own entity ID? | Meaning |
| --- | --- | --- | --- |
| `@OneToMany` | Child entity | Yes | One parent links to many child entities |
| `@ElementCollection` | Basic value or `@Embeddable` | No | Values belong to the owner |
| `@ManyToMany` | Entity on the other side | Yes | An element can be linked by multiple owners |
| `@OneToOne` | Another entity | Yes | One entity links to at most one entity on the other side |

A `List<String>` containing tags typically fits `@ElementCollection`. A `Set<TaskItem>` consisting of tasks with an `id` and entity lifecycle is `@OneToMany`. If a task must participate in multiple projects simultaneously, `@ManyToMany` or an association entity should be considered instead of forcing it into a one-to-many model.

## 2. Two different schemas for the same relationship

### Option A — Join table

```text
projects                      project_tasks                   task_items
+----+-----------+             +------------+---------+        +-----+------------+
| id | name      |             | project_id | task_id |        | id  | title      |
+----+-----------+             +------------+---------+        +-----+------------+
| 42 | Migration |------------>| 42         | 101     |------->| 101 | Design DB  |
|    |           |------------>| 42         | 102     |------->| 102 | Write API  |
|    |           |------------>| 42         | 103     |------->| 103 | Testing    |
+----+-----------+             +------------+---------+        +-----+------------+
                                  FK to       FK to
                                  projects    task_items
```

The relationship is represented in `project_tasks`. The `task_items` table does not need a `project_id` column.

### Option B — Direct FK in the child table

```text
projects                             task_items
+----+-----------+                   +-----+------------+------------+
| id | name      |                   | id  | title      | project_id |
+----+-----------+                   +-----+------------+------------+
| 42 | Migration |------------------>| 101 | Design DB  | 42         |
|    |           |------------------>| 102 | Write API  | 42         |
|    |           |------------------>| 103 | Testing    | 42         |
+----+-----------+                   +-----+------------+------------+
```

Each `TaskItem`'s `project_id` column references `Project.id`. No intermediate table is needed.

| Criterion | `@JoinTable` (join table) | `@JoinColumn` (FK on child) |
| --- | --- | --- |
| Where relationship is stored | Third table | Column in child table |
| Number of tables | 3 | 2 |
| What Hibernate usually chooses if only unidirectional `@OneToMany` is written | Default | Must be declared explicitly |
| Reading by parent | Join from link table to child | Look up directly by child FK |
| Removing relationship while keeping child entity | Delete link row | Set FK to `NULL` if allowed |
| Update cost | May delete/re-create many link rows | May issue extra `UPDATE` on child FK |
| Child can have no parent yet | No link row | `project_id` nullable |
| Constraint that each child belongs to at most one parent | `UNIQUE(child_id)` on link table | Each child row holds a single FK value |
| Need to store metadata on the link itself | Has link table but no entity managing it | May require redesign |

## 3. Child entity shared by both examples

The `TaskItem` class has no knowledge of the `Project` object:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.util.Objects;

@Entity
@Table(name = "task_items")
public class TaskItem {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "title", nullable = false, length = 200)
    private String title;

    protected TaskItem() {
        // No-argument constructor for Jakarta Persistence.
    }

    public TaskItem(String title) {
        this.title = Objects.requireNonNull(title);
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }

    public void rename(String title) {
        this.title = Objects.requireNonNull(title);
    }
}
```

This is an entity with its own primary key. It differs from an `@Embeddable` value inside `@ElementCollection` because it has an identity tracked by the persistence context and can exist as a distinct domain object.

## 4. Option A: Unidirectional `@OneToMany` using `@JoinTable`

If you only write `@OneToMany` on the collection without specifying `@JoinColumn`, Hibernate typically uses a **join table**. Declaring `@JoinTable` makes the table and column names explicit:

```java
import jakarta.persistence.CascadeType;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.JoinTable;
import jakarta.persistence.OneToMany;
import jakarta.persistence.Table;
import java.util.Collections;
import java.util.HashSet;
import java.util.Objects;
import java.util.Set;

@Entity
@Table(name = "projects")
public class Project {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "name", nullable = false, length = 150)
    private String name;

    @OneToMany(
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    @JoinTable(
        name = "project_tasks",
        joinColumns = @JoinColumn(name = "project_id"),
        inverseJoinColumns = @JoinColumn(
            name = "task_id",
            unique = true
        )
    )
    private Set<TaskItem> tasks = new HashSet<>();

    protected Project() {
    }

    public Project(String name) {
        this.name = Objects.requireNonNull(name);
    }

    public Long getId() {
        return id;
    }

    public Set<TaskItem> getTasks() {
        return Collections.unmodifiableSet(tasks);
    }

    public void addTask(TaskItem task) {
        tasks.add(Objects.requireNonNull(task));
    }

    public void removeTask(TaskItem task) {
        tasks.remove(task);
    }
}
```

Explanation:

- `@OneToMany` expresses a one-to-many multiplicity of **entities**.
- `@JoinTable(name = "project_tasks")` selects the intermediate table.
- `joinColumns` is the FK from the intermediate table **to `Project`'s table**.
- `inverseJoinColumns` is the FK from the intermediate table **to `TaskItem`'s table**.
- `unique = true` on `task_id` expresses that one task cannot be linked to two projects at the same time.
- `cascade = CascadeType.ALL` lets operations such as persist/remove from the parent propagate to the tasks.
- `orphanRemoval = true` requests deleting a child entity when it is detached from the owning relationship, suitable if the child's lifecycle depends on the parent.

**The choice of cascade and orphan removal here serves a specific domain**: a task exists only within a project. Do not copy this template verbatim if tasks have independent history/lifecycles or need to move between projects frequently.

### 4.1. Illustrative DDL

```sql
CREATE TABLE projects (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    name VARCHAR(150) NOT NULL
);

CREATE TABLE task_items (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    title VARCHAR(200) NOT NULL
);

CREATE TABLE project_tasks (
    project_id BIGINT NOT NULL,
    task_id BIGINT NOT NULL,

    CONSTRAINT pk_project_tasks
        PRIMARY KEY (project_id, task_id),

    CONSTRAINT uq_project_tasks_task
        UNIQUE (task_id),

    CONSTRAINT fk_project_tasks_project
        FOREIGN KEY (project_id) REFERENCES projects(id),

    CONSTRAINT fk_project_tasks_task
        FOREIGN KEY (task_id) REFERENCES task_items(id)
);
```

The DDL above is illustrated with modern PostgreSQL syntax; key generation syntax and constraint names may differ in other DBMSs. Hibernate's DDL generator may not produce **exact** identical constraint or index names; schemas should be managed with migrations in real deployed systems.

Two constraints are especially noteworthy:

```sql
PRIMARY KEY (project_id, task_id)
UNIQUE (task_id)
```

`PRIMARY KEY(project_id, task_id)` only prevents duplicating a single pair. **Without** `UNIQUE(task_id)`, the database would still accept:

```text
project_id  task_id
42          101
43          101   ← one task assigned to two projects
```

That breaks the one-to-many multiplicity in the model. `UNIQUE(task_id)` guarantees each task has at most one owner through the join table. With `@ManyToMany`, conversely, multiple rows sharing the same `task_id` with different `project_id`s can be valid data.

### 4.2. Persisting parent and children

Example using Jakarta Persistence with a resource-local transaction:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityTransaction;

EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    Project project = new Project("Migration");
    project.addTask(new TaskItem("Design database"));
    project.addTask(new TaskItem("Write API"));

    em.persist(project); // Cascades PERSIST down to children.

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
} finally {
    em.close();
}
```

Assuming the database assigns `Project.id = 42` and the two tasks receive IDs `101`, `102`, the data looks like:

```text
projects:
  (42, "Migration")

task_items:
  (101, "Design database")
  (102, "Write API")

project_tasks:
  (42, 101)
  (42, 102)
```

Conceptual SQL:

```sql
INSERT INTO projects(name) VALUES ('Migration');

INSERT INTO task_items(title) VALUES ('Design database');
INSERT INTO task_items(title) VALUES ('Write API');

INSERT INTO project_tasks(project_id, task_id) VALUES (42, 101);
INSERT INTO project_tasks(project_id, task_id) VALUES (42, 102);
```

This is **illustrative SQL**, not an executed log. SQL ordering, generated IDs, batching, and flush timing depend on Hibernate, the JDBC driver, the dialect, and configuration.

## 5. Why can removing a single child generate many SQL statements with a link table?

Suppose a project currently has tasks `101`, `102`, `103`. Within a transaction, the application removes task `102`:

```java
project.removeTask(task102);
```

Per examples in the Hibernate ORM User Guide, when flushing a unidirectional `@OneToMany` via a link table, Hibernate may execute:

```sql
DELETE FROM project_tasks
WHERE project_id = 42;

INSERT INTO project_tasks(project_id, task_id)
VALUES (42, 101);

INSERT INTO project_tasks(project_id, task_id)
VALUES (42, 103);

DELETE FROM task_items
WHERE id = 102;
```

With `orphanRemoval = true`, the removed task is also deleted from the entity table. What is surprising is that **a single remove in Java can delete all link rows of the project and re-insert the remaining links**. This is behavior Hibernate documents in unidirectional `@OneToMany` examples, though it does not mean every version, collection type, and mapping always emits those exact statements.

If a project has 500 tasks and one is removed, this strategy can produce many row changes in the intermediate table. Consequences include increased transaction log volume, index work, transaction duration, and locking impact. Therefore, when an association is updated frequently, observe the actual SQL rather than judging by the apparent simplicity of `tasks.remove(x)`.

### 5.1. If orphanRemoval is not enabled

Consider the mapping:

```java
@OneToMany(cascade = CascadeType.PERSIST)
@JoinTable(
    name = "project_tasks",
    joinColumns = @JoinColumn(name = "project_id"),
    inverseJoinColumns = @JoinColumn(name = "task_id", unique = true)
)
private Set<TaskItem> tasks = new HashSet<>();
```

When a task is removed from the collection, the **link** is no longer in `project_tasks`, but the `TaskItem` entity is **not automatically deleted** by the action of removing the relationship. The task row can exist independently in `task_items`.

You must separate:

- **Removing the association**: deleting the row from the link table.
- **Deleting the entity**: performing a `REMOVE` operation on the task, directly or via configured orphan removal/cascade.

For tasks with audit history, a separate lifecycle, or usage in other workflows, deleting the child entity outright may not be the right decision.

## 6. Option B: Unidirectional `@OneToMany` using `@JoinColumn`

If you want the FK to reside in the `task_items` table, **replace** the `@JoinTable` mapping on the `Project` entity with:

```java
@OneToMany(
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
@JoinColumn(
    name = "project_id",
    referencedColumnName = "id"
)
private Set<TaskItem> tasks = new HashSet<>();
```

This is an **alternative mapping**, not used simultaneously with `@JoinTable` on the same collection.

The annotation placement is easy to misread: `@JoinColumn` is placed **on `Project`'s collection field**, yet `project_id` is stored in **the child table** (`task_items`). Jakarta Persistence explicitly specifies the FK location for unidirectional OneToMany using foreign-key mapping.

### 6.1. Corresponding schema

```sql
CREATE TABLE projects (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    name VARCHAR(150) NOT NULL
);

CREATE TABLE task_items (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    project_id BIGINT,
    CONSTRAINT fk_task_items_project
        FOREIGN KEY (project_id) REFERENCES projects(id)
);
```

There is no `project_tasks` table anymore. To read the tasks of `Project(42)`:

```sql
SELECT t.id, t.title
FROM task_items t
WHERE t.project_id = 42;
```

The `TaskItem` class can still **omit a `project` property**. Unidirectional navigation in Java and physical FK placement in SQL are two independent characteristics.

### 6.2. Order of INSERT and FK UPDATE

A practical limitation of unidirectional `@OneToMany @JoinColumn` mapping is that Hibernate **may** generate SQL in two steps:

```sql
INSERT INTO projects(name) VALUES ('Migration');

INSERT INTO task_items(title) VALUES ('Write API');

UPDATE task_items
SET project_id = 42
WHERE id = 102;
```

Because the parent collection side manages the relationship, Hibernate may persist the child row first and then synchronize the FK column in an `UPDATE` operation.

This is **not a guarantee that every Hibernate version always emits `INSERT` then `UPDATE`**, but it is an important case to verify. If the database has:

```sql
project_id BIGINT NOT NULL
```

while the `INSERT INTO task_items` statement does not yet include `project_id`, the database can reject it **before Hibernate executes the UPDATE**.

Therefore:

1. Do not assume `@JoinColumn(nullable=false)` guarantees the provider will always include the FK in the same `INSERT` statement.
2. Observe the SQL with the exact Hibernate version, ID generation strategy, and DBMS you will deploy.
3. If the FK must be `NOT NULL` and the business logic always assigns a parent when creating a child, a **bidirectional `@ManyToOne` owning the FK** is often a strategy worth considering.
4. If children without a parent are acceptable, keep the FK nullable and define the behavior of that state clearly.

### 6.3. How can `nullable = false` be declared?

```java
@OneToMany(cascade = CascadeType.ALL, orphanRemoval = true)
@JoinColumn(name = "project_id", nullable = false)
private Set<TaskItem> tasks = new HashSet<>();
```

This attribute expresses the intended constraint for the FK column and can participate in DDL generation. However, **metadata does not automatically fix DML ordering**. Verify insert, remove, orphan deletion, and schema migrations with appropriate integration tests. Do not relax database constraints just to hide a lifecycle error without understanding the data consequences.

### 6.4. Removing a child when the FK is on the child table

If `orphanRemoval = false` and the application removes a task from the collection, Hibernate may need to issue:

```sql
UPDATE task_items
SET project_id = NULL
WHERE id = 102;
```

This is only valid if `project_id` **allows `NULL`**. If the FK is `NOT NULL`, you must choose another business model: delete the child when it leaves the owner, move the child to another owner, or change the mapping design.

When `orphanRemoval = true`, Hibernate must delete the child entity that became an orphan. Do not assert that the provider will always skip every intermediate FK UPDATE step across all versions; actual behavior is influenced by mapping and flush order.

## 7. Comparing operations across the two options

| Operation | Using join table | Using direct FK on child |
| --- | --- | --- |
| Create parent and multiple children | INSERT parent, children, and link rows | INSERT parent/children; may issue extra FK UPDATE |
| Load children by parent | JOIN through link table | Filter/join using FK on child |
| Remove child without deleting entity | Delete link in link table; may recreate remaining links | Set child's FK to NULL if allowed |
| Remove child with orphan removal | Remove link and delete child | Delete child, potentially with FK operations depending on provider |
| Delete parent and children | Delete links, children, and parent per cascade/lifecycle | Delete children and parent per cascade/lifecycle |
| Move child from A to B | Switch link, ensuring UNIQUE(child_id) | Change child's FK value |
| Add list ordering | Position column can live in link table | Position column can live in child table |
| Write optimization | May incur cost of recreating many link rows | May incur SQL FK UPDATEs, but needs no third table |

The rows in the table describe **logic or possible behaviors**, not a fixed statement count promise. Batching, insert ordering, schema generation, and collection semantics depend on Hibernate version and mapping.

## 8. “Owning side” in a unidirectional relationship

A unidirectional relationship is only declared on one side, so **the side declaring the relationship is the owning side**:

- `Project.tasks` owns the association when using `@OneToMany @JoinTable`.
- `Project.tasks` also owns the association when using unidirectional `@OneToMany @JoinColumn`, even though the FK physically resides in `task_items`.
- The `TaskItem` entity has no reverse association field and does not control the relationship through its own JPA mapping.

Therefore, you cannot simply deduce that “whichever table contains the FK always makes its corresponding entity the owning side”. That is **typically true for `@ManyToOne` in a bidirectional relationship**, but **not true in the unidirectional case with the FK on the child table**.

### 8.1. Do not use `mappedBy` when there is no reverse field

Wrong if `TaskItem` has no `project` property:

```java
@OneToMany(mappedBy = "project")
private Set<TaskItem> tasks;
```

`mappedBy = "project"` requires the `TaskItem` class to have a **Java property** named `project` describing the reverse relationship, typically:

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "project_id")
private Project project;
```

Once that field is added and `mappedBy` is used, the mapping becomes a **bidirectional** relationship, no longer a unidirectional example. The name in `mappedBy` is the Java property/field name, **not the SQL column name**.

## 9. The bidirectional option commonly used with FK in the child table

An alternative to unidirectional `@JoinColumn`:

```java
// In Project:
@OneToMany(
    mappedBy = "project",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private Set<TaskItem> tasks = new HashSet<>();

// In TaskItem:
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "project_id", nullable = false)
private Project project;
```

In this **bidirectional** mapping, `TaskItem`'s `@ManyToOne` side **owns the FK**. To keep the Java model consistent, the parent entity usually has helper methods:

```java
public void addTask(TaskItem task) {
    tasks.add(task);
    task.setProject(this);
}

public void removeTask(TaskItem task) {
    tasks.remove(task);
    task.setProject(null);
}
```

This is an **illustrative snippet**; to compile it needs a `setProject` method and complete classes/imports. With orphan removal, detaching a task can lead to entity deletion rather than keeping a row with `NULL` FK.

When the child directly manages `project_id`, Hibernate usually has enough information to include the FK in the child's SQL `INSERT` or `UPDATE` based on entity state. Removing a child does not necessarily recreate all link rows as in the unidirectional join table example.

However, a bidirectional association has a design cost: the application must synchronize **both `Project.tasks` and `TaskItem.project`** in memory. Choose based on navigation needs, lifecycle, and update volume.

## 10. Cascade and orphanRemoval are separate decisions

`@OneToMany` does not automatically persist all children by default. Cascade and orphan removal must be chosen according to the domain:

| Configuration | Effect |
| --- | --- |
| No cascade | Persisting/removing parent does not automatically do the same for children |
| `CascadeType.PERSIST` | Persisting parent can persist linked children |
| `CascadeType.MERGE` | Merging parent state can propagate down to children |
| `CascadeType.REMOVE` | Removing parent propagates down to children within the relationship |
| `CascadeType.ALL` | Includes PERSIST, MERGE, REMOVE, REFRESH, DETACH |
| `orphanRemoval = true` | Deletes child when detached from the owning relationship, per specification rules |

Three scenarios should be distinguished:

**Scenario A — Adding a new task:**

```java
project.addTask(new TaskItem("Create API"));
em.persist(project);
```

If the project is new and the mapping has `PERSIST` cascade, Hibernate can bring the new task into the persistent state alongside the parent.

**Scenario B — Removing a task:**

```java
project.removeTask(existingTask);
```

With `orphanRemoval=true`, the existing task may be `REMOVE`d. With `orphanRemoval=false`, only the association is removed, if the schema and lifecycle allow it.

**Scenario C — Deleting the whole project:**

```java
em.remove(project);
```

With cascade REMOVE/ALL, Hibernate can delete the associated tasks. If tasks must be retained for auditing, this configuration may be wrong for the business logic. `ON DELETE CASCADE` in the database is a separate mechanism, not synonymous with `CascadeType.REMOVE`.

Do not casually enable cascade from child back up to parent if switching to a bidirectional mapping; deleting a task should not unexpectedly delete the project.

### 10.1. New, managed, and detached child entities

Orphan removal is defined for relationships with dependent entities and has details according to entity state. A new unpersisted task may **not have a DB row to delete yet**. Detached entities are not automatically dirty-checked like managed entities. Understand state, flush, and transactions instead of assuming “removing from a Java collection immediately sends SQL”.

## 11. `Set`, `List`, ordering, and equality issues

### 11.1. Using `Set<TaskItem>`

`Set` is suitable when each object must not duplicate according to Java equality. However, `Set` uses `equals()` and `hashCode()`, while Hibernate manages entity identity by primary key.

If the ID is generated after persist, a `hashCode()` based on `id` can change from before having an ID to after receiving an ID. This can cause `HashSet.remove()`/`contains()` to behave unexpectedly.

In the small example, `TaskItem` does not override `equals/hashCode`. In a real application, choose a stable equality policy suitable for new/managed/detached entities that may come from different persistence contexts.

### 11.2. `List<TaskItem>` does not automatically guarantee database ordering

```java
@OneToMany
private List<TaskItem> tasks = new ArrayList<>();
```

A `List` has order in Java memory, but that order is **not necessarily preserved after reload** without declaring an appropriate ordering mapping. Hibernate may use different bag/list semantics depending on version and configuration.

If user-chosen order must be persisted durably, use `@OrderColumn`:

```java
@OneToMany(cascade = CascadeType.ALL, orphanRemoval = true)
@JoinTable(
    name = "project_tasks",
    joinColumns = @JoinColumn(name = "project_id"),
    inverseJoinColumns = @JoinColumn(name = "task_id", unique = true)
)
@OrderColumn(name = "task_position")
private List<TaskItem> tasks = new ArrayList<>();
```

When stored via a link table, the table can contain `task_position`:

```text
project_id | task_id | task_position
42         | 101     | 0
42         | 103     | 1
42         | 102     | 2
```

Adding, removing, or shifting positions in the middle of the list can lead to **updating the index of many rows**. With a direct FK on the child, the position column can be stored in the child table per the corresponding mapping.

### 11.3. `@OrderBy` differs from `@OrderColumn`

```java
@OneToMany
@OrderBy("title ASC")
private List<TaskItem> tasks = new ArrayList<>();
```

`@OrderBy` takes existing data and **sorts by `TaskItem.title`**; it does not store drag-and-drop ordering set by the user. `@OrderColumn` represents **element position**. Do not use both on the same collection as two mechanisms both defining order.

### 11.4. Duplicate elements and cardinality

`ArrayList` allows adding the same object twice, whereas `@OneToMany` means a child entity cannot have two owning links simultaneously. A join table schema with `UNIQUE(task_id)` does not allow the same `task_id` to appear in two rows. If the business requires multiple records assigning the same task with different roles or timestamps, there should be an **association entity** rather than relying on duplicates in a Java List.

## 12. Lazy loading and fetch plans

`@OneToMany` defaults to `FetchType.LAZY` in Jakarta Persistence. Hibernate usually manages the collection with a wrapper that can load only upon access:

```java
Project project = em.find(Project.class, 42L);

// The collection may not be loaded yet:
int count = project.getTasks().size();
```

Calling `size()` may cause Hibernate to execute SQL; whether SQL is emitted depends on whether the collection is already initialized, cache/fetch mode, and corresponding optimizations.

### 12.1. LazyInitializationException

```java
Project project;

EntityManager em = emf.createEntityManager();
try {
    project = em.find(Project.class, 42L);
} finally {
    em.close();
}

project.getTasks().size(); // May throw LazyInitializationException.
```

If the collection is still lazy and the session has closed, Hibernate no longer has a context to load it. A good approach is for the service to retrieve the needed data **within an appropriate transaction/persistence context**, then return a DTO or use a specific fetch plan. Do not enable `EAGER` on every association as a quick fix because it can increase data volume and query count.

### 12.2. JPQL `JOIN FETCH`

```java
Project project = em.createQuery(
        "select distinct p from Project p " +
        "left join fetch p.tasks " +
        "where p.id = :id",
        Project.class
    )
    .setParameter("id", 42L)
    .getSingleResult();
```

The query requests loading the tasks when fetching the project. With a join table Hibernate can join through the link table; with a direct FK, the SQL can join straight to `task_items`.

When fetching multiple collections in a single query, you can encounter **SQL row multiplication** or errors like `MultipleBagFetchException` in Hibernate if joining multiple bags. Paginating parents alongside a collection fetch also has limitations; design queries around the use case instead of join-fetching everything.

### 12.3. N+1 queries

```java
List<Project> projects = em.createQuery(
    "select p from Project p", Project.class
).getResultList();

for (Project p : projects) {
    System.out.println(p.getTasks().size());
}
```

If 100 projects result in 100 separate SELECTs when accessing the collection, that is the N+1 problem. Depending on the data, you can choose controlled fetch joins, entity graphs, batch fetching, or DTO queries. **Measure actual SQL and row counts** before changing fetch strategies.

## 13. JPQL when the child side has no `project`

Because `TaskItem` does not declare a reverse relationship, the following is invalid in JPQL:

```java
// Invalid if TaskItem has no Java property named project.
"select t from TaskItem t where t.project.id = :projectId"
```

Instead, navigate from `Project.tasks`:

```java
List<TaskItem> tasks = em.createQuery(
        "select t from Project p join p.tasks t " +
        "where p.id = :projectId",
        TaskItem.class
    )
    .setParameter("projectId", 42L)
    .getResultList();
```

This query works with **both `@JoinTable` and `@JoinColumn`**, because JPQL uses relationship metadata in the entity model.

A query finding projects that have a task with a specific title:

```java
List<Project> projects = em.createQuery(
        "select distinct p from Project p join p.tasks t " +
        "where t.title = :title",
        Project.class
    )
    .setParameter("title", "Write API")
    .getResultList();
```

In JPQL, Java entity/class and field names (`TaskItem`, `title`) are distinct from SQL table/column names (`task_items`, `title`). The provider translates them into SQL matching the schema.

## 14. Necessary constraints and indexes

### 14.1. With a join table

The schema typically needs:

```sql
PRIMARY KEY (project_id, task_id)
UNIQUE (task_id)
FOREIGN KEY (project_id) REFERENCES projects(id)
FOREIGN KEY (task_id) REFERENCES task_items(id)
```

Note that `UNIQUE(task_id)` protects the **at most one parent per child** multiplicity. A composite PK alone is not enough. An index starting with `project_id` can be helpful when loading all tasks of a project, depending on the DBMS.

### 14.2. With a direct FK

Schema:

```sql
task_items(
    id BIGINT PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    project_id BIGINT REFERENCES projects(id)
)
```

- **Do not place `UNIQUE(project_id)`**, as doing so restricts each project to at most one task, inadvertently turning the multiplicity into 1:1.
- If a task must belong to a project, you must address `NOT NULL` and persist SQL ordering.
- An index on `project_id` can be helpful when looking up tasks by project:

```sql
CREATE INDEX idx_task_items_project
ON task_items(project_id);
```

Depending on the DBMS, FKs may not automatically be indexed, so inspect query plans before deciding.

### 14.3. Annotations and database must stay consistent

`@JoinTable`, `@JoinColumn`, `unique`, and `nullable` can affect Hibernate-generated DDL, but do not guarantee the production database already has the corresponding constraints. If the schema is managed via Flyway/Liquibase, update migrations, reconcile entity mappings, and test actual write operations.

## 15. Transactions, `flush()`, and managed collections

When `Project` is managed, Hibernate can track collection changes:

```java
Project project = em.find(Project.class, 42L);
project.addTask(new TaskItem("Write documentation"));
em.flush();
```

If `cascade = PERSIST` or `ALL`, the new task can be brought into the persistence context when Hibernate processes the change. If cascade is not configured, the application needs to manage the task's state explicitly; do not assume merely adding to a collection will persist a transient entity.

`flush()` synchronizes changes with the database, **it is not a commit**. The transaction can still roll back afterward. FK, UNIQUE, NOT NULL, or orphan deletion errors often only surface at flush or commit.

### 15.1. Do not arbitrarily replace the entire collection field on a managed entity

In the example:

```java
private Set<TaskItem> tasks = new HashSet<>();
```

When an entity is managed, Hibernate may use a collection wrapper for dirty-checking. Replacing the field with a `new HashSet<>()` arbitrarily can break the link with the wrapper, emit excessive SQL, or cause errors with orphan removal mappings.

Provide methods such as:

```java
public void addTask(TaskItem task) {
    tasks.add(Objects.requireNonNull(task));
}

public void removeTask(TaskItem task) {
    tasks.remove(task);
}
```

If you need to replace the entire collection, design an operation that **modifies the contents of the current managed collection**, or be explicit about merge/lifecycle, instead of dropping a brand-new collection object into the field.

### 15.2. Detached entities and merge

When closing the `EntityManager`, the project becomes detached. Mutating the collection afterward **does not automatically emit SQL**. When calling:

```java
Project managed = em.merge(detachedProject);
```

`merge()` returns a **managed** copy, while the passed-in object remains detached. Merging an old collection can overwrite newer changes from another request. For APIs updating individual tasks, it is usually better to load the current project in a transaction and apply delta add/remove operations, while using optimistic locking if the business requires it.

### 15.3. `@Version` and concurrency

```java
@Version
private long version;
```

This can help Hibernate detect entity update conflicts; for collections managed by the owner, version increments and conflict handling depend on the mapping and update path. Native SQL or bulk JPQL may not follow the ORM lifecycle. If multiple requests add/remove tasks concurrently, design and test concurrency on the real use case.

## 16. When is unidirectional a reasonable choice?

### 16.1. Choose a join table when

- The schema already has a join table and you do not want to modify the child table.
- Children can exist independently without a parent, since a task may not appear in the join table yet.
- The collection is small, changes infrequently, and the cost of maintaining the link table is acceptable.
- You want links separated from child rows, without yet needing separate metadata/lifecycle on the link itself.

Do not pick a join table just for fewer annotations on very large or frequently updated collections; examine the cost of deleting/re-inserting link rows.

### 16.2. Choose a direct FK when

- The schema naturally already has `task_items.project_id`.
- You want to avoid a third table and read tasks by parent efficiently.
- A task belongs to at most one project at a time.
- You have verified Hibernate emits SQL compatible with `nullable`, `orphanRemoval`, generated IDs, and the schema.

If **the FK must be NOT NULL from the moment of INSERT**, or links must be updated frequently, evaluate a bidirectional relationship with `@ManyToOne` owning the FK.

### 16.3. Choose a bidirectional relationship when

- The child genuinely needs to know its parent (`task.getProject()`).
- Adding/removing/moving children happens frequently.
- You need to query directly from child by parent.
- You want Hibernate to control the FK directly in the child's state to avoid extra association operations.

The cost of a bidirectional association is having to synchronize both sides in Java and keeping helper methods correct.

## 17. What if the join table has business metadata?

An association may carry additional information:

```text
project_id
task_id
assigned_at
assigned_by
assignment_status
display_order
```

In that case, you can create an **association entity** (`ProjectAssignment`) instead of an implicit link table inside `@OneToMany`:

```java
@Entity
public class ProjectAssignment {

    @Id
    @GeneratedValue
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    private Project project;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    private TaskItem task;

    private Instant assignedAt;
}
```

This illustrative snippet needs imports, constructors, getters, and table/column mappings to become a complete class. On the `Project` side you can use:

```java
@OneToMany(mappedBy = "project")
private List<ProjectAssignment> assignments;
```

Each **link** now has its own ID/lifecycle. This is a different model from unidirectional `@OneToMany`; it fits when assignment state has independent meaning or a task is used by multiple projects in different roles.

## 18. Migrating between the two storage styles

If you currently have:

```text
projects + task_items + project_tasks
```

and want to switch to:

```text
projects + task_items(project_id)
```

you cannot just change annotations; data migration is required:

1. Check if any task is linked to **more than one** project. If so, the relationship cannot move directly into a single FK column.
2. Add `project_id` to `task_items`, initially nullable for backfilling.
3. Copy each `(project_id, task_id)` from the link table into the FK column of the child table.
4. Decide how to handle tasks with no link; can they stay `NULL` or must an owner be assigned?
5. Add FK/index and `NOT NULL` once data and the new write path satisfy them.
6. Update mappings and queries in the application, ensuring no two conflicting relationship write paths exist.
7. Drop the link table only after the new code runs stably and a rollback plan is in place.

The reverse direction likewise requires creating the join table, backfilling from `task_items.project_id`, and migrating the appropriate constraints.

During rolling deployments, account for the window where old and new code run simultaneously. Do not drop tables/columns still used by the old version without a compatibility plan.

## 19. Common errors and how to identify them

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Hibernate creates an unexpected `project_tasks` table | Default unidirectional `@OneToMany` used | Specify `@JoinTable` to control it or `@JoinColumn` for child FK |
| `@JoinColumn` on `Project` but no new column in `projects` | FK of unidirectional OneToMany resides in the **target table** | Check `task_items.project_id` |
| Task INSERT fails with `project_id NOT NULL` | Hibernate may insert child before updating FK | Inspect actual SQL; consider bidirectional `@ManyToOne` |
| Removing one task triggers many link DELETE/INSERTs | Hibernate syncs collection by recreating link rows | Measure workload; consider direct FK or bidirectional |
| One task appears in two projects | Link table lacks UNIQUE(task_id), or domain is actually ManyToMany | Add constraint and pick proper cardinality |
| `mappedBy` points to nonexistent field | Child lacks reverse association property | Remove `mappedBy` for unidirectional or add `@ManyToOne` for bidirectional |
| Task removed but child row still exists | Only association removed, no orphan removal | Decide between unlinking vs. deleting |
| Deleting project wipes tasks | Cascade REMOVE/ALL, orphanRemoval, or database cascade | Redesign lifecycle and deletion rules |
| FK NULL disallowed on unlink | Child table uses NOT NULL without deleting child | Choose delete/reparent or adjust business schema |
| LazyInitializationException returning API response | LAZY collection accessed after session closes | Fetch inside service/transaction and map to DTO |
| List order changes after reload | Missing persistent ordering | Use `@OrderColumn` or `@OrderBy` appropriately |
| Removing element from Set fails | Unstable equals/hashCode or object identity | Review entity identity and lifecycle |
| Merging collection loses recent updates | Stale detached state overwrites whole collection | Load managed entity and apply delta operations |
| Annotation changed but data is wrong | Schema/data not migrated | Create migration, backfill, and sync constraints |

## 20. Self-check through scenarios

### Exercise 1: How is the relationship stored by default?

```java
@Entity
class Project {
    @Id
    Long id;

    @OneToMany
    List<TaskItem> tasks;
}
```

`TaskItem` has no `project`, and `@JoinColumn` is not declared. Where does Hibernate typically store the relationship?

**Answer:** In a **join table** between Project and TaskItem. Table/column names are derived from default rules and the naming strategy if not explicitly declared.

### Exercise 2: Where is the FK?

```java
@OneToMany
@JoinColumn(name = "project_id")
private Set<TaskItem> tasks;
```

**Answer:** In **TaskItem**'s table, not Project's table. `@JoinColumn` is placed on the parent's collection to control the unidirectional relationship.

### Exercise 3: Why must task_id be UNIQUE?

The link table contains `(project_id=42, task_id=101)` and `(project_id=43, task_id=101)`. What is wrong?

**Answer:** One task has two owners; this does not fit a 1:N relationship. `UNIQUE(task_id)` prevents this situation; if the business genuinely needs sharing, a different model should be used.

### Exercise 4: Does removing a task delete the task?

The mapping has no `orphanRemoval`. Call `project.removeTask(task)`, then commit. Is the task `DELETE`d from `task_items`?

**Answer:** Not by default. Usually only the association is removed; to delete the entity there must be an appropriate deletion rule. If the FK is `NOT NULL` under the direct-FK approach, unlinking without deleting may be rejected by the constraint.

### Exercise 5: Removing one task causes many SQL statements?

Why can `tasks.remove(x)` cause Hibernate to delete hundreds of rows in the link table and re-insert them?

**Answer:** This is the collection synchronization strategy Hibernate documents for unidirectional OneToMany using a join table. If the collection is large and updated frequently, consider changing the mapping based on actual SQL and performance.

### Exercise 6: `mappedBy` does not work?

Why does `@OneToMany(mappedBy="project")` fail when `TaskItem` does not declare `project`?

**Answer:** `mappedBy` must point to the reverse relationship property on the child; do not use it for unidirectional mappings. If you want bidirectional, add `TaskItem.project @ManyToOne` and keep both sides consistent.

### Exercise 7: Task must belong to a project?

The database uses `task_items.project_id NOT NULL`, but when persisting with unidirectional `@JoinColumn` Hibernate executes child INSERT before the FK UPDATE. How should this be handled?

**Answer:** Verify the mapping/SQL on the actual version; consider a bidirectional `@ManyToOne` relationship owning the FK so Hibernate knows the FK in the child's state right at INSERT. Do not drop NOT NULL if the business requirement is genuinely mandatory.

### Exercise 8: Drag-and-drop ordering?

If the user wants to move a task from position 5 to position 2, is `@OrderBy("title")` appropriate?

**Answer:** No. `@OrderBy` sorts by the `title` value; `@OrderColumn` or a business sort-order mechanism is what represents drag-and-drop position.

## 21. Official documentation references

- [Jakarta Persistence 3.2 — `@OneToMany`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/OneToMany.html): cardinality, `mappedBy`, cascade, orphan removal, and FK/join table mappings.
- [Jakarta Persistence 3.2 — `@JoinTable`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/JoinTable.html): owning side, `joinColumns`, `inverseJoinColumns`, table naming rules.
- [Jakarta Persistence 3.2 — `@JoinColumn`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/JoinColumn.html): foreign-key column placement and how to map unidirectional relationships.
- [Jakarta Persistence 3.2 — Specification](https://jakarta.ee/specifications/persistence/3.2/jakarta-persistence-spec-3.2.html): relationship ownership principles, default mapping, lifecycle, and transactions.
- [Hibernate ORM 7.2 User Guide — `@OneToMany`](https://docs.hibernate.org/orm/7.2/userguide/html_single/#associations-one-to-many): SQL examples of unidirectional OneToMany and link-table delete/re-insert costs.
- [Hibernate ORM Stable User Guide](https://docs.hibernate.org/stable/orm/userguide/html_single/): collection semantics, fetch plans, and lifecycle; consult documentation matching your project's version.

Examples use the `jakarta.persistence.*` namespace. Legacy JPA projects may use `javax.persistence.*` and must verify Jakarta Persistence/Hibernate versions before upgrading. Illustrative SQL is not executed output, and DDL syntax may vary across PostgreSQL, MySQL, Oracle, or other DBMSs.

## Conclusion

Unidirectional `@OneToMany` lets a parent entity manage a collection of child entities without the child having a reverse object reference. Without specific configuration, Hibernate typically uses a **join table**; declaring `@JoinColumn` on the collection shifts the relationship to a **foreign key residing in the child table**.

With a join table, ensure FK, PK, and usually `UNIQUE(child_id)` so a child has at most one parent; collection changes can trigger many link-row delete/re-insert operations. With a direct FK, the schema is leaner, but Hibernate synchronizing the FK may emit an extra `UPDATE`, requiring special attention to `NOT NULL` constraints.

Choose the mapping according to **schema, child lifecycle, update frequency, child shareability, fetch plans, and actual SQL**. If frequent writes, reverse queries from the child, or mandatory FKs on INSERT are needed, a bidirectional relationship with `@ManyToOne` owning the FK is usually an option worth evaluating. Whichever approach you choose, keep **Java mapping, database constraints, and transactions** consistent.
