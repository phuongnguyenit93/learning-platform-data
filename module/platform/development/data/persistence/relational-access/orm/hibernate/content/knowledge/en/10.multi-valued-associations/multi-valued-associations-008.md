# Sorting, Persisted Order, and Position Update Costs

## 1. The key question: display by rule or persist user-chosen order?

In Hibernate ORM, multi-valued associations (*to-many associations*) can appear as `List`, `Set`, `Collection`, or `Map`. For instance, a project has many tasks, an album has many tracks, an order has many line items. When displaying a collection, the application usually needs a deterministic order.

However, the following two requirements are different:

1. **Sorting by attribute:** always display tasks by `priority DESC` then `createdAt ASC`. When a task changes priority, its display position changes automatically.
2. **Persisting manual order:** a user drags a task from position 8 up to position 2. Next time the task board opens, the new order is preserved even though title, creation date, and priority did not change.

The first case typically uses **`@OrderBy` or a query with `ORDER BY`**. The second case typically uses **`@OrderColumn`**, or an explicitly managed **position/sort-key attribute**.

The crux is that **sorting results on read** and **persisting positions in the database** are not the same operation. Mixing up the two goals will cause the application to display the wrong order, emit many SQL statements during drag-and-drop, or hit constraint errors when swapping positions.

## 2. Three places where order information can live

```mermaid
flowchart TD
    A["Java collection<br/>List / Set / SortedSet"] --> B["Hibernate mapping<br/>@OrderBy / @OrderColumn / @SortNatural"]
    B --> C["SQL SELECT<br/>ORDER BY attribute"]
    B --> D["Relational table<br/>position / sort_key column"]
    C --> E["Result set<br/>sorted when read"]
    D --> F["User-chosen order<br/>persisted across transactions"]
    F --> C
```

| Mechanism | Where does order live? | Typical operation | Persists dedicated position? |
|---|---|---|---|
| `@OrderBy` | Query sorting rule when loading association | `ORDER BY name ASC`, `ORDER BY createdAt DESC` | **No** |
| `@OrderColumn` | Integer index column in collection or relation table | `position = 0, 1, 2, ...` | **Yes** |
| `@SortNatural` / `@SortComparator` | Comparator of sorted collection in Java/Hibernate | `TreeSet` or `TreeMap` by comparator | **Does not auto-persist position** |
| JPQL/HQL `ORDER BY` | Specific per-query clause | `select t ... order by t.priority desc` | **No** |
| Business property `sortKey` | Entity column managed by application | `sortKey = 1000, 2000, 3000` | **Yes, as business data** |

A **`List` in Java is ordered**, yet that does not mean elements are automatically saved in that order in the database. Conversely, an SQL table can contain a `position` column, yet a `SELECT` result still has **no guaranteed order** if the query does not specify `ORDER BY` or is not loaded by Hibernate through an ordering mapping.

> **SQL principle:** a relational table is a set/bag of rows. Never rely on INSERT order, primary key, physical index order, or a previous query run to assert the row order of a `SELECT` without `ORDER BY`.

## 3. `@OrderBy`: sorting by attribute values when loading a collection

`@OrderBy` is a standard Jakarta Persistence annotation. It declares the sort order Hibernate uses when loading an association or value collection from the database. Its syntax is typically a list of **target entity property names** with sort directions.

Suppose a `Project` has many `Task`s; each task has `priority` and `createdAt`:

```java
package com.example.kanban;

import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.OneToMany;
import jakarta.persistence.OrderBy;
import java.util.ArrayList;
import java.util.List;

@Entity
public class Project {
    @Id
    @GeneratedValue
    private Long id;

    @OneToMany(mappedBy = "project", fetch = FetchType.LAZY)
    @OrderBy("priority DESC, createdAt ASC")
    private List<Task> tasks = new ArrayList<>();

    protected Project() {}

    public List<Task> getTasks() {
        return tasks;
    }
}
```

Target entity:

```java
package com.example.kanban;

import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.ManyToOne;
import java.time.Instant;

@Entity
public class Task {
    @Id
    @GeneratedValue
    private Long id;

    private int priority;
    private Instant createdAt;

    @ManyToOne(fetch = FetchType.LAZY)
    private Project project;

    protected Task() {}
}
```

In this example, `Task.project` owns the foreign key of the bidirectional relationship; `Project.tasks` uses `mappedBy`. `@OrderBy` on the collection requests sorting by `priority` descending, then `createdAt` ascending.

An SQL query loading the collection may have the equivalent intent:

```sql
SELECT t.id, t.priority, t.created_at, t.project_id
FROM task t
WHERE t.project_id = ?
ORDER BY t.priority DESC, t.created_at ASC;
```

