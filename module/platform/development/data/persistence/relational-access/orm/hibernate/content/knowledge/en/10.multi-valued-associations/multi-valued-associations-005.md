# Choosing Set, List, or Map by Business Semantics in Hibernate Multi-Valued Associations

When an entity holds multiple values or links to multiple other entities, Java allows representing them with `Set`, `List`, or `Map`. In Hibernate, this choice also affects how the ORM manages the collection (*persistent collection*), maps the relational tables, detects changes, and generates SQL.

The most important principle is to **choose the collection type according to business semantics first, and only then determine annotations and optimizations**:

- **`Set<E>`:** an element cannot appear more than once under Java equality rules.
- **`List<E>`:** elements are ordered and may repeat; you must determine whether that order is business data that needs to be persisted.
- **`Map<K,V>`:** each value is looked up by a key; a key `K` appears at most once in the map.

For example, a course has a non-duplicate set of enrolled students; a playlist has tracks at positions 1, 2, 3 and can replay an earlier track; a product has translated names by language. These three examples naturally correspond to `Set<Student>`, `List<Track>`, and `Map<Locale, Translation>`.

This lesson covers how to choose the type, how Hibernate persists them via `@ElementCollection`, `@OneToMany`, `@ManyToMany`, `@OrderColumn`, `@OrderBy`, and `Map` key annotations, along with limitations around equality, ordering, and performance.

## 1. The first question: what rule does the collection express?

When designing a multi-valued property, answer three questions:

1. **Can the same element appear multiple times?** If not, `Set` usually expresses the invariant most clearly.
2. **Does element position carry business meaning?** If users drag and drop items, number steps, manually reorder priorities, or a value can appear at multiple positions, `List` usually fits.
3. **Do callers look up values by a dedicated key?** If there is at most one value per language code, currency, date, or attribute code, `Map` usually expresses the model better.

| Business scenario | Suggested type | Why? |
| --- | --- | --- |
| Permissions of an account | `Set<Permission>` | A permission should not be added twice |
| Tags attached to an article | `Set<Tag>` | Duplicate tags carry no meaning |
| Tracks in a playlist | `List<PlaylistItem>` | Playback order matters; a track can repeat |
| Steps in a workflow | `List<Step>` | Moving positions changes the workflow |
| Events in chronological order | `List<Event>` with explicit sorting | Needs a consistent viewing order |
| Translations of a product name | `Map<String, String>` | Each locale code has one translation |
| Prices by currency | `Map<CurrencyCode, Price>` | Lookup by currency key |
| Unique group members | `Set<Member>` | Membership is a unique relationship |
| Line items in a cart | Depends on business rules: `List<CartLine>` or `Map<Sku, CartLine>` | Must decide if one SKU can have multiple lines with different configs |
| Notes with repeating paragraphs | `List<String>` | Identical paragraphs must not be deduplicated automatically |

**There is no rule saying “one-to-many always uses List” or “many-to-many always uses Set”.** Database cardinality is one thing; the domain semantics of order, duplicates, and key lookup are another.

```mermaid
flowchart TD
    A["Multi-valued property"] --> B{"Need lookup by dedicated key?"}
    B -- Yes --> MAP["Map<K,V>"]
    B -- No --> C{"Is position or duplicate elements meaningful?"}
    C -- Yes --> LIST["List<E>"]
    C -- No --> SET["Set<E>"]
    LIST --> O{"What determines the order?"}
    O -- "User-arranged position" --> OC["@OrderColumn"]
    O -- "Attributes like time, rank" --> OB["@OrderBy or query order by"]
    MAP --> K["Define uniqueness scope and key stability"]
    SET --> EQ["Define suitable equality"]
```

The flowchart only guides the initial choice. For instance, a duplicate-free set that must be displayed alphabetically can still be a `Set` at the domain layer and queried/sorted explicitly when read; you do not have to turn it into a `List` just because the UI displays it in order.

## 2. Three types with different semantics in Java

### `Set<E>`

`Set` guarantees it does not contain two elements considered equal under the collection's rules (typically `equals()` and `hashCode()`).

```java
Set<String> tags = new HashSet<>();
tags.add("java");
tags.add("hibernate");
tags.add("java");

System.out.println(tags.size()); // 2
```

Iteration order of `HashSet` is not guaranteed. `LinkedHashSet` preserves insertion order in Java memory, but **that does not automatically guarantee Hibernate will store that order in the database**.

### `List<E>`

`List` supports positional access, reordering, and retaining duplicate values.

```java
List<String> playlist = new ArrayList<>();
playlist.add("intro");
playlist.add("chapter");
playlist.add("intro");

System.out.println(playlist.size()); // 3
System.out.println(playlist.get(2)); // intro

Collections.swap(playlist, 0, 1);
```

A `List` in Java is ordered at runtime. However, to ensure Hibernate reloads that exact order after closing and reopening `EntityManager`, you must define **an order persistence/sorting mechanism**. Merely declaring a `List` field is not enough to promise durable ordering.

### `Map<K,V>`

`Map` stores one value per key. Calling `put` a second time with the same key usually **replaces** the old value.

```java
Map<String, String> titles = new HashMap<>();
titles.put("vi", "Hướng dẫn");
titles.put("en", "Guide");
titles.put("vi", "Sổ tay");

System.out.println(titles.get("vi")); // Sổ tay
System.out.println(titles.size());     // 2
```

A `HashMap` likewise does not guarantee iteration order. `LinkedHashMap` is ordered in memory, while `TreeMap` sorts by key; when using Hibernate, understand the specific mapping and querying/sorting mechanics rather than inferring persisted order from implementation names.

| Java property | `Set` | `List` | `Map` |
| --- | --- | --- | --- |
| Uniqueness rule | By element `E` | None by default | By key `K` |
| Has integer position | No | Yes | No |
| Lookup by dedicated key | No | No | Yes |
| Can store equal values multiple times | No per `E`'s equality | Yes | Yes, under different keys |
| Default `Hash...` iteration order | Not guaranteed | Element order | Not guaranteed |
| ORM mapping concerns | Equality and unique constraints | Order persistence, position updates, bag semantics | Key mapping, unique constraints, mutable keys |

## 3. A collection in Hibernate is not just a Java field