Actual table/column names and query shape depend on naming strategy, dialect, and fetch plan. `@OrderBy` uses **entity persistent property names in the mapping expression**, not raw SQL column names like `created_at` by default.

### What does `@OrderBy` change?

- When loading the collection from the database, Hibernate requests results sorted by the declared criteria.
- When `priority` changes and the transaction commits, reloading the collection in a new persistence context can reflect the new order per the rule.
- Hibernate **does not need to create a `position` column** just because `@OrderBy` is present.
- Calling `project.getTasks().add(index, task)` or `Collections.swap(...)` on the `List` does not create a persisted manual ordering rule via `@OrderBy`. Upon reload, order will again be governed by the sort properties.

### Caveat about data already in Session

`@OrderBy` governs **loading from the database**, not an algorithm that automatically re-sorts an `ArrayList` after every mutation in Java. If the entity and collection are already loaded and code calls `task.setPriority(...)`, do not assume `project.getTasks()` instantly moves the task to its new slot.

If immediate in-transaction display order is needed, the application can sort a copy, reload via a query, or use an appropriate sorted collection semantic.

### Ordering when sort keys tie

`@OrderBy("priority DESC, createdAt ASC")` leaves the relative order undefined between two tasks sharing the same `priority` and `createdAt`. If the system requires fully deterministic ordering, add a tie-breaker key such as ID:

```java
@OrderBy("priority DESC, createdAt ASC, id ASC")
private List<Task> tasks = new ArrayList<>();
```

Choose a tie-breaker matching actual semantics. Non-deterministic order among tied rows can make pagination, snapshots, or UIs “jump around” on reload.

## 4. `@OrderColumn`: persisting each element's position in the database

`@OrderColumn` is a Jakarta Persistence annotation used to maintain **the durable order of a `List`** in a relational table. Hibernate manages the position values as the collection changes.

Example of a display label list on a project:

```java
package com.example.kanban;

import jakarta.persistence.CollectionTable;
import jakarta.persistence.Column;
import jakarta.persistence.ElementCollection;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.OrderColumn;
import java.util.ArrayList;
import java.util.List;

@Entity
public class Project {
    @Id
    @GeneratedValue
    private Long id;

    @ElementCollection
    @CollectionTable(
        name = "project_labels",
        joinColumns = @JoinColumn(name = "project_id")
    )
    @OrderColumn(name = "display_position")
    @Column(name = "label", nullable = false, length = 80)
    private List<String> labels = new ArrayList<>();

    protected Project() {}

    public List<String> getLabels() {
        return labels;
    }
}
```

**Collection table diagram:**

```text
project
  id
  ...
         │
         │ project_labels.project_id -> project.id
         ▼
project_labels
┌────────────┬──────────────────┬────────────────┐
│ project_id │ display_position │ label          │
├────────────┼──────────────────┼────────────────┤
│ 42         │ 0                │ Backend        │
│ 42         │ 1                │ Urgent         │
│ 42         │ 2                │ Customer       │
└────────────┴──────────────────┴────────────────┘
```

A DDL usable with PostgreSQL:

```sql
CREATE TABLE project_labels (
    project_id BIGINT NOT NULL,
    display_position INTEGER NOT NULL,
    label VARCHAR(80) NOT NULL,
    CONSTRAINT fk_project_labels_owner
        FOREIGN KEY (project_id) REFERENCES project(id)
);
```

The illustrative schema assumes `project(id BIGINT PRIMARY KEY)` already exists. Adding a unique constraint on `(project_id, display_position)` requires separate consideration because Hibernate may execute multiple intermediate updates when reordering.

### Characteristics of `@OrderColumn`

- `List` persists order via an integer column in the collection table, join table, or relationship-holding table, depending on mapping.
- Position values are normally **0, 1, 2, ...** contiguously when the collection is in a steady state.
- Position is **ORM-managed metadata**; it is not a business property on the element accessed directly in the basic Java model.
- When calling `add(index, element)`, `remove(index)`, `set(index, element)`, or reordering, Hibernate must adjust collection position state at flush.
- `@OrderColumn` can be placed on a properly mapped `@OneToMany`, `@ManyToMany`, or `@ElementCollection`. Column placement varies by association type and owning side.

### Hibernate `@ListIndexBase`

Hibernate provides its own annotation `@ListIndexBase` to shift the stored column base index away from the default 0, if supported by the version in use:

```java
import org.hibernate.annotations.ListIndexBase;

@ElementCollection
@CollectionTable(
    name = "project_labels",
    joinColumns = @JoinColumn(name = "project_id")
)
@OrderColumn(name = "display_position")
@ListIndexBase(1)
@Column(name = "label")
private List<String> labels = new ArrayList<>();
```