JPA/Hibernate manages two common categories of multi-valued fields:

- **Collection of values**: `Set<String>`, `List<String>`, `Map<String, String>`, or a collection of `@Embeddable`, typically using `@ElementCollection`.
- **Collection of entities**: `Set<Tag>`, `List<Task>`, or `Map<String, Translation>`, typically using `@OneToMany` or `@ManyToMany` depending on the relationship.

For example:

```java
@ElementCollection
private Set<String> keywords = new HashSet<>();
```

differs in lifecycle from:

```java
@OneToMany(mappedBy = "article")
private Set<Comment> comments = new HashSet<>();
```

A `String` or an embeddable inside `@ElementCollection` has no independent entity identity to manage separately. `Comment` is an entity with an `@Id`, capable of existing or being referenced under its own lifecycle rules.

Hibernate usually replaces collection fields with managed wrappers such as persistent set/list/bag/map to track changes, lazy loading, and flush. Business code should declare fields using the **interfaces** `Set`, `List`, or `Map` and initialize collections on new entities:

```java
private Set<Tag> tags = new HashSet<>();
private List<Step> steps = new ArrayList<>();
private Map<String, String> translations = new HashMap<>();
```

Do not assume getters always return `HashSet.class`, or directly replace a managed collection with a new instance without understanding cascade and `orphanRemoval`. Hibernate may need to keep the tracked wrapper to detect changes.

### Do not choose solely by table shape

The same two-column relational table can express different meanings:

```text
article_tags(article_id, tag_id)       -> duplicate-free set
playlist_items(playlist_id, position, track_id)
                                       -> ordered list, tracks can repeat
product_titles(product_id, locale, title)
                                       -> map by locale
```

Focusing on domain invariants helps design constraints and annotations that match user expectations.

## 4. Complete example: one entity using Set, List, and Map

Suppose a `Document` has:

1. **Unique tags**.
2. **Instruction steps ordered by position**.
3. **Title translations by language code**.

We can express this directly with `@ElementCollection`.

```java
import jakarta.persistence.CollectionTable;
import jakarta.persistence.Column;
import jakarta.persistence.ElementCollection;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.MapKeyColumn;
import jakarta.persistence.OrderColumn;
import jakarta.persistence.Table;
import jakarta.persistence.UniqueConstraint;

import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

@Entity
@Table(name = "documents")
public class Document {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String title;

    @ElementCollection
    @CollectionTable(
        name = "document_tags",
        joinColumns = @JoinColumn(name = "document_id"),
        uniqueConstraints = @UniqueConstraint(
            columnNames = {"document_id", "tag"}
        )
    )
    @Column(name = "tag", nullable = false)
    private Set<String> tags = new HashSet<>();

    @ElementCollection
    @CollectionTable(
        name = "document_steps",
        joinColumns = @JoinColumn(name = "document_id")
    )
    @OrderColumn(name = "step_position")
    @Column(name = "step_text", nullable = false)
    private List<String> steps = new ArrayList<>();

    @ElementCollection
    @CollectionTable(
        name = "document_titles",
        joinColumns = @JoinColumn(name = "document_id"),
        uniqueConstraints = @UniqueConstraint(
            columnNames = {"document_id", "locale"}
        )
    )
    @MapKeyColumn(name = "locale", nullable = false, length = 16)
    @Column(name = "translated_title", nullable = false)
    private Map<String, String> translatedTitles = new HashMap<>();

    protected Document() {
    }

    public Document(String title) {
        this.title = title;
    }

    public Long getId() {
        return id;
    }

    public Set<String> getTags() {
        return tags;
    }

    public List<String> getSteps() {
        return steps;
    }

    public Map<String, String> getTranslatedTitles() {
        return translatedTitles;
    }

    public void addTag(String tag) {
        tags.add(tag);
    }

    public void addStep(String text) {
        steps.add(text);
    }

    public void moveStep(int fromIndex, int toIndex) {
        if (fromIndex == toIndex) {
            return;
        }
        String step = steps.remove(fromIndex);
        steps.add(toIndex, step);
    }

    public void putTranslation(String locale, String translatedTitle) {
        translatedTitles.put(locale, translatedTitle);
    }

    public void removeTranslation(String locale) {
        translatedTitles.remove(locale);
    }
}
```

In a transactional service:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class DocumentService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public Long createGuide() {
        Document doc = new Document("Hibernate Collections");

        doc.addTag("hibernate");
        doc.addTag("java");
        doc.addTag("hibernate"); // Set retains a single "hibernate" value.

        doc.addStep("Prepare project");
        doc.addStep("Create entity");
        doc.addStep("Run migration");

        doc.putTranslation("vi", "Bộ sưu tập Hibernate");
        doc.putTranslation("en", "Hibernate Collections");

        em.persist(doc);
        return doc.getId();
    }

    @Transactional
    public void reviseGuide(Long id) {
        Document doc = em.find(Document.class, id);
        if (doc == null) {
            throw new IllegalArgumentException("Document not found");
        }

        doc.addTag("orm");
        doc.moveStep(2, 0);
        doc.putTranslation("vi", "Ánh xạ bộ sưu tập Hibernate");
        // Hibernate tracks changes on managed collections.
    }
}
```

The three collections correspond to three distinct relational table structures.

### Table storing Set

```sql
CREATE TABLE document_tags (
    document_id BIGINT NOT NULL,
    tag VARCHAR(150) NOT NULL,
    CONSTRAINT fk_document_tags_document
        FOREIGN KEY (document_id) REFERENCES documents(id),
    CONSTRAINT uk_document_tag
        UNIQUE (document_id, tag)
);
```

A document cannot have two rows with the same tag. This constraint reinforces `Set`'s uniqueness in Java.

### Table storing positional List

```sql
CREATE TABLE document_steps (
    document_id BIGINT NOT NULL,
    step_position INTEGER NOT NULL,
    step_text VARCHAR(500) NOT NULL,
    FOREIGN KEY (document_id) REFERENCES documents(id)
);
```

`@OrderColumn(name = "step_position")` lets Hibernate store each element's position in the list. When reloading the document, the order is reconstructed from this column. The system can add appropriate constraints/indexes, while considering how the ORM updates positions during drag-and-drop or swaps.

### Table storing Map

```sql
CREATE TABLE document_titles (
    document_id BIGINT NOT NULL,
    locale VARCHAR(16) NOT NULL,
    translated_title VARCHAR(300) NOT NULL,
    FOREIGN KEY (document_id) REFERENCES documents(id),
    CONSTRAINT uk_document_title_locale
        UNIQUE (document_id, locale)
);
```

`locale` is the **Map key**, and `translated_title` is the value. Two different documents may both have a `vi` translation; each document has at most one translation for that key.

The DDL above only illustrates table shapes and constraints. In real projects, column types, lengths, nullability, constraint names, and migrations must align with mappings/dialect. If a production database manages schemas via Flyway or Liquibase, annotations do not automatically modify existing DDL.

## 5. Choose Set when the business treats elements as unique

`Set` fits relationships with **membership** semantics: a person joins a group once; a role is assigned once; an article has a tag once.

Example `Article` and `Tag`:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.JoinTable;
import jakarta.persistence.ManyToMany;
import jakarta.persistence.Table;
import jakarta.persistence.UniqueConstraint;
import java.util.HashSet;
import java.util.Set;

@Entity
@Table(name = "articles")
public class Article {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToMany
    @JoinTable(
        name = "article_tags",
        joinColumns = @JoinColumn(name = "article_id"),
        inverseJoinColumns = @JoinColumn(name = "tag_code"),
        uniqueConstraints = @UniqueConstraint(
            columnNames = {"article_id", "tag_code"}
        )
    )
    private Set<Tag> tags = new HashSet<>();

    protected Article() {}

    public void addTag(Tag tag) {
        tags.add(tag);
    }

    public void removeTag(Tag tag) {
        tags.remove(tag);
    }

    public Set<Tag> getTags() {
        return tags;
    }
}
```

`Tag` has a stable identifier supplied by the application:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.util.Objects;

@Entity
@Table(name = "tags")
public class Tag {

    @Id
    private String code;

    protected Tag() {}

    public Tag(String code) {
        this.code = Objects.requireNonNull(code);
    }

    public String getCode() {
        return code;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof Tag)) return false;
        Tag that = (Tag) other;
        return Objects.equals(getCode(), that.getCode());
    }

    @Override
    public int hashCode() {
        return Objects.hashCode(getCode());
    }
}
```

Usage:

```java
Tag javaTag = em.find(Tag.class, "java");
Article article = em.find(Article.class, articleId);

article.addTag(javaTag);
article.addTag(javaTag); // Set does not add a duplicate entry.
```

This pattern assumes the `java` tag already exists, entities are loaded managed within an appropriate transaction, and `articleId` is valid. A many-to-many relationship using tags can be shared by many articles; normally **do not cascade REMOVE** from article to tag, because deleting an article does not mean deleting the tag system-wide.

### Set deduplicates by Java equality, not by ORM guesswork

If two `Tag`s share the same `code` while `equals()` keeps default reference identity, Java's `HashSet` treats them as two distinct elements. In that case, “choosing Set” alone is not enough to enforce domain uniqueness.

Conversely, with `equals()`/`hashCode()` based on a stable `code` as above, `Set` can deduplicate by code.

For entities with database-generated IDs assigned after `persist`, do not blindly implement `hashCode()` depending on an ID that transitions from `null` to a value, especially if the entity is added to a `HashSet` beforehand. Design equality to fit entity lifecycles, Hibernate proxies, and truly immutable values.

### Database constraints are still necessary

Even when Java uses `Set`, two transactions or two services can try creating the same link. A join table with a primary key or unique constraint on `(article_id, tag_code)` guarantees uniqueness in the database.

`Set` expresses the rule in the object model; **a unique constraint** protects stored data under concurrency and write paths not going through the same Java object.

### Set does not guarantee ordering by default

`HashSet` has no business order. If users want tags displayed alphabetically, sort when querying, use an appropriate `@OrderBy`, or convert the set into a sorted display list depending on design. Do not pick `List` just to “give it an order” if duplicate tags are still forbidden and that order is not data to persist.

Hibernate also supports collection sorting such as `@SortNatural` and `@SortComparator` for `SortedSet`/`SortedMap` in supported contexts. Those sort via a Java comparator, which differs from persisting drag-and-drop position with `@OrderColumn`.

## 6. Choose List when position or repetition is meaningful

`List` makes sense when order **is part of the data**: steps in a guide, chapters in a course, playlist items, itinerary items.

A playlist can contain the same song twice:

```text
Playlist "Focus":
    [0] Intro
    [1] Deep Work
    [2] Intro
```

If `Set<Track>` were used, the second occurrence of `Intro` would be dropped. When the same track is needed at multiple positions with distinct metadata (added timestamp, added by, notes), an association entity such as `PlaylistItem` with its own ID is usually a richer model than a plain `List<Track>`.

### `@OrderColumn`: persisting user-chosen order

`@OrderColumn` writes **each element's position in the collection** into a relational column.

Example of a task list on a Kanban board:

```java
import jakarta.persistence.CascadeType;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.OneToMany;
import jakarta.persistence.OrderColumn;
import java.util.ArrayList;
import java.util.List;

@Entity
public class TaskBoard {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @OneToMany(cascade = CascadeType.ALL, orphanRemoval = true)
    @JoinColumn(name = "board_id")
    @OrderColumn(name = "position")
    private List<BoardTask> tasks = new ArrayList<>();

    protected TaskBoard() {}

    public void addTask(BoardTask task) {
        tasks.add(task);
    }

    public void moveTask(int from, int to) {
        BoardTask task = tasks.remove(from);
        tasks.add(to, task);
    }

    public List<BoardTask> getTasks() {
        return tasks;
    }
}
```

Element entity:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;

@Entity
public class BoardTask {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String title;

    protected BoardTask() {}

    public BoardTask(String title) {
        this.title = title;
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }
}
```

This example is a **unidirectional** `@OneToMany` association with a `board_id` foreign key in the task table and a `position` column storing order. It is kept simple for readability; real applications may use bidirectional associations and different ownership designs.

When calling:

```java
TaskBoard board = em.find(TaskBoard.class, boardId);
board.moveTask(3, 0);
```