In this case, Java indices still start at `0`, while database column values can be `1, 2, 3, ...`. This is a Hibernate-specific customization, not a standard `@OrderColumn` attribute. Without legacy schema compatibility needs, sticking to the default makes the model easier to follow.

## 5. List operation examples and position update costs

Suppose project 42 currently has:

```text
Java Index    DB display_position    Label
0             0                      Backend
1             1                      Urgent
2             2                      Customer
3             3                      Documentation
4             4                      Research
```

The following examples assume the entity is loaded in an open `Session` with an active transaction. In Hibernate, collection mutations are synchronized at flush/commit, with actual SQL depending on mapping, version, and collection state.

### 5.1. Appending an element to the end

```java
project.getLabels().add("Testing");
```

Desired order:

```text
0 Backend
1 Urgent
2 Customer
3 Documentation
4 Research
5 Testing        <-- new
```

If Hibernate can identify the new row as being at the end, this operation usually only needs to **insert the element and new position value**, with minimal shifting of existing elements. This is typically the cheapest operation with `@OrderColumn`.

### 5.2. Inserting in the middle

```java
project.getLabels().add(1, "Testing");
```

Final order:

```text
0 Backend
1 Testing        <-- inserted
2 Urgent         <-- shifted from 1 to 2
3 Customer       <-- shifted from 2 to 3
4 Documentation  <-- shifted from 3 to 4
5 Research       <-- shifted from 4 to 5
```

Data-wise, positions from index 1 onward must be re-indexed. Hibernate may emit multiple `UPDATE`, `DELETE`, or `INSERT` statements depending on collection type and row identification. Total cost usually **grows with the number of affected elements**, not just the single new element.

### 5.3. Removing an element from the middle

```java
project.getLabels().remove(1);
```

After deleting the element at index 1, subsequent elements must be re-indexed so the list stays contiguous:

```text
Before: 0 Backend | 1 Urgent | 2 Customer | 3 Documentation | 4 Research
After:  0 Backend | 1 Customer | 2 Documentation | 3 Research
```

Here, how many elements shift upward depends on the deletion index. Deleting from the front of a long list can be more expensive than deleting from the end.

### 5.4. Drag-and-drop, swapping, and moving elements

```java
List<String> labels = project.getLabels();
String moved = labels.remove(4);
labels.add(1, moved);
```

To move an element from 4 to 1, elements in the range 1–4 change relative positions. In the ORM, this can trigger updates on multiple rows.

```text
Initial:  A  B  C  D  E
Moved:    A  E  B  C  D
Index:    0  1  2  3  4
            ^^^^^^^^^^^
            4 elements have affected positions
```

**Do not assume a single drag-and-drop equals one `UPDATE ... SET position = ?`.** With `@OrderColumn`, Hibernate must preserve index contiguity and consistency; for some mappings—especially bags/collection tables without stable per-row keys—it may even delete and re-insert multiple rows.

### 5.5. Relative cost comparison table

For a list of `n` elements with contiguous indexing:

| Operation | Elements potentially affected by position | Cost trend |
|---|---|---|
| Append at end | 1 new element | Usually low |
| Remove at end | 1 element | Usually low |
| Insert at index `i` | Roughly `n - i` old elements + new element | Increases closer to the head |
| Remove at index `i` | Removed element and elements from `i + 1` onward | Increases closer to the head |
| Move from `a` to `b` | Roughly `|a - b| + 1` elements in the moved span | Depends on distance |
| Reverse entire list | Most elements | Can be high |
| Edit `name` of an element without changing order | No position column changes needed | Usually low if mapping unchanged |

These are **logical impact estimates**, not fixed statement counts. Hibernate may pick different SQL strategies; JDBC batching can reduce round-trips, yet does not eliminate the work of updating those rows.

## 6. `@OrderColumn` on entity relationships: where does the position live?

`@OrderColumn` is not limited to `@ElementCollection`. For entity associations, the position can reside in the **join table**.

For example, a `Playlist` contains an ordered list of `Track`s chosen by the user. `Track` has its own identity and can appear in multiple playlists:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.JoinTable;
import jakarta.persistence.ManyToMany;
import jakarta.persistence.OrderColumn;
import java.util.ArrayList;
import java.util.List;

@Entity
public class Playlist {
    @Id
    @GeneratedValue
    private Long id;

    @ManyToMany
    @JoinTable(
        name = "playlist_tracks",
        joinColumns = @JoinColumn(name = "playlist_id"),
        inverseJoinColumns = @JoinColumn(name = "track_id")
    )
    @OrderColumn(name = "play_position")
    private List<Track> tracks = new ArrayList<>();

    protected Playlist() {}

    public List<Track> getTracks() {
        return tracks;
    }
}
```

`Track` is a separate `@Entity` with a properly declared `@Id` in the project.

The schema may look like:

```sql
CREATE TABLE playlist_tracks (
    playlist_id BIGINT NOT NULL REFERENCES playlist(id),
    track_id BIGINT NOT NULL REFERENCES track(id),
    play_position INTEGER NOT NULL
);
```

In this design:

- `playlist_id` identifies the list owner.
- `track_id` identifies the referenced song entity.
- `play_position` identifies the track's position **within each playlist**, not a global position on the `Track` entity.

A track can be at position 0 in playlist A and position 9 in playlist B. **Do not put `play_position` on the `track` table** when order is specific to the playlist relationship.

With `@ManyToMany`, do not use `CascadeType.REMOVE` arbitrarily: removing a track from a playlist usually means deleting **the link row**, not deleting the `Track` entity system-wide.

### What if order belongs to the child entity?

In a `@OneToMany` model where each task belongs to only one board, you can store a `sortKey` property directly on the child entity:

```text
task
  id
  board_id
  title
  sort_key
```

Then order is managed as **business data** of `Task`, different from an index column maintained by Hibernate via `@OrderColumn`. This is especially useful when drag-and-drop is frequent and you want tight control over how many rows are updated.

## 7. `@OrderBy` and `@OrderColumn`: do not mix up their purposes

| Criterion | `@OrderBy` | `@OrderColumn` |
|---|---|---|
| Sorts by entity property? | Yes, per order expression | Not its primary purpose |
| Persists user-chosen position? | No | Yes |
| Creates a dedicated position column? | No | Yes |
| Changing `priority` changes order on reload? | Yes, if ordering by priority | Does not auto-change position |
| Drag-and-drop directly in `List` persisted? | No, unless the sorted property is updated | Yes, per mapping and flush |
| Inserting in middle updates many positions? | Not due to order metadata | Possibly |
| Easy for large, read-only lists? | Usually fits when indexes/queries are efficient | Must account for reordering cost |
| Easy for user-arranged lists? | Only if backed by a business `sortKey` | Fits small/medium lists |

A common mistake is using:

```java
@OneToMany(mappedBy = "project")
@OrderBy("priority ASC")
private List<Task> tasks;
```

then calling:

```java
Collections.swap(project.getTasks(), 0, 1);
```

and expecting the tasks to remain swapped after reload. `@OrderBy` always relies on `priority`, so without modifying `priority` or an equivalent sort key, custom order is not persisted.

Conversely, with:

```java
@ElementCollection
@OrderColumn(name = "position")
private List<String> labels;
```

renaming a label does not change its position. **`@OrderColumn` defines position, not lexicographical order by label.**

### Should both be placed on the same collection?

Pick one ordering model as the **primary source of truth**. Wanting both attribute sorting and manual ordering creates conflicting requirements: when a sorted attribute changes, which order should win? It is better to separate view sorting (by attribute) from user-saved order (sort key/position), and query according to the active mode. Also check Jakarta Persistence and your exact Hibernate version's rules and limits rather than expecting combining both annotations to yield an intuitive result.

## 8. Does a List without `@OrderColumn` guarantee order?

**You cannot conclude from the Java `List` type that the database will remember positions.** A Hibernate collection may be treated as a *bag* (allowing duplicates, no position column), an *indexed list*, a *set*, or another collection type, depending on mapping and version.

Example:

```java
@OneToMany(mappedBy = "project")
private List<Task> tasks = new ArrayList<>();
```

Without `@OrderColumn`, `@OrderBy`, or another sorting mechanism, do not write business code relying on the natural order of rows Hibernate loads from the database. Some Hibernate versions/settings have default rules for `List` semantics, but **do not treat that as a uniform position-persistence contract across all mappings**.

In Hibernate ORM 6.x there is a specialized setting regarding default `List` interpretation, such as `hibernate.mapping.default_list_semantics` on supported versions. Its values and applicability—especially with `mappedBy` collections—must be checked against your actual version. Declare requirements explicitly with `@OrderColumn` or `@OrderBy` whenever ordering matters to the system.

Similarly, using `LinkedHashSet` preserves insertion order in **an existing in-memory Java object**, yet does not mean Hibernate persists that order in the database without a corresponding mapping.

## 9. `@SortNatural` and `@SortComparator`: sorting in memory

Hibernate provides specialized annotations for **sorted collections**, distinct from `@OrderBy` and `@OrderColumn`.

### 9.1. `@SortNatural`

If elements have a natural ordering (e.g., `String` implements `Comparable`), you can request a `SortedSet`:

```java
import jakarta.persistence.CollectionTable;
import jakarta.persistence.ElementCollection;
import jakarta.persistence.JoinColumn;
import org.hibernate.annotations.SortNatural;