Hibernate may issue `UPDATE` statements for multiple rows to update the position column. The exact SQL depends on mapping, version, element count, and flush behavior.

**Trade-off:** `@OrderColumn` works well for manual drag-and-drop, but inserting/deleting near the front or reordering many elements can trigger many updates. If the list is very long and reordered constantly, you may need a dedicated rank/position model and an appropriate update strategy.

### `@OrderBy`: sorting by stored properties

If events should appear by creation time, the meaning is typically:

> Each event has its own creation timestamp; when reading, the system sorts by that timestamp.

Then `@OrderBy` can be used:

```java
@OneToMany(mappedBy = "timeline")
@OrderBy("createdAt ASC, id ASC")
private List<TimelineEvent> events = new ArrayList<>();
```

For example, `TimelineEvent` needs entity properties `createdAt` and `id`. `@OrderBy` uses **entity property names**, not SQL column names; the order is determined by values stored on the elements.

Differences:

| Need | `@OrderColumn` | `@OrderBy` |
| --- | --- | --- |
| User drags item from position 5 to position 1 | Suitable | Only changes order if the sorted property changes |
| Want display ordered by `createdAt` | Unnecessary if merely sorting by time | Suitable |
| Has a position column managed by ORM | Yes | Not required |
| Order depends on element's own data | Not the primary goal | Yes |
| Calling `Collections.swap(...)` then flushing | Can persist the new order | Does not change the sort criterion |
| Need position as business data | Can use an order column | May need a dedicated `rank` property |

If you use `@OrderBy("priority ASC")` and call `Collections.swap(list, 0, 1)`, that call does not increment/decrement `priority` on the entities. After reloading from the database, the list will be sorted by `priority` again as before.

When multiple elements can share the same `createdAt`, add a deterministic tie-breaker like `id` to prevent non-deterministic ordering among tied rows.

### Merely declaring `List` does not mean durable order

```java
@OneToMany(mappedBy = "order")
private List<OrderLine> lines = new ArrayList<>();
```

Without position mapping or query ordering, there is no promise that elements will load in the exact order they were added last time.

Hibernate typically represents a `List` without a stored index as a **bag** in certain configurations/mappings; details also depend on the owning side and settings like `hibernate.mapping.default_list_semantics` on Hibernate versions that support it. A bag allows duplicates but **does not record the distinct position of each occurrence**.

Therefore the question must be: “Does order have business value?” If yes, choose an explicit way to store/restore order rather than simply changing `Set` to `List`.

## 7. Choose Map when each element has a lookup key

`Map<K,V>` fits “**one key -> one value**” relationships, such as:

- Language `vi` -> Vietnamese translation.
- Currency code `USD` -> USD unit price.
- Config key `timeout` -> timeout value.
- Environment code `staging` -> staging configuration.
- Month `2026-11` -> monthly summary report.

If business logic commonly asks “get the translation for this locale” rather than “what is the element at index N”, `Map` expresses the intent better than `List`.

### `@MapKeyColumn` with `@ElementCollection`

The mapping illustrated in `Document`:

```java
@ElementCollection
@CollectionTable(
    name = "document_titles",
    joinColumns = @JoinColumn(name = "document_id")
)
@MapKeyColumn(name = "locale")
@Column(name = "translated_title")
private Map<String, String> translatedTitles = new HashMap<>();
```

In the collection table:

| document_id | locale | translated_title |
| ---: | --- | --- |
| 8 | `vi` | Hướng dẫn |
| 8 | `en` | Guide |
| 8 | `ja` | ガイド |

Each Map entry corresponds to a `(locale, translated_title)` pair belonging to the document.

`translatedTitles.put("vi", "Sổ tay")` replaces the value for key `vi`, rather than creating a second `vi` entry in the Java Map. In the database, there should be `UNIQUE(document_id, locale)` or an appropriate primary key to enforce uniqueness under concurrency.

### `@MapKey(name = "...")` when the value is an entity

If the Map holds `ProjectTranslation` entities, you may want the map key to be the `locale` property on the child entity itself.

```java
@Entity
public class Project {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @OneToMany(mappedBy = "project")
    @MapKey(name = "locale")
    private Map<String, ProjectTranslation> translations =
        new HashMap<>();
}
```

and the child entity:

```java
@Entity
@Table(
    name = "project_translations",
    uniqueConstraints = @UniqueConstraint(
        columnNames = {"project_id", "locale"}
    )
)
public class ProjectTranslation {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "project_id", nullable = false)
    private Project project;

    @Column(nullable = false)
    private String locale;

    @Column(nullable = false)
    private String text;
}
```

This snippet focuses on Map mapping; the application must add constructors, getters, and bidirectional relationship management methods to create/update entities properly.

Difference between the two annotations:

- `@MapKeyColumn(name = "locale")`: the key is stored as a **dedicated column for the map key**, usually suitable when the mapping does not use a property of the value entity as the key.
- `@MapKey(name = "locale")`: the key comes from **an already-mapped property of the value entity**; `locale` is a property name of `ProjectTranslation`, not an arbitrary column name.

In the `@MapKey(name = "locale")` example, avoid changing `translation.locale` on an entity after it is already inside the Map and expecting the Java Map to automatically re-key itself. The Map may still hold the old key in memory; use stable keys or perform explicit remove/reinsert while synchronizing constraints clearly.

### Map with entity keys

If the key itself is an entity, JPA provides `@MapKeyJoinColumn` and related mapping rules. For enum or temporal keys, `@MapKeyEnumerated` or the corresponding annotation may be required. When keys contain multiple attributes or complex relationships, an intermediate entity with its own key is sometimes easier to manage than a direct Map.

### Map does not persist key order

`HashMap` makes no order guarantees. If the UI needs to display translations sorted by language name, sort when reading, choose an appropriate structure, or add a dedicated order property. Do not rely on hash table order as a business feature.

## 8. The relational SQL behind each collection

A practical perspective is looking at what constraints each type requires on the database table.

```text
Set:
    article_tags(article_id, tag_id)
    UNIQUE(article_id, tag_id)

Ordered List:
    document_steps(document_id, step_position, step_text)
    Order restored via step_position

Map:
    document_titles(document_id, locale, translated_title)
    UNIQUE(document_id, locale)
```