import java.util.SortedSet;
import java.util.TreeSet;

@ElementCollection
@CollectionTable(
    name = "project_keywords",
    joinColumns = @JoinColumn(name = "project_id")
)
@SortNatural
private SortedSet<String> keywords = new TreeSet<>();
```

With `SortedSet`, elements are sorted via `compareTo(...)` or the configured comparator. Sort order is a **Java/Hibernate collection semantic**, not synonymous with having a `position` column.

### 9.2. `@SortComparator`

When a custom rule is needed, declare a comparator:

```java
import java.io.Serializable;
import java.util.Comparator;

public class CaseInsensitiveKeywordComparator
        implements Comparator<String>, Serializable {
    @Override
    public int compare(String left, String right) {
        return String.CASE_INSENSITIVE_ORDER.compare(left, right);
    }
}
```

And the mapping:

```java
import org.hibernate.annotations.SortComparator;

@ElementCollection
@CollectionTable(
    name = "project_keywords",
    joinColumns = @JoinColumn(name = "project_id")
)
@SortComparator(CaseInsensitiveKeywordComparator.class)
private SortedSet<String> keywords = new TreeSet<>(
    new CaseInsensitiveKeywordComparator()
);
```

**Note:** a case-insensitive comparator considers `"Java"` and `"java"` equal inside a `SortedSet`, even though `String.equals(...)` returns false. Comparators used with sorted sets/maps must be stable and consistent with desired business identity/uniqueness semantics; otherwise elements can mysteriously disappear.

### 9.3. Difference from SQL ORDER BY

| Aspect | `@OrderBy` | `@SortNatural` / `@SortComparator` |
|---|---|---|
| How sorting happens | SQL/database when loading collection | Java-side comparator of sorted collection |
| Typical collection type | `List` or supported collection | `SortedSet`, `SortedMap` |
| Persists position index? | No | No |
| Cost with many elements | Can leverage database indexes and sorting | Must manage/compare loaded elements in memory |
| Keeps two elements that comparator treats as equal? | Depends on collection type | `SortedSet` does not keep both |

If sorting/paginating lists of tens of thousands of elements, push sorting and limits into **database queries** instead of loading everything and sorting in memory.

## 10. OrderBy with ElementCollection and embeddables

`@OrderBy` is not limited to entity targets. It also works with element collections per Jakarta Persistence rules.

### Basic value collections

With a collection of strings:

```java
@ElementCollection
@CollectionTable(
    name = "project_keywords",
    joinColumns = @JoinColumn(name = "project_id")
)
@OrderBy("ASC")
private List<String> keywords = new ArrayList<>();
```

Here Hibernate sorts **element values** ascending upon load. It adds no position column and does not save arbitrary drag-and-drop ordering.

### Collections of `@Embeddable`

Suppose a value object holds a label and a priority weight:

```java
@Embeddable
public class LabelValue {
    private String caption;
    private int weight;

    protected LabelValue() {}
}
```

Collection:

```java
@ElementCollection
@CollectionTable(
    name = "project_label_values",
    joinColumns = @JoinColumn(name = "project_id")
)
@OrderBy("weight DESC, caption ASC")
private List<LabelValue> labels = new ArrayList<>();
```

Hibernate uses the `weight` and `caption` properties of the embeddable to sort. Here order is determined by **the element's own data**. If a user drags and drops an element without changing `weight`, there is no reason for manual order to persist across reloads.

## 11. Queries with ORDER BY: per-screen flexibility

If the same collection needs multiple sort orders, do not hardcode everything into `@OrderBy` on the entity.

Example:

```java
List<Task> tasks = session.createQuery(
    "select t from Task t " +
    "where t.project.id = :projectId " +
    "order by t.priority desc, t.createdAt asc, t.id asc",
    Task.class
).setParameter("projectId", projectId)
 .setMaxResults(50)
 .getResultList();
```

Advantages:

- Each use case can choose its appropriate sort criteria.
- The database can use indexes and pagination; no need to load the entire association.
- Easy to add filters such as `status`, date range, or assignee.
- Can add ID as a tie-breaker for deterministic results.

If users can select sort fields from an HTTP request, **never concatenate arbitrary strings directly into SQL/HQL field names**. Maintain an allowlist such as `priority`, `createdAt`, `title` and map inputs to valid query expressions. Filter values should be bound via parameters.

### Pagination requires stable ordering

The query:

```sql
SELECT *
FROM task
WHERE project_id = ?
ORDER BY created_at DESC, id DESC
LIMIT 50;
```

is more stable than `ORDER BY created_at DESC` when multiple tasks share the same timestamp. Even so, rows inserted or deleted between page fetches can cause offset pagination to see duplicates or skipped records. For very large tables with deterministic sorting, consider **keyset pagination** using the sort key tuple such as `(created_at, id)`.

### How do `@OrderBy` and query-level sorting coexist?

`@OrderBy` is a rule applied when **Hibernate loads a collection through an association mapping**. A query like `select t from Task t order by ...` is an independent query with its own `ORDER BY`. Do not assume `@OrderBy` on `Project.tasks` automatically adds sorting to standalone queries fetching `Task`.

## 12. SQL costs and indexes when using ordering

### 12.1. `@OrderBy` can incur database sorting

With:

```sql
SELECT *
FROM task
WHERE project_id = ?
ORDER BY priority DESC, created_at ASC, id ASC;
```

the database may have to sort many rows without a matching index. A composite index may help depending on the query planner:

```sql
CREATE INDEX idx_task_project_order
    ON task(project_id, priority DESC, created_at ASC, id ASC);
```

An index does not always eliminate sorting completely. Index usage also depends on filters, column order, sort direction, row count, value distribution, and DBMS internals.

### 12.2. `@OrderColumn` increases write cost

`@OrderColumn` can cause mid-list inserts/deletes or reorders to:

- Update positions for many existing rows.
- Delete/insert rows when the mapping cannot identify elements at the individual row level.
- Maintain indexes/unique constraints on the position column.
- Hold locks longer on affected rows under transaction contention.

For a playlist of a few dozen songs, the cost may be minor. For a list of tens of thousands of elements with frequent drag-and-drop, a contiguous position column design can become a bottleneck.

### 12.3. JDBC batching reduces round-trips, not complexity

Hibernate can group some `UPDATE` or `INSERT` statements via JDBC batching:

```properties
hibernate.jdbc.batch_size=50
hibernate.order_updates=true
```

When the driver and mapping allow it, batching reduces round-trips to the database. However, if a reorder updates 4,000 positions, batching **does not turn 4,000 logical changes into a single change**. The database still has to perform the work on those rows and corresponding indexes.

## 13. Unique constraints on position: right invariant, watch intermediate states

Applications often want each position to hold at most one element within the same owner:

```sql
ALTER TABLE project_labels
ADD CONSTRAINT uq_project_label_position
UNIQUE (project_id, display_position);
```

For the final data state, this constraint makes sense. However, a position swap:

```text
Before: A=0, B=1
After:  A=1, B=0
```

can fail if Hibernate/SQL executes:

```sql
UPDATE project_labels SET display_position = 1
WHERE project_id = 42 AND display_position = 0;
```

while B still occupies position 1. **Unique constraints can be checked per statement**, and Hibernate does not necessarily emit SQL in a constraint-safe order across all mappings.

Some DBMSs support **deferrable unique constraints** that can defer checking until transaction end when configured. Some applications use **temporary positions** or **multi-step renumbering**. However, those are concrete schema and algorithm choices that require testing DB capabilities, Hibernate version, and concurrency.

Therefore, **do not simply add a position unique constraint and assume every `Collections.swap(...)` call will work**. Define your invariant-preservation strategy and test reordering against the target database in integration tests.

## 14. Concurrent order changes: avoiding mutual overwrites

A common scenario:

```text
Initial: A B C D

User 1 reads: A B C D
User 2 reads: A B C D

User 1 changes: B A C D
User 2 changes: A C B D