| Collection form | Columns distinguishing element/entry | Constraints to consider |
| --- | --- | --- |
| `Set<Tag>` many-to-many | `(article_id, tag_id)` | PK/UNIQUE on pair |
| `Set<String>` element collection | `(document_id, tag)` | UNIQUE on pair |
| `List<String>` with `@OrderColumn` | `(document_id, step_position)` | Appropriate position constraint if DB-enforced; consider UPDATE order |
| `Map<Locale, Title>` | `(document_id, locale)` | UNIQUE on pair |
| `List<Event>` with `@OrderBy` | Independent ID and `created_at` field | PK on event, query index; no unique on timestamp if ties are allowed |

From the relational table, verify whether both the Java model and the database protect the same rule:

- If the domain says “no duplicates”, does the table block duplicates?
- If the domain says “has position”, can the database store the position?
- If the domain says “one title per locale”, does the table block two titles with the same locale on one document?

If the answers differ, the collection may seem to work inside a single Session yet break under concurrency, data imports, or another service writing SQL directly.

## 9. Entity equality directly impacts Set and Map keys

Java `HashSet` uses `equals()` and `hashCode()` to detect duplicate elements. `HashMap` uses these two methods for keys. In Hibernate, entities go through transient, managed, and detached states; this makes choosing equality an important design point.

### Entities using late-generated IDs

```java
@Entity
public class Label {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String name;
}
```

Upon `new Label()`, the ID is usually absent. After `persist`, the database generates the ID. If `hashCode()` computes directly from the ID, an object added to a `HashSet` before `persist` can change its hash when the ID is assigned; `contains` or `remove` may fail to locate the object in the right bucket.

```java
Set<Label> labels = new HashSet<>();
Label label = new Label();

labels.add(label);
// Persist may assign a new ID to label.
entityManager.persist(label);

// If hashCode depends on the changing ID, Set operations may fail.
```

There are safer equality strategies, such as relying on a truly immutable business key, or comparing IDs only once assigned while keeping the hash code constant. Account for Hibernate proxies and entity inheritance; do not adopt an arbitrary IDE-generated `equals/hashCode`.

### Stable natural/business keys

If an entity has a unique `code` that never changes across its lifecycle, you can use it for equality and avoid hash changes when the DB assigns IDs. However, if `code` can change or is only unique within a tenant, equality must reflect that full scope.

For example, if tags are keyed by `(tenantId, code)`, comparing only `code` can mistakenly treat two tags from different tenants as equal. Equality definitions and unique constraints must match **what counts as the same element in the domain**.

### Can Map keys change?

When a `Map` uses an object as a key, mutating fields involved in `equals()`/`hashCode()` after inserting the key can break lookups. For a Map keyed by an entity property via `@MapKey`, changing that property can also put the map and entity state out of sync.

If a key must change, consider:

1. An explicit procedure: remove the old entry, update the key, reinsert the entry.
2. Using a stable immutable key and storing the display label in the value.
3. Using an association entity with its own ID when key changes are an important business operation.

## 10. Updating managed collections and dirty checking

Within a transaction, Hibernate tracks managed collections. When adding, removing, or moving positions, changes can be synchronized at flush.

Example:

```java
@Transactional
public void updateDocument(Long id) {
    Document doc = em.find(Document.class, id);
    if (doc == null) {
        throw new IllegalArgumentException("Document does not exist");
    }

    doc.getTags().add("orm");
    doc.getSteps().add("Verify results");
    doc.getTranslatedTitles().put("fr", "Guide Hibernate");
    // No need to call persist(doc) again since doc is already managed.
}
```

The SQL outcome may include inserting a row into the tag table, inserting and/or updating positions in the list table, and inserting/replacing a value in the Map table. **The exact SQL statement count is not fixed**: it depends on collection type, table, keys, Hibernate version, batching, and provider optimizations.

### No need to replace the entire collection object to update

For a managed entity, the clean way is usually modifying the existing collection's contents:

```java
doc.getTags().clear();
doc.getTags().addAll(updatedTags);
```

However, `clear/addAll` can cause Hibernate to issue many SQL statements and is not necessarily as efficient as computing the exact elements to add/remove.

A setter assigning a new instance:

```java
// Be cautious if Hibernate is managing the old wrapper:
this.steps = new ArrayList<>(newSteps);
```

can be especially problematic when the collection has `orphanRemoval = true`; in certain mappings Hibernate detects that the tracked collection reference is no longer held by the owning entity. Designing domain APIs that mutate elements on the existing collection makes behavior easier to reason about.

### `orphanRemoval` and `cascade`

With `@OneToMany(orphanRemoval = true)`, removing a child entity from the collection can mark that entity for deletion from the database. This is completely different from deleting an entry in a many-to-many join table.

- Removing an element from a many-to-many `Set<Tag>` typically deletes only the **link** between Article and Tag.
- Removing a `BoardTask` from `TaskBoard.tasks` with `orphanRemoval = true` can delete **the task entity itself**, since the task is considered owned by the board.
- Removing a value from `@ElementCollection` deletes the value row, because values have no independent entity lifecycle.

Choose cascade/orphanRemoval based on business ownership, not on whether the field is a `Set` or a `List`.

## 11. Both sides of a relationship and mapping ownership

Example bidirectional relationship where `Project` has many `Task`s:

```java
@Entity
public class Project {

    @Id
    private Long id;

    @OneToMany(mappedBy = "project")
    private Set<Task> tasks = new HashSet<>();

    public void addTask(Task task) {
        tasks.add(task);
        task.setProject(this);
    }

    public void removeTask(Task task) {
        tasks.remove(task);
        task.setProject(null);
    }
}
```

and:

```java
@Entity
public class Task {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "project_id")
    private Project project;

    public void setProject(Project project) {
        this.project = project;
    }
}
```

This pattern illustrates helpers keeping both sides consistent; real entities also need constructors, lifecycle handling, and suitable ID/equality.

In `@OneToMany(mappedBy = "project")`, the `Task.project` side owns the foreign key. Calling only `project.getTasks().add(task)` without updating `task.project` can result in the mapping not synchronizing as intended.