Both save.
```

Without concurrency control, the later write can partially or completely overwrite the earlier ordering decision. The difficulty lies in **collection ordering**, not solely in using `@OrderColumn`.

Options:

1. **Optimistic locking** via a version field on the owner or an order-managing aggregate. Before saving a reorder, verify the list version that was read; on mismatch, report conflict or require reload.
2. **Pessimistic locking / serialized reorders** on the owner or coordinating resource, when strict consistency is required and throughput allows.
3. **A reorder API accepting `expectedVersion` and the ordered list of IDs**, where the transaction verifies all IDs belong to the owner with no duplicates.
4. **Sort keys and conflict resolution strategies**, better suited to UIs with frequent multi-user concurrent edits.

`@Version` on the owner can participate in optimistic locking for owner-owned collection changes in many mappings, yet **do not assume every inverse relationship mutation, bulk SQL, or native query automatically increments the owner version**. When order is a protected invariant, verify locking behavior for your exact mapping and write path, or explicitly check versions in the service/database.

### A clean reorder API

Example payload:

```json
{
  "projectId": 42,
  "expectedVersion": 12,
  "taskIds": [15, 31, 22, 17]
}
```

The service should:

- Verify the user is authorized to modify the project.
- Verify the list has no duplicate IDs and all IDs actually belong to the project.
- Verify `expectedVersion` before applying the new order.
- Update order inside a transaction and increment the order-managing version.
- Return a conflict error if a newer version exists instead of silently overwriting.

This approach reduces risks from receiving fragmented positions or updating rows individually outside a transaction.

## 15. Alternative: storing sparse sort keys to reduce mass updates

If a list has thousands of elements and users drag and drop frequently, you can explicitly manage a **`sort_key`** (or `rank`) column on the child entity:

```java
@Entity
public class Task {
    @Id
    @GeneratedValue
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "project_id", nullable = false)
    private Project project;

    @Column(name = "sort_key", nullable = false)
    private long sortKey;

    protected Task() {}
}
```

In `Project`:

```java
@OneToMany(mappedBy = "project")
@OrderBy("sortKey ASC, id ASC")
private List<Task> tasks = new ArrayList<>();
```

Suppose initial sort keys are:

```text
Task A   sort_key=1000
Task B   sort_key=2000
Task C   sort_key=3000
Task D   sort_key=4000
```

To place D between A and B, assign `sort_key=1500` to D:

```text
Task A   sort_key=1000
Task D   sort_key=1500
Task B   sort_key=2000
Task C   sort_key=3000
```

Thus you may only need to **update D's sort key** instead of shifting every element. This is worth considering when reorder frequency is high.

### Costs and limits of sparse sort keys

No approach comes for free:

- Gaps between keys can run out after repeated insertions; then you must **renumber/rebalance** a range or the entire list.
- Two concurrent editors could pick the same key. Versioning, locking, or concurrency-safe key generation is needed.
- If using decimals/fractional indexing, define precision, overflow bounds, and normalization rules.
- Add an index on `(project_id, sort_key, id)` if querying in this order frequently.
- `sortKey` becomes business data that the application must keep consistent; Hibernate does not auto-update it when calling `list.add(index, ...)`.

For multi-user collaborative systems, **fractional indexing** or position codes supporting insertion between two keys can be used, provided the algorithm handles collisions and rebalancing. Starting with evenly spaced integers and controlled renumbering is often sufficient for many CRUD applications.

## 16. Persisted order and pagination: prefer queries over loading whole collections

Suppose a project's task list has 50,000 elements. Returning `project.getTasks()` and taking the first 20 elements forces the application to load massive unnecessary data if the collection initializes completely.

When using a business sort key:

```java
List<Task> firstPage = session.createQuery(
    "select t from Task t " +
    "where t.project.id = :projectId " +
    "order by t.sortKey asc, t.id asc",
    Task.class
).setParameter("projectId", projectId)
 .setMaxResults(20)
 .getResultList();
```

With pure `@OrderColumn`, if the application needs to query directly by position, verify how index access works in JPQL/HQL for your mapping and version. Do not assume a `position` field exists on the child entity just because the collection has `@OrderColumn`; some mappings place the position column in a join table.

If order matters across many endpoints and large filters/pagination must be supported, storing an explicit `sortKey` on the child entity sometimes keeps query APIs simpler. In exchange, the application takes responsibility for updating the sort key.

## 17. Choosing a strategy by scenario

| Scenario | Suitable choice | Reason |
|---|---|---|
| Display orders by creation date descending | Query `ORDER BY createdAt DESC, id DESC` | No need to store manual positions |
| Project with a few labels dragged and dropped by user | `@ElementCollection` + `@OrderColumn` | Stores order directly, simple model |
| Playlist with shared Tracks, order per playlist | `@ManyToMany` + `@OrderColumn` on join table, if suited to version/mapping | Position belongs to the relationship, Track stays independent |
| Large task list, dragged and dropped many times per minute | Entity `sortKey` + `@OrderBy`/`ORDER BY` query | Can reduce rows needing UPDATEs |
| Set of keywords always sorted alphabetically in Java | `SortedSet` + `@SortNatural` | No manual positions needed |
| Need sorting by multiple UI-selected fields | JPQL/HQL Criteria `ORDER BY` | Allows per-screen queries |
| List with filtering and large pagination | Paginated query with deterministic sort and matching index | Avoids loading entire collection |
| Multiple users reordering concurrently | Versioning and transactions/locking for order | Prevents mutual order overwrites |

### Quick selection questions

1. **Is order a function of element data or an independent user decision?** If a function of data, use `ORDER BY`. If an independent decision, persist a position or sort key.
2. **Does order belong to the entity or to the relationship?** A task may have its own position within a board, while a track can be at different positions across different playlists.
3. **How long is the list and how frequent are reorders?** Contiguous index columns are easy for small lists; large datasets may need sparse sort keys.
4. **Are there concurrent editors?** If yes, define a conflict policy and versioning.
5. **Does the screen need the whole collection or just one page?** Paginated queries may be better.

## 18. Comprehensive practice exercise

Suppose you are building a course scheduling application with three requirements:

- **Reference materials:** always displayed in ascending alphabetical order by title.
- **Learning objectives list:** learners drag and drop fewer than 20 items and manual order must be saved.
- **Course lesson list:** can grow up to 100,000 lessons, editors change positions frequently, and the UI reads one page at a time.

### Part A — Sort references by title

```java
@OneToMany(mappedBy = "course")
@OrderBy("title ASC, id ASC")
private List<ReferenceDocument> references = new ArrayList<>();
```

No `position` needed because order is derived from `title` and `id`.

### Part B — Persist learning objectives by List position

```java
@ElementCollection
@CollectionTable(
    name = "course_objectives",
    joinColumns = @JoinColumn(name = "course_id")
)
@OrderColumn(name = "position")
@Column(name = "objective_text", nullable = false, length = 400)
private List<String> objectives = new ArrayList<>();
```

For example, a student or editor moves an objective from index 6 to index 1:

```java
String moved = course.getObjectives().remove(6);
course.getObjectives().add(1, moved);
```

This runs inside a Session/transaction managing `Course`. At flush/commit, Hibernate synchronizes the list per the position mapping. Update cost may affect multiple rows, but for small lists it is usually quite acceptable.

### Part C — Large-scale lessons

Assume `Lesson` is an entity with `courseId`/association, `sortKey`, and its own ID. Query:

```java
List<Lesson> page = session.createQuery(
    "from Lesson l " +
    "where l.course.id = :courseId " +
    "order by l.sortKey asc, l.id asc",
    Lesson.class
).setParameter("courseId", courseId)
 .setMaxResults(50)
 .getResultList();
```

When inserting a lesson between two existing ones at keys 1000 and 2000, the application can pick key 1500 if unclaimed and concurrency is properly coordinated. When no gap remains, the service renumbers a range inside a transaction.

### Self-check

1. Why does `@OrderBy("title ASC")` not persist an arbitrary drag-and-drop?
2. On a list of 10,000 elements, where can inserting at index 0 on an `@OrderColumn` mapping become expensive?
3. When `Playlist` and `Album` share a `Track`, why does order usually belong on the join table rather than `Track.position`?
4. What error can `UNIQUE(owner_id, position)` cause when swapping two positions?
5. Why do two users editing order concurrently require version checks or a locking mechanism?

Hints: (1) `@OrderBy` relies on attributes, not persisted indices; (2) many rows must update their positions and indexes; (3) position depends on the owning collection; (4) unique conflict on an intermediate statement; (5) one update could overwrite another user's decision.

## 19. Engineering principles to remember

1. **Without `ORDER BY`, SQL makes no result order guarantees.** Never infer order from primary keys or insertion order.
2. **`@OrderBy` sorts by attributes when loading data; it does not store manual positions.** Changing sort attributes can change order on the next load.
3. **`@OrderColumn` persists `List` positions in the database.** Reordering a List can trigger many update statements, especially near the head.
4. **`@SortNatural` and `@SortComparator` sort via Java/Hibernate collection comparators.** They do not replace a user-chosen position column.
5. **Order belongs to the right scope:** if an element can appear in multiple collections, position is usually relationship data; if always owned by one owner, it can be a child entity attribute.
6. **Read cost and write cost differ:** sorting on query needs DB indexes/sorts, while storing contiguous indices generates updates on reorder.
7. **Do not overlook constraints and concurrency:** unique positions need a safe update strategy; concurrent reorders need versioning/locking.
8. **For large sets, consider sparse sort keys and paginated queries.** Do not load tens of thousands of entities just to sort in Java and take a few items.
9. **Measure SQL and query plans on a real database.** Hibernate statement counts, whether positions live in a join table or entity table, and performance vary by mapping, dialect, version, indexes, and workload.

When designing multi-valued associations, determine **whether order is computed from attributes or chosen by users**, then decide **whether positions must be persisted** and **whether position update costs are acceptable at expected data scale**. That is the most important boundary between `@OrderBy`, `@OrderColumn`, and sort-key strategies.

### Official references

- [Hibernate ORM User Guide — Collections](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#collections)
- [Hibernate ORM User Guide — Ordered collections](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#collections-ordered)
- [Hibernate ORM User Guide — Sorted collections](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#collections-sorted)
- [Hibernate ORM User Guide — Associations](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#associations)
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/)
- [Hibernate ORM Javadocs — ListIndexBase](https://docs.jboss.org/hibernate/orm/current/javadocs/org/hibernate/annotations/ListIndexBase.html)