The rule **keep both sides of a relationship consistent** applies to `Set`, `List`, and `Map` alike. Collection type does not replace `mappedBy`, `@JoinColumn`, or the responsibility to update the owner.

For bidirectional many-to-many associations, likewise distinguish the side declaring `@JoinTable` from the side using `mappedBy`. When synchronizing both sides, ensure code neither inserts duplicate links nor accidentally cascades remove onto shared entities.

## 12. List, bag, and fetching multiple collections in Hibernate

An important Hibernate term is **bag**. A bag is a collection that can contain duplicate elements, yet does not maintain **a persisted, meaningful index position** like an indexed list.

In typical Hibernate mappings, a `List` without `@OrderColumn` may be handled with bag semantics; Hibernate supports different configurations in some versions and association types. Thus, a `List` field **does not prove** you have an indexed list.

### Why do bags affect fetching?

Suppose a query tries to fetch-join two bag collections simultaneously:

```java
select p
from Project p
left join fetch p.comments
left join fetch p.attachments
where p.id = :id
```

In Hibernate, certain cases throw `MultipleBagFetchException` when fetch-joining multiple bags at once. The reason is that the JOIN multiplies rows and Hibernate lacks enough information to reconstruct the bags unambiguously.

**Changing every List to a Set just to dodge the error is rarely the right architectural fix.** `Set` may help Hibernate deduplicate in the object model, but the SQL query can still produce a Cartesian product transferring huge numbers of rows when fetch-joining multiple collections.

Options to consider based on the use case:

- Fetch only the collection actually needed in a single query.
- Load separate collections in separate queries within the same unit of work.
- Use batch fetching or subselect fetching when suitable for the Hibernate version.
- Use DTOs/projections for screens needing tabular or summary data.
- Measure actual SQL and returned row counts before optimizing.

### N+1 is not solved by Java collection type

`Set`, `List`, and `Map` can all be lazy collections. Loading 100 projects and accessing each project's collection inside a loop can trigger many `SELECT`s (N+1). Choosing a fetch plan, entity graph, join fetch, batch size, or projection is what significantly determines round-trips.

Choose the collection type by domain semantics, then design queries around read requirements.

## 13. Ordering, uniqueness, and write performance

Mapping decisions carry different costs when writing data.

### Set and membership mutations

When a Set is mapped with a join table having proper keys, Hibernate can pinpoint which link rows to insert/delete. The concrete collection structure, equality stability, and mapping determine how efficiently changes are tracked.

`Set` is not automatically faster than `List` in every situation. Some bag mappings or collections lacking element keys can force Hibernate to delete and recreate many rows; actual behavior depends on version and table shape.

### List with `@OrderColumn` and reorder cost

With a list:

```text
[ A, B, C, D ]
```

moving `D` to the front:

```text
[ D, A, B, C ]
```

can alter the positions of many rows. The ORM must synchronize the `position` values. With thousands of elements and frequent drag-and-drop operations, consider a design storing a separate `rank` instead of updating many consecutive indexes, depending on UI and consistency needs.

### Map and key-based updates

`map.put("vi", title)` clearly expresses replacing the Vietnamese translation. If a document has a unique `vi` key, Hibernate can reflect the change on that entry. However, the database still needs a unique constraint to prevent two concurrent transactions from creating two rows with the same key.

When the map key is a property of the value entity, changing the key may require updating the relationship rather than a simple `put`. That is why stable keys should be preferred.

### Very large collections

If an entity has hundreds of thousands of elements:

- Loading the entire collection just to add one element can consume excessive memory.
- Reordering a large `List` can generate many `UPDATE`s.
- Mapping a one-to-many relationship as a gigantic aggregate may not fit transactional boundaries.
- Operating directly via repository/queries on the child entity or batch operations may be much better than always manipulating the whole collection.

Do not let the convenience of `Set/List/Map` force Hibernate to load every element on every request.

## 14. Map and List do not replace an association entity model

A relationship with its own information such as `addedAt`, `addedBy`, `quantity`, `position`, or `status` may need an **association entity**.

Example of a playlist:

```text
Playlist
  -> PlaylistItem(position=0, track=Track#10, addedAt=...)
  -> PlaylistItem(position=1, track=Track#15, addedAt=...)
  -> PlaylistItem(position=2, track=Track#10, addedAt=...)
```

With `Set<Track>`, the second occurrence of `Track#10` would be deduplicated away. With `List<Track>`, duplicates and order can be represented, but there is no natural place to store `addedAt`/`addedBy` per **occurrence**.

A `PlaylistItem` entity with its own `@Id`, `@ManyToOne` to `Playlist` and `Track`, plus a position column expresses these requirements far more clearly.

```java
@Entity
@Table(name = "playlist_items")
public class PlaylistItem {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "playlist_id")
    private Playlist playlist;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "track_id")
    private Track track;

    @Column(name = "position", nullable = false)
    private Integer position;

    @Column(name = "added_at", nullable = false)
    private Instant addedAt;

    protected PlaylistItem() {}
}
```

In this model, `List<PlaylistItem>` can be loaded using `@OrderBy("position ASC")` or `order by i.position`. The application explicitly updates `position` when users reorder, and adds an appropriate constraint if each position within a playlist must be unique.

**Rule:** if an item in a collection has its own lifecycle, metadata, or ownership, consider turning it into an entity instead of cramming all logic into the container type.

## 15. Avoid confusing UI presentation order with storage order

Some screens always display a list alphabetically:

```text
Tags: Hibernate, Java, ORM
```

This is purely **presentation**, not necessarily user-controlled manual sorting. The domain can still be `Set<Tag>` while the view builds a sorted list:

```java
List<Tag> sortedTags = article.getTags().stream()
    .sorted(Comparator.comparing(Tag::getCode))
    .toList();
```

In older Java without `Stream.toList()`, use `collect(Collectors.toList())`. This sort produces display data without altering the entity's membership rules.

Conversely, for a sequence of workflow steps, swapping two steps changes execution order. There, order **is domain data**, so there must be a persisted position column or order property.

Ask: “If the user reopens the page tomorrow, would two items swapping places make the business result wrong?” If yes, model order persistence explicitly.

## 16. Collection types and domain APIs

Let entities expose methods expressing business rules instead of forcing external code to mutate collections freely.

With Set:

```java
public boolean addMember(Member member) {
    return members.add(member);
}
```

The boolean return value indicates whether adding actually modified the Set.

With List:

```java
public void moveTask(int fromIndex, int toIndex) {
    Task task = tasks.remove(fromIndex);
    tasks.add(toIndex, task);
}
```

Each call expresses a positional change.

With Map:

```java
public void setTranslation(String locale, String text) {
    if (locale == null || locale.isBlank()) {
        throw new IllegalArgumentException("Locale is required");
    }
    translations.put(locale, text);
}
```

This is a key-based assignment, not arbitrarily appending to the end.

Real helpers can also check permissions, enforce element limits, synchronize both sides of associations, and guard against key mutation. Those checks belong to the domain; Hibernate handles mapping and state tracking.

### Should collections be returned directly?

Returning a mutable collection from `getTags()` is a simple illustration. In complex domains, you may want to expose only a read-only view and require mutations through helpers. Avoid breaking Hibernate's wrapper management if structurally modifying collections by replacing the field outright.

For example, consider:

```java
public Set<Tag> viewTags() {
    return Collections.unmodifiableSet(tags);
}
```

Callers can read membership without arbitrarily adding/removing; the entity still has `addTag`/`removeTag` controlling changes. Keep in mind that copying/views, lazy loading, and serialization all must align with transaction boundaries.

## 17. JPQL queries with Set, List, and Map

In JPQL, a collection field is an entity path. You can join to access elements; with Map, expressions retrieve keys and values.

### Set: joining by element

```java
List<Article> articles = em.createQuery(
        "select distinct a from Article a " +
        "join a.tags t where t.code = :tagCode",
        Article.class)
    .setParameter("tagCode", "hibernate")
    .getResultList();
```

The query does not depend on whether `tags` is a `HashSet` or a specific wrapper, but on the association mapping to the `Tag` entity.

### List with order column: reading the position

With `Document.steps` using `@OrderColumn`, JPQL supports `INDEX` for list join variables in appropriate contexts:

```java
List<Object[]> rows = em.createQuery(
        "select index(s), s from Document d " +
        "join d.steps s where d.id = :id " +
        "order by index(s)",
        Object[].class)
    .setParameter("id", documentId)
    .getResultList();
```

Here `INDEX(s)` denotes the position in the mapped list, not an SQL syntax referencing physical table names. How the provider executes the query depends on the list mapping actually having an index.

### Map: retrieving keys and values

```java
List<Object[]> rows = em.createQuery(
        "select key(t), value(t) from Document d " +
        "join d.translatedTitles t where d.id = :id",
        Object[].class)
    .setParameter("id", documentId)
    .getResultList();
```

Each row contains the locale code and corresponding title. `KEY(t)` and `VALUE(t)` are JPQL map-access constructs; they do not require SQL column names to match Java variable names.

### Do not mistakenly assume `JOIN FETCH` is always best

Fetch-joining multiple collections can multiply rows. When displaying a paginated list of documents with tags and translations, DTOs/projections, proper pagination, or separate queries are usually much easier to control than fetching the entire entity tree.

## 18. Tenant-scoped rules for Map keys

In multi-tenant applications, a Map key may only be unique within each tenant.

For instance, `Map<String, Price>` keyed by `sku` is only valid if a product has one price per SKU within the defined owner scope. If prices are shared system-wide, the key might need currency, market, or tenant as well.

```text
Map key = sku                  -> valid if sku is sufficiently unique.
Map key = (tenantId, sku)      -> when keys span multiple tenants.
Map key = (sku, currency)      -> when prices vary by currency.
```

A Map with an underspecified key can **silently overwrite valid entries**: `put("SKU-01", priceUsd)` followed by `put("SKU-01", priceVnd)` leaves only one value. The bug is not in Hibernate; it is choosing the wrong business key.

Similarly, `Set<Member>` needs an equality rule capable of distinguishing two memberships across two organizations. Ensure uniqueness scope in Java matches the database primary/unique key.

## 19. Common mistakes and how to fix them

### Mistake A: using Set to store a playlist with repeated songs

`Set<Track>` deduplicates by equality. If users want the same song to appear twice, use `List<PlaylistItem>` or an occurrence model with its own ID.

### Mistake B: using List without persisting order

Merely declaring `List<Step>` and assuming positions survive reloads. Fix with `@OrderColumn` if users manually arrange order, or `@OrderBy`/query sorting when order derives from stored attributes.

### Mistake C: using `@OrderBy` to save drag-and-drop

`@OrderBy("createdAt ASC")` only sorts by timestamp; `Collections.swap` does not update `createdAt`. If drag-and-drop order is data, use an order column or an explicitly updated `rank` field.

### Mistake D: Set still contains business duplicates

Two entities share the same code, yet `equals` keeps default reference comparison. `Set` can retain both. Define stable equality or use a business key, paired with a corresponding DB unique constraint.

### Mistake E: hash code changes after persist

An entity has `@GeneratedValue` and `hashCode` depends on an initially null ID. Once the ID is assigned, elements in a HashSet/HashMap may no longer be looked up properly. Design equality/hashCode for the whole entity lifecycle.

### Mistake F: Map key mutates without re-keying

A Map keyed by `Translation.locale` contains `"vi" -> translation`. Changing the `locale` property to `"en"` does not automatically change the key in the Java Map. Use immutable keys or an explicit re-key operation.

### Mistake G: picking Map when multiple values share a key

Each Map key holds at most one value. If a product has three prices in the same currency across three regions or three time periods, `Map<Currency, Price>` cannot express it. Use a composite key, a list of prices with metadata, or a dedicated entity.

### Mistake H: assuming `LinkedHashSet` saves order to the database

`LinkedHashSet` insertion order is a Java memory property, not a mapping order. For stable display ordering, sort explicitly; for user-reordered persistence, revisit the domain type and order persistence.

### Mistake I: relying solely on Set/Map to block database duplicates

Two independent transactions can write the same key pair across separate sessions. The database still needs primary/unique constraints matching the scope.

### Mistake J: using `cascade = ALL` in many-to-many and deleting shared entities

Tags/Roles can be shared across many owners. Cascading REMOVE from an owner to Tag risks deleting data referenced elsewhere. Usually only remove the link, and handle deleting shared entities as a separate use case.

### Mistake K: replacing a managed collection while orphanRemoval is active

Assigning a new object to a collection field can make Hibernate lose the reference to its managed wrapper, causing unexpected flushes or errors. Update collection contents with proper semantics and control child lifecycles.

### Mistake L: changing every List to Set just to avoid MultipleBagFetchException

Set can address one query-reconstruction constraint, but does not stop multi-collection JOINs from multiplying rows. Keep domain-appropriate types and adjust fetch strategies.

### Mistake M: reading a lazy collection after the Session closes

`Set`, `List`, and `Map` can all be lazy-loaded. If uninitialized and the entity is detached, access can throw `LazyInitializationException`. Fetch needed data inside a transaction or use appropriate DTOs/projections.

### Mistake N: passing entity objects across Sessions and assuming collections stay managed

An entity and its collections obtained from a closed Session become detached in that context. Mutating detached collections does not automatically flush in another transaction; load the managed entity and apply changes, or merge with full awareness of state, cascade, collections, and concurrency.

## 20. Comprehensive scenario: designing relationships for an e-learning platform

An online course has:

- Multiple instructors, without assigning the same instructor twice.
- Multiple chapters in an editorial learning order.
- Course titles in multiple languages.
- Multiple replays of the same video in the study schedule.

Suitable types:

| Property | Suggested model | Core constraint |
| --- | --- | --- |
| `instructors` | `Set<Instructor>` | An instructor cannot be assigned twice to the same course |
| `chapters` | `List<Chapter>` + `@OrderColumn` or `position` field | Chapter order is persisted |
| `localizedTitles` | `Map<String, String>` | Each course has one title per locale |
| `playbackSchedule` | `List<PlaybackItem>` | Multiple occurrences of the same video are allowed |

In the DB, you might have:

```text
course_instructors(course_id, instructor_id)
    UNIQUE(course_id, instructor_id)

course_chapters(course_id, position, chapter_id)
    chapter position protected and maintained appropriately

course_titles(course_id, locale, title)
    UNIQUE(course_id, locale)

playback_items(id, course_id, video_id, position, start_time)
    id identifies each occurrence; video_id is allowed to repeat
```

If a user removes an instructor from `course.instructors`, normally remove **the link**; do not delete the instructor account from the system. If deleting a chapter owned by the course, an orphan removal policy may fit depending on the model. To edit the Vietnamese title, call `localizedTitles.put("vi", ...)`. To replay the same video at two slots, create two distinct `PlaybackItem`s.

Choosing the right collection type creates a meaningful API and avoids having to “fix data” after saving because the model permitted or forbade the wrong behavior.

## 21. Self-check questions

**1. A user may hold each permission only once, yet the UI always shows permissions alphabetically. Use Set or List?**

Usually use `Set<Permission>` to express no duplicates, then sort on display or via an appropriate query. Alphabetical order is a presentation rule rather than a user-stored position.

**2. A list of guide steps can be dragged and dropped and must retain its order after reload. What should be used?**

`List<Step>` with `@OrderColumn` or an explicitly managed position/rank property. Plain `ArrayList` in Java alone is not enough.

**3. Does `@OrderBy("createdAt ASC")` persist an order produced by `Collections.swap`?**

No. `@OrderBy` sorts by the `createdAt` property. To persist manual reordering, change the data used for sorting or add a position column.

**4. A document has at most one title per locale. Which type should be used?**

`Map<String, String>` is the natural choice. A `UNIQUE(document_id, locale)` constraint protects database data.

**5. Why could a Set<Tag> still end up containing two tags with the same name?**

Because `Set` uses `Tag`'s equality; if the entity does not define equality according to domain rules or names are not unique, Java may treat them as two distinct elements.

**6. Should you always use Set to avoid MultipleBagFetchException?**

No. Keep collection types faithful to the domain and design how you fetch; fetch-joining multiple collections can still generate huge SQL row counts.

**7. How does `@MapKey(name = "locale")` differ from `@MapKeyColumn(name = "locale")`?**

`@MapKey` uses a property of the value entity as the key; `@MapKeyColumn` maps an independent key column in the collection/relationship table per configuration.

**8. A playlist may contain the same song at positions 2 and 5, each occurrence having different notes. Which model?**

`List<PlaylistItem>` with a `PlaylistItem` entity carrying an ID and its own metadata for each occurrence. `Set<Track>` would drop meaningful duplicates.

**9. Why does the database still need a unique constraint when Java already uses Set?**

A Java Set only protects one in-memory collection under a single equality rule. The database must enforce uniqueness across concurrent transactions, multiple instances, and other write paths.

**10. Can HashMap be used if display order must be deterministic?**

You can use Map for key-lookup semantics, but `HashMap` does not guarantee order; sort separately or store order metadata if ordering is a business requirement.

## 22. Final guidelines for choosing a type

| Design question | If the answer is “yes” | Direction to choose |
| --- | --- | --- |
| Can each element appear only once? | Duplicate-free membership | `Set<E>` |
| Can the same value appear multiple times? | Repetition is meaningful | `List<E>` or occurrence entity |
| Is position in the collection data itself? | Drag-and-drop, workflow steps | `List<E>` and order mapping |
| Is order decided by a field like creation date? | Sort by attribute | `@OrderBy`/query sorting |
| Is there at most one value per key? | Lookup by language code, currency... | `Map<K,V>` |
| Does the link have its own metadata? | Status, position, timestamp, creator | Association entity |
| Must uniqueness hold under concurrency? | Yes | Appropriate DB constraint |
| Is the collection large or loaded frequently? | Yes | Appropriate fetch/query and transaction design |

**Remember:** `Set` expresses **element uniqueness**, `List` expresses **a positional, potentially repeating sequence**, and `Map` expresses **values keyed by a lookup key**. Hibernate does not infer all business rules from the Java type alone: you must also choose order mapping, key mapping, equality, cascade, and database constraints aligned with the domain. When those pieces align, multi-valued models are both easy to use in Java and preserve their exact meaning when persisted and reloaded through Hibernate.
