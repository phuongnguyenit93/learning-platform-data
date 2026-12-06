# How `List`, `Set`, `Map`, and Bag Differ in Mapping Semantics

In Java, `List`, `Set`, and `Map` are all structures for storing multiple elements, yet **how they represent order, duplicate elements, and lookup keys differs greatly**. When mapping these collections to a relational database with JPA/Hibernate, the differences also impact table structure, SQL statements, the ability to preserve order after reloading, and update costs.

Hibernate also has the concept of a **bag**: a collection that allows duplicate elements **without storing a positional index in the database**. Bags are especially prone to confusion because in Java they can be declared with `Collection<T>` or a `List<T>` lacking an index mapping; merely seeing `List` in Java code is not enough to conclude that Hibernate is storing a persistently ordered list.

This lesson belongs to the **Values and Collections** chapter of the *Data Persistence Relational Access ORM Hibernate* module. Examples use Jakarta Persistence (`jakarta.persistence.*`) and Hibernate ORM. Illustrative SQL syntax uses PostgreSQL; column names and how Hibernate executes SQL may vary depending on version, mapping strategy, and DBMS.

## 1. Three questions that determine a collection's semantics

Before adding a collection to an entity, answer:

1. **Are duplicate values allowed?** Can two elements equal under `equals()` appear at the same time?
2. **Does order carry business meaning?** If an element is dragged from third place to first, must the new order remain after closing and reopening the application?
3. **Is a dedicated lookup key needed for each value?** Does the caller want `translations.get("vi")` or just iterate over a list of translations?

An overview:

| Type / semantics | Duplicate elements | Positional order persisted | Lookup key | Use when |
| --- | --- | --- | --- | --- |
| `List` with `@OrderColumn` | Yes | **Yes**; database has a position column | Index `0, 1, 2, ...` | Book chapters, process steps, images with drag-and-drop order |
| `Set` | Not in the Java set, based on `equals/hashCode` | Not by default | The value/element itself | Non-repeating sets of tags, roles, labels |
| `Map<K,V>` | Values `V` may duplicate, **keys `K` must be distinct per Map** | Not by default | `K` | Translations by language, properties by attribute name |
| **Bag** | Yes | **No** | No persisted key/index per occurrence | Multiple duplicate values where order does not matter |

**"Duplicate" values at the Java level and SQL unique constraints are two different things.** `Set` prevents equal elements in memory, whereas the database only truly prevents duplicate rows if the schema has appropriate keys or constraints. Conversely, a bag may allow two equal values, yet an application-designed SQL table may have a constraint making two identical rows impossible to store.

## 2. Java types do not equate directly to database storage

Consider three statements:

~~~java
List<String> chapters = new ArrayList<>();
Set<String> keywords = new HashSet<>();
Map<String, String> titlesByLanguage = new HashMap<>();
~~~

In **Java memory**:

- `List` allows duplicate elements, has indexes, and preserves the element sequence of the list object itself.
- `Set` does not retain elements considered equal by `equals()`. `HashSet` makes no iteration order guarantee.
- `Map` maps each key to a value. Calling `put` with an existing key replaces the old value; `HashMap` makes no iteration order guarantee across entries.

However, a relational database **does not inherently have an indexed list concept**. If you store:

| book_id | heading |
| ---: | --- |
| 7 | Introduction |
| 7 | Configuration |
| 7 | Querying |

you cannot conclude that the "Introduction" row will always be read before "Configuration". **Without `ORDER BY`, SQL does not guarantee result order**, even if one run happens to return rows in insertion order.

To persist order independently of physical row storage order, metadata must be added, such as a position column:

| book_id | chapter_position | heading |
| ---: | ---: | --- |
| 7 | 0 | Introduction |
| 7 | 1 | Configuration |
| 7 | 2 | Querying |

For `Map`, the database must represent the key, for example:

| book_id | language_code | title |
| ---: | --- | --- |
| 7 | vi | Hibernate cơ bản |
| 7 | en | Hibernate Basics |

For `Set` or bag, rows are usually stored in a collection table, while uniqueness or duplication semantics must be examined from both the mapping **and** data constraints.

## 3. `@ElementCollection`: foundation for value collections

JPA uses `@ElementCollection` when an entity owns multiple **basic values** (e.g., `String`, `Integer`) or multiple `@Embeddable` objects. These elements are not independent entities with `@Id` and do not have a separate persistence lifecycle like `@OneToMany`.

Example of a book with multiple keywords:

~~~java
package com.example.library.domain;

import jakarta.persistence.CollectionTable;
import jakarta.persistence.Column;
import jakarta.persistence.ElementCollection;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.Table;
import java.util.HashSet;
import java.util.Set;

@Entity
@Table(name = "books")
public class Book {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 200)
    private String title;

    @ElementCollection
    @CollectionTable(
        name = "book_keywords",
        joinColumns = @JoinColumn(name = "book_id")
    )
    @Column(name = "keyword", nullable = false, length = 50)
    private Set<String> keywords = new HashSet<>();

    protected Book() {
    }

    public Book(String title) {
        this.title = title;
    }

    public void addKeyword(String keyword) {
        keywords.add(keyword);
    }
}
~~~

Rows in `book_keywords` link to `books` via foreign key `book_id`:

~~~text
books                     book_keywords
+----+----------------+   +---------+------------+
| id | title          |   | book_id | keyword    |
+----+----------------+   +---------+------------+
|  7 | Hibernate      |<--|    7    | jpa        |
+----+----------------+   |    7    | persistence|
                         +---------+------------+
~~~

`@CollectionTable` specifies the table storing the collection elements, while `@Column` specifies the column holding the **element value**. If you want to store an entity collection, look to `@OneToMany` or `@ManyToMany`, because `@ElementCollection` is meant for values.

Subsequent examples use distinct entities named `ChapteredBook`, `TaggedBook`, `NotedBook`, and `LocalizedBook` to clearly distinguish each option. In real applications, a single entity may own multiple collections; the notes near the end of this lesson explain the cost of loading multiple collections simultaneously.

## 4. `List` with persisted order: `@OrderColumn`

Suppose a guidebook has chapters that an editor can **drag and drop to reorder**. Order is part of the business data, so a position column is needed.

~~~java
package com.example.library.domain;

import jakarta.persistence.CollectionTable;
import jakarta.persistence.Column;
import jakarta.persistence.ElementCollection;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.OrderColumn;
import jakarta.persistence.Table;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "chaptered_books")
public class ChapteredBook {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 200)
    private String title;

    @ElementCollection
    @CollectionTable(
        name = "book_chapters",
        joinColumns = @JoinColumn(name = "book_id")
    )
    @OrderColumn(name = "chapter_position")
    @Column(name = "heading", nullable = false, length = 200)
    private List<String> chapterHeadings = new ArrayList<>();

    protected ChapteredBook() {
    }

    public ChapteredBook(String title) {
        this.title = title;
    }

    public void appendChapter(String heading) {
        chapterHeadings.add(heading);
    }

    public void moveChapter(int from, int to) {
        if (from == to) {
            return;
        }
        String heading = chapterHeadings.remove(from);
        chapterHeadings.add(to, heading);
    }

    public List<String> getChapterHeadings() {
        return List.copyOf(chapterHeadings);
    }
}
~~~

`@OrderColumn(name = "chapter_position")` tells Hibernate to maintain **each element's index** in the collection table. Under JPA list semantics, position values start at **0** and represent a contiguous sequence. The `chapter_position` column is managed by the provider; business code operates on the `List`.

Initial example:

~~~text
Java List<String>                      Table book_chapters
[0] "Introduction"              -->       book_id=7, position=0, heading="Introduction"
[1] "Configuration"             -->       book_id=7, position=1, heading="Configuration"
[2] "Querying"                  -->       book_id=7, position=2, heading="Querying"
~~~

When calling `moveChapter(2, 0)`:

~~~text
[0] "Querying"
[1] "Introduction"
[2] "Configuration"
~~~

When the managed collection is synchronized, Hibernate must update the stored positions so that reloading yields this order. Depending on mapping and version, the ORM may emit multiple `UPDATE`/`DELETE`/`INSERT` statements; do not assume one Java call `list.add(0, item)` equals a single SQL statement.

### Why is `@OrderColumn` a position-based `List` mapping?

With `@OrderColumn`, order is stored as mutable data. After closing the `EntityManager`, opening a new context, and reloading, Hibernate can order elements by the position column to reconstruct the sequence.

As a result:

- Two chapters with the same heading can still appear at **two different positions**.
- Moving a chapter changes the list order, even when `heading` content does not change.
- Inserting at the beginning of the list may require shifting the positions of many rows.
- Positions should not be modified directly via SQL by business code while Hibernate still manages the collection in an active context.

**The cost of reordering grows with the number of elements that must shift.** If a list holds tens of thousands of elements with frequent mid-list insertions, evaluate whether a contiguous index column fits or whether you should design a dedicated business "sequence number" with gaps, a renumbering strategy, or a child entity with an explicitly managed position field.

### Note when placing a unique constraint on the position column

Logically after commit, a `(book_id, chapter_position)` pair should identify a single position in the list. However, if you add an overly strict `UNIQUE(book_id, chapter_position)` and the ORM swaps multiple rows using separate `UPDATE`s, **transient unique conflicts during reordering** may occur depending on the SQL Hibernate emits and the database's constraint-deferral support.

Therefore, check how the provider updates the collection and your schema strategy before adding indexes/constraints. Merely observing that the final state has unique positions is not enough to conclude every `UPDATE` sequence will succeed under an immediate unique constraint.

## 5. A `List` without `@OrderColumn` can carry bag semantics

This is the most important distinction in Hibernate.

~~~java
@ElementCollection
@CollectionTable(
    name = "book_chapters",
    joinColumns = @JoinColumn(name = "book_id")
)
@Column(name = "heading")
private List<String> chapterHeadings = new ArrayList<>();
~~~

The Java type is still `List<String>`; while operating in memory, you can still call `get(0)`, `add(0, ...)`, or `Collections.swap(...)`. However, **the mapping has no position column**. If Hibernate interprets this mapping with **bag semantics**, the database only knows occurrences of each value, not whether they come first or last.

Thus:

~~~java
chapterHeadings.add("A");
chapterHeadings.add("B");
chapterHeadings.add("A");
~~~

may represent three occurrences in the SQL table, including two rows with `heading='A'`, with no guarantee they will return in order `A, B, A` after closing and reloading the context.

Depending on the Hibernate version and metadata initialization, **a `List` without `@OrderColumn` may be mapped with bag semantics**; in Hibernate 6 versions with `hibernate.mapping.default_list_semantics`, the default or configured option can also affect this case. To keep code from implicitly relying on defaults, whenever order truly matters, **declare index mapping explicitly with `@OrderColumn`**.

Also distinguish a Java `ArrayList` from the persistent collection wrapper provided by Hibernate. When an entity is managed, Hibernate may replace the collection instance or wrap it to track changes. Do not cast the collection field to `ArrayList` or rely on the identity of the initial instance.

## 6. `@OrderBy` sorts on read, without storing list indexes

A collection may need **results read in order of an attribute** without persisting user drag-and-drop order.

Suppose a `BookReview` entity has `createdAt`. To see newest reviews first:

~~~java
@OneToMany(mappedBy = "book")
@OrderBy("createdAt DESC")
private List<BookReview> reviews = new ArrayList<>();
~~~

This is `jakarta.persistence.OrderBy`. The provider applies the ordering expression when loading the collection, typically corresponding to `ORDER BY` in SQL.

Comparing the two annotations:

| Characteristic | `@OrderColumn` | `@OrderBy` |
| --- | --- | --- |
| Basis of order | **Index** stored by the ORM in a position column | Field/expression value of the element |
| Requires separate index column | Yes | No |
| Dragging an element to another position and saving | Persists positional order | Does not automatically change the value used for sorting |
| Sorting by `createdAt DESC` | Does not represent this criterion natively | Suitable |
| Equal sort keys | Position still determines order | Ties may need a secondary criterion for stability |
| Behavior after reload | Follows persisted index | Follows data and sort rules |

If you use:

~~~java
@OrderBy("createdAt DESC, id DESC")
~~~

the secondary criterion `id` breaks ties among records with the same timestamp, provided the fields used in ordering are appropriate and populated. This is still **content-derived order**, not a drag-and-drop index.

For example:

~~~java
reviews.add(0, someOldReview);
~~~

changes the list structure in Java at that moment, but with only `@OrderBy("createdAt DESC")`, Hibernate does not automatically alter `createdAt` to keep that old item first on the next reload.

`@OrderBy` can be used with several collection types, yet **it does not turn a bag into an indexed list**. Nor should loading a `Set` via a sorted query lead you to assume every `Set` implementation (especially `HashSet`) preserves iteration order reliably.

### Ordering inside a collection vs. `ORDER BY` in an outer query

When using JPQL:

~~~java
select b from ChapteredBook b order by b.title
~~~

`order by b.title` only sorts **the list of `ChapteredBook` entities in the query result**; it does not redefine the order of `chapterHeadings` elements inside each book.

These are two separate levels: the order of returned entity rows, and the order of **a collection attribute** belonging to each entity.

## 7. Bag: allows duplicates, does not store position

A **bag** is a *multiset*: each value can appear multiple times, but the order of occurrences is not part of the data model.

Example storing simple note values that may repeat in content and need no order:

~~~java
package com.example.library.domain;

import jakarta.persistence.CollectionTable;
import jakarta.persistence.Column;
import jakarta.persistence.ElementCollection;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.Table;
import java.util.ArrayList;
import java.util.Collection;

@Entity
@Table(name = "noted_books")
public class NotedBook {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ElementCollection
    @CollectionTable(
        name = "book_notes",
        joinColumns = @JoinColumn(name = "book_id")
    )
    @Column(name = "note_text", length = 500)
    private Collection<String> notes = new ArrayList<>();

    protected NotedBook() {
    }

    public void addNote(String note) {
        notes.add(note);
    }
}
~~~

With Hibernate, `Collection<String>` here is a natural way to express a **bag**. Example:

~~~java
book.addNote("Needs review");
book.addNote("Fixed");
book.addNote("Needs review");
~~~

Logically, the bag has:

~~~text
"Needs review"  -> 2 occurrences
"Fixed"         -> 1 occurrence
~~~

The database can store three rows:

| book_id | note_text |
| ---: | --- |
| 7 | Needs review |
| 7 | Fixed |
| 7 | Needs review |

Because there is no position column, you cannot expect the ORM to reliably restore the sequence `Needs review → Fixed → Needs review`. If order is a business requirement, change the model.

### Why can bags be SQL-expensive on update?

With two identical rows in the collection table, if there is no separate row key or position, the ORM may struggle to identify **which exact physical row** to delete when removing one occurrence. Consequently, some bag mappings cause Hibernate to **delete an owner's collection rows and reinsert the remaining ones** when modified, depending on collection table type and row identifiability.

Illustrating one possible execution:

~~~sql
DELETE FROM book_notes WHERE book_id = 7;

INSERT INTO book_notes (book_id, note_text)
VALUES (7, 'Needs review');

INSERT INTO book_notes (book_id, note_text)
VALUES (7, 'Fixed');
~~~

This is **not mandatory SQL for every bag**. Hibernate may use different statements depending on mapping and version. What to remember is that **a bag has no fixed positional key**, so deleting/updating a single occurrence can be harder to optimize than collections with explicit row keys.

### Bag is not a separate interface in Java Collections

Standard Java has no `Bag` interface alongside `List` and `Set`. Hibernate interprets collection semantics from the Java type and metadata. A `List` mapped as a bag still exposes Java `List` methods in memory, yet **has no contract persisting order across load sessions**. That is why you must read both annotations and schema, not just the word `List`.

## 8. `Set`: each element appears at most once per Java equality

When the business requires "a book has a set of keywords, each keyword appearing only once", `Set<String>` is the direct choice.

~~~java
@ElementCollection
@CollectionTable(
    name = "book_keywords",
    joinColumns = @JoinColumn(name = "book_id")
)
@Column(name = "keyword", nullable = false, length = 50)
private Set<String> keywords = new HashSet<>();
~~~

Operations:

~~~java
keywords.add("java");
keywords.add("hibernate");
keywords.add("java");

System.out.println(keywords.size()); // 2
~~~

This relies on `String.equals()` and `String.hashCode()` semantics. With `HashSet`, **iteration order is not guaranteed**.

When persisting to the database, you can design constraints to enforce true uniqueness:

~~~sql
CREATE TABLE book_keywords (
    book_id BIGINT NOT NULL REFERENCES tagged_books(id),
    keyword VARCHAR(50) NOT NULL,
    PRIMARY KEY (book_id, keyword)
);
~~~

The snippet assumes the parent table `tagged_books` has already been created with primary key `id`. This illustrates a schema design when keywords are simple immutable values; other databases or mappings may require different constraints.

**Do not treat a Java `Set` as a substitute for `UNIQUE` in the database.** Another SQL process could insert rows bypassing the Java collection; preventing duplicates across all write paths requires appropriate schema keys or constraints.

### `equals()` and `hashCode()` considerations

For `Set<SomeValueObject>`, objects should have consistent value-based equality rules. For example, two product codes `Sku("A-001")` should be treated as equal if the domain defines them so.

For `Set<SomeEntity>`, the problem is trickier:

- An entity may not yet have an assigned ID when using `@GeneratedValue`.
- `hashCode()` changing after insertion into a `HashSet` can cause `contains` or `remove` to misbehave.
- `equals()` relying on mutable fields makes set membership unstable.
- Hibernate proxies and detached objects require careful equality handling.

Dangerous example if hash depends on a generated ID that changes after persist:

~~~java
Set<Author> authors = new HashSet<>();
Author newAuthor = new Author("An"); // id may be null.

authors.add(newAuthor);
em.persist(newAuthor); // Provider assigns id.

authors.contains(newAuthor); // May return false if hashCode changed.
~~~

There is no single `equals/hashCode` recipe optimal for every entity. However, **never put mutable attributes into a hash in a way that alters an element's bucket inside a set**, and understand the ID lifecycle when using entity collections.

### `Set` is not an automatic solution for ordering

`LinkedHashSet` usually preserves insertion order within **one Java instance**; `TreeSet` sorts via a comparator. Still, that **does not automatically create an order column in the database**. After reloading, data may be read in a different order, or the provider replaces the collection implementation.

If you want a collection ordered by data values, consider `@OrderBy`, Hibernate's sorted-set mappings where appropriate, or sorting after querying. If you want to persist **drag-and-drop order independent of values**, `List` with `@OrderColumn` is usually right.

## 9. `Map`: a dedicated key to look up a value

A `Map<K,V>` has different semantics from `List` and `Set` because each entry holds a **key** and a **value**. For instance, a book has titles by language code:

~~~text
"vi" -> "Cẩm nang Hibernate"
"en" -> "Hibernate Handbook"
"ja" -> "Hibernate 入門"
~~~

In Java:

~~~java
Map<String, String> titles = new HashMap<>();
titles.put("vi", "Cẩm nang Hibernate");
titles.put("en", "Hibernate Handbook");

System.out.println(titles.get("vi")); // Cẩm nang Hibernate
~~~

Calling:

~~~java
titles.put("vi", "Sách Hibernate");
~~~

**replaces the value** for key `"vi"`; two `"vi"` keys cannot appear in the same map. Meanwhile, two different keys are allowed to share the same value.

### Mapping `@ElementCollection` and `@MapKeyColumn`

~~~java
package com.example.library.domain;

import jakarta.persistence.CollectionTable;
import jakarta.persistence.Column;
import jakarta.persistence.ElementCollection;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.MapKeyColumn;
import jakarta.persistence.Table;
import java.util.HashMap;
import java.util.Map;

@Entity
@Table(name = "localized_books")
public class LocalizedBook {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ElementCollection
    @CollectionTable(
        name = "book_localized_titles",
        joinColumns = @JoinColumn(name = "book_id")
    )
    @MapKeyColumn(name = "language_code", length = 10)
    @Column(name = "localized_title", length = 200)
    private Map<String, String> titlesByLanguage = new HashMap<>();

    protected LocalizedBook() {
    }

    public void putTitle(String language, String title) {
        titlesByLanguage.put(language, title);
    }

    public String titleIn(String language) {
        return titlesByLanguage.get(language);
    }
}
~~~

The `language_code` column holds the **key**, and `localized_title` holds the **value**:

| book_id | language_code | localized_title |
| ---: | --- | --- |
| 7 | vi | Cẩm nang Hibernate |
| 7 | en | Hibernate Handbook |
| 7 | ja | Hibernate 入門 |

If you need to guarantee each book has at most one title per language, the schema can use the key:

~~~sql
CREATE TABLE book_localized_titles (
    book_id BIGINT NOT NULL REFERENCES localized_books(id),
    language_code VARCHAR(10) NOT NULL,
    localized_title VARCHAR(200),
    PRIMARY KEY (book_id, language_code)
);
~~~

This assumes the parent table is already created. The `(book_id, language_code)` constraint protects key uniqueness even against direct SQL operations.

**`@MapKeyColumn` is not `@Column`.** For `Map<String,String>` in the example, `@MapKeyColumn` names the **key** column (`language_code`), whereas `@Column` names the **value** column (`localized_title`).

### Choosing keys with stable semantics

For a map, keys should have proper comparison rules (`equals/hashCode`, or a comparator in certain Java implementations) and stay stable while the entry exists. If a key is a mutable object and is mutated after being placed in a `HashMap`, lookups can fail just like with `HashSet`.

`Map` iteration order is a separate concern. `HashMap` guarantees no order; `LinkedHashMap` preserves iteration order in Java but does not add an SQL index column. A `Map` is fundamentally aimed at **lookup by key**, not representing a persistently ordered list.

## 10. `@MapKey` and `@MapKeyColumn` are not the same

For a value collection `Map<String,String>`, `@MapKeyColumn` typically stores the key in its own column of the collection table. Yet when **the value is an entity**, you may want the key taken from an existing attribute of that entity.

For example, a book has multiple editions, and each `Edition` has an `isbn` code.

~~~java
@Entity
@Table(name = "editions")
public class Edition {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "book_id", nullable = false)
    private CatalogBook book;

    @Column(name = "isbn", nullable = false, unique = true)
    private String isbn;

    protected Edition() {
    }
}
~~~

On the `CatalogBook` entity:

~~~java
@OneToMany(mappedBy = "book")
@MapKey(name = "isbn")
private Map<String, Edition> editionsByIsbn = new HashMap<>();
~~~

Meaning:

- `@MapKey(name = "isbn")` uses the `Edition.isbn` attribute as the map key on load.
- `isbn` is already a mapped column on the `Edition` entity; there does not need to be a second key column just for the `Map`.
- `@MapKeyColumn` is a different option, used when the key is stored **separately in the collection/join table** under the corresponding mapping.
- `mappedBy = "book"` means the `Edition.book` side owns the FK relationship; merely adding an entry to the map without updating the owning side can leave the two sides inconsistent.

**Warning about mutable `@MapKey`:** if `Edition.isbn` is changed on a managed entity, Hibernate does not automatically guarantee updating **the key already sitting in the Java map** right away. The in-memory collection may still hold the old key. Therefore, choose a stable map key or proactively keep the map synchronized and define key-change rules.

### `Map` does not turn entity values into value objects

`Map<String,Edition>` is an **entity-association** collection; `Edition` still has its own entity ID, transactions, and lifecycle. Conversely, a `Map<String,String>` annotated with `@ElementCollection` holds values without entity IDs.

Both are Java `Map`s, yet the mapping kind (*element collection* vs. *association*) dictates the relational schema and how Hibernate writes data.

## 11. Entity relationships: `@OneToMany` and `@ManyToMany` add constraints

Earlier examples mostly used `@ElementCollection`. When elements are entities, distinguish **collection semantics** from **database relationship semantics**.

For example, an author has many articles:

~~~java
@Entity
public class Article {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "author_id", nullable = false)
    private Author author;

    protected Article() {
    }
}
~~~

In `Author`:

~~~java
@OneToMany(mappedBy = "author")
private List<Article> articles = new ArrayList<>();
~~~

Here:

- `Article` is an entity with its own key.
- FK `article.author_id` identifies which author an article belongs to.
- `mappedBy` indicates the relationship is managed on the `Article.author` side.
- The word `List` does not give articles a position column. Without index mapping or explicit ordering, do not rely on reload order.

Important detail: **elements in `@OneToMany` have their own IDs**. Adding the same `Article` entity twice to a Java bag/list does not mean the database can store two different relationship rows pointing to the same article, because each `Article` row has only one `author_id` FK. Bag semantics allowing duplicates in a collection **do not override schema relationship constraints**.

With `@ManyToMany`, a join table holds FKs to both sides; uniqueness of a key pair depends on the mapping and constraints on the join table. If the link itself needs attributes like quantity, order, timestamp, or its own status, it is usually better to promote **the join table to an association entity** instead of using plain `@ManyToMany`.

### Cascading and removing elements

- `@ElementCollection`: value rows belong to the owning entity's lifecycle. Removing a value from a managed collection changes the stored collection content when the transaction is successfully synchronized.
- `@OneToMany`: elements are entities. Removing a reference from the collection does not always mean deleting the entity row; you must check the owning side, `cascade`, `orphanRemoval`, and FK constraints.
- `@ManyToMany`: removing an element from one side usually means removing the relationship row in the join table, not necessarily deleting the entity on the other side.

Do not pick `Set` or `List` as a substitute for understanding `mappedBy`, cascade, or orphan removal. Collection semantics and lifecycle are **two related but separate layers of rules**.

## 12. Comparing database data shapes

Suppose book #7 has four kinds of data:

~~~text
Ordered chapters:    ["A", "B", "A"]
Unique keywords:     {"java", "jpa"}
Localized titles:    {"vi":"Sách Java", "en":"Java Book"}
Bag of notes:        ["draft", "done", "draft"] (order not required)
~~~

The tables can be designed as follows:

~~~text
BOOK_CHAPTERS                          BOOK_KEYWORDS
+---------+----------+---------+       +---------+----------+
| book_id | position | heading |       | book_id | keyword  |
+---------+----------+---------+       +---------+----------+
| 7       | 0        | A       |       | 7       | java     |
| 7       | 1        | B       |       | 7       | jpa      |
| 7       | 2        | A       |       +---------+----------+
+---------+----------+---------+

BOOK_LOCALIZED_TITLES                   BOOK_NOTES
+---------+-------+-----------+         +---------+-----------+
| book_id | lang  | title     |         | book_id | note      |
+---------+-------+-----------+         +---------+-----------+
| 7       | vi    | Sách Java |         | 7       | draft     |
| 7       | en    | Java Book |         | 7       | done      |
+---------+-------+-----------+         | 7       | draft     |
                                        +---------+-----------+
~~~

In an **indexed list**, the key identifying a position usually consists of owner and index. In a **map**, the key identifying an entry usually consists of owner and map key. With a **value set**, owner and value can identify membership if the data allows such a key. With a **bag**, the same owner and same value can appear multiple times, so that pair does not uniquely identify a single *occurrence*.

This is why collection choice affects both SQL and whether Hibernate can identify which row changed.

## 13. `add`, `remove`, `set`, and `put` operations are not equivalent

Assuming collections are managed by Hibernate and all changes occur inside an appropriate transaction:

| Java operation | Semantics | Possible storage consequence |
| --- | --- | --- |
| `list.add(0, x)` with `@OrderColumn` | Inserts at start, shifts positions of other elements | Inserts row and adjusts multiple indexes |
| `list.set(1, x)` with `@OrderColumn` | Replaces value at position 1 | Updates value or replaces row at index |
| `set.add(x)` with an element already equal to an existing one | Does not add a new element | No membership change to persist |
| `set.remove(x)` | Removes membership by equality | Deletes corresponding row/link when ORM syncs |
| `map.put(k, v)` with existing key | Overwrites value for that key | Updates the entry associated with the key |
| `bag.add(x)` when x already exists | Adds **another occurrence** | May insert a duplicate-value row |
| `bag.remove(x)` when x appears multiple times | Per `Collection.remove(Object)`, removes one matching element in memory | ORM must sync occurrence count; can cost many SQL statements |
| `list.sort(...)` when list has `@OrderColumn` | Changes order in memory | May rewrite indexes if order changed |
| `list.sort(...)` with only `@OrderBy` | Temporarily reorders Java objects | Does not change the attribute used in `ORDER BY` |

**Actual SQL statements are decided by Hibernate** and can vary by mapping, version, batching mode, and collection state. The table above describes semantics and potential costs, not a guarantee of exact SQL counts.

### Be careful with `remove(int)` vs. `remove(Object)`

With `List<Integer>`, the call:

~~~java
list.remove(1);
~~~

is interpreted by Java as **removing at index 1** if the `remove(int)` overload is resolved, not "removing the Integer value 1". If you want to remove by value, call explicitly:

~~~java
list.remove(Integer.valueOf(1));
~~~

This difference is standard Java Collections behavior, yet it directly affects which exact changes the ORM must persist.

## 14. Impact of duplicates when loading via JOIN

A `JOIN` query across two collections can produce many result rows due to the Cartesian product of relationships.

For example, one `Book` with 3 notes and 4 reviews:

~~~text
1 book × 3 notes × 4 reviews = 12 intermediate SQL rows
~~~

That is a normal property of JOINs across one-to-many relationships. With **multiple bags**, however, Hibernate faces an extra problem: bags lack an index or separate key per occurrence to tell when two duplicate rows represent **true bag duplicates** versus rows multiplied by JOINing another collection.

Consequently, some Hibernate queries simultaneously `JOIN FETCH`ing multiple bags are rejected with:

~~~text
MultipleBagFetchException: cannot simultaneously fetch multiple bags
~~~

Example attempting to fetch two bags of the same entity at once:

~~~java
select b
from NotedBook b
left join fetch b.notes
left join fetch b.comments
where b.id = :id
~~~

This is illustrative JPQL; `comments` is assumed to be another bag collection mapped on `NotedBook`. The issue is not the single `left join` syntax, but **fetching multiple bags simultaneously**.

Solutions depending on requirements:

- Fetch one collection via join and load the other collection in a separate query.
- Use Hibernate batch fetching or subselect fetching when appropriate.
- Query a DTO/projection containing just the data to display instead of loading all collections in one statement.
- Redesign a collection to an indexed list or set **only when the domain genuinely matches those semantics**.

**Do not switch `List` to `Set` just to dodge `MultipleBagFetchException` if the data must preserve duplicates.** Doing so can drop duplicate elements by equality and alter business results. Even if the query stops throwing an error, join-fetching multiple collections can still produce huge SQL result sets and hurt performance.

## 15. Lazy loading, N+1, and transaction scope

Entity collections and element collections can often be lazy-loaded depending on mapping and query style. Suppose we fetch 100 books and iterate over all keywords:

~~~java
List<TaggedBook> books =
    em.createQuery("select b from TaggedBook b", TaggedBook.class)
      .getResultList();

for (TaggedBook book : books) {
    System.out.println(book.getKeywords().size());
}
~~~

If each collection is unloaded and Hibernate runs a separate query per book, the application can hit the **N+1 query** problem: one query to fetch the list of books, followed by many extra queries.

Choosing `List`, `Set`, `Map`, or bag **does not automatically eliminate N+1**. Consider fetch strategy and access scope:

- Load only the collections needed for the current screen or business operation.
- Use fetch joins appropriately when the number of collections and related rows is small.
- Use batch fetching, subselect, or DTO projections per Hibernate configuration when needed.
- Control element counts to avoid loading a huge collection just to compute a count or check existence.
- Keep data access operations inside an appropriate persistence context and transaction scope.

Once the context closes, accessing an unloaded lazy collection can trigger `LazyInitializationException`. Do not solve this by changing every collection to `EAGER`; blanket eager fetching increases query costs and introduces other fetching issues.

## 16. Additional options: value-ordered collections

Sometimes you want **sorting by value** without a user drag-and-drop index. Options include:

- `@OrderBy`: provider defines read order by attribute/value, usually via SQL `ORDER BY`.
- `SortedSet` or `SortedMap`: Java provides comparator/natural ordering; Hibernate supports specialized sorted mappings in certain configurations, such as `@SortNatural` or `@SortComparator`.
- Query returning a sorted DTO via JPQL/SQL `ORDER BY`, then building the collection on the application side.

These three approaches differ from `@OrderColumn` in that **order is computed from criteria** or query results, rather than storing a contiguous position for each occurrence.

Example of reviews ordered by timestamp:

~~~java
@OneToMany(mappedBy = "book")
@OrderBy("createdAt ASC, id ASC")
private List<BookReview> reviews = new ArrayList<>();
~~~

If a user wants to drag an "older review" ahead of a newer one without changing `createdAt`, `@OrderBy` cannot express that intent. In that case, you need a separately persisted order model, such as an indexed list or a domain position field on the child entity.

Sorting annotations such as `@SortNatural` are **Hibernate-specific**, distinct from the standard Jakarta Persistence API. Choose according to your project's portability goals.

## 17. Collection type also determines how changes are detected

When Hibernate loads a collection, it tracks state to synchronize changes on flush. How elements are identified relates to collection semantics:

- **Indexed list:** has positions, so membership and indexes can be compared. Reordering changes indexes even if values stay the same.
- **Set:** membership changes are based on equality. An element with an unstable hash causes the Java collection to misbehave before Hibernate even sees it.
- **Map:** changes by key and value; keys must be stable. Changing a key typically means deleting the old entry and adding a new one.
- **Bag:** allows multiple copies by value; lacking an index makes it hard for the ORM to pinpoint a specific occurrence, especially when database rows lack a dedicated key.

With collections of mutable `@Embeddable`s, inspect `equals`, snapshot strategy, and how components are edited. With collections of entities, check IDs, equality, proxies, and relationship ownership. Do not reduce every dirty-checking issue to "add a setter" or "change Collection to List"; collection semantics, managed state, and actual mapping determine synchronization behavior.

### Is replacing the collection instance safe?

Operate on the collection owned by the entity:

~~~java
book.getKeywords().add("hibernate");
~~~

rather than arbitrarily replacing the whole field:

~~~java
book.setKeywords(new HashSet<>(incomingKeywords));
~~~

Replacing the field can cause Hibernate to lose its old collection wrapper, affecting tracking, cascade/orphan removal, or generating more SQL, depending on mapping and entity state. That **does not mean replacing a collection is always wrong**, yet when managing aggregates it is usually safer to expose domain methods that modify membership of the existing collection.

With `@OneToMany(orphanRemoval = true)`, replacing the collection reference outright on a managed entity can cause errors while Hibernate tracks orphans. Methods like `addChild`/`removeChild` also keep both sides of a bidirectional relationship synchronized.

## 18. Choosing a collection from business questions

Typical requirements:

| Requirement | Starting choice | Why |
| --- | --- | --- |
| User drags and drops document chapter order | `List` + `@OrderColumn` | Position is part of the data to persist |
| Keywords must not duplicate | `Set<String>` | Membership semantics, no multiple copies of the same keyword |
| Notes may duplicate and order has no meaning | Bag / `Collection<String>` | Keeps occurrence count without storing indexes |
| Titles by language code | `Map<String,String>` + `@MapKeyColumn` | Direct lookup by language key |
| Notifications list always viewed newest first | `@OrderBy("createdAt DESC")` on association | Sorted by data, not drag-and-drop position |
| Non-repeating user roles | `Set<Role>` with entity relationship | Avoids duplicate membership; check entity equality |
| Cart items with quantity | Cart line entity with `quantity` | Quantity is a relationship attribute, clearer than repeating products in a bag |
| Multiple editions by `isbn` code | `Map<String,Edition>` + `@MapKey` | Key comes from an existing entity attribute |
| Very large collection needing paging | Dedicated repository/DTO query | Should not load the entire collection just to paginate |

**Be careful with "shopping cart as a bag of Products".** Two occurrences of the same product might be interpreted as quantity 2, yet in real domains a cart line also has unit price at purchase time, discounts, quantity, status, and various constraints. A `CartItem` entity or `@Embeddable` with an explicit quantity is usually far easier to manage than duplicate unidentifiable copies in a bag.

### Decision flow

~~~mermaid
flowchart TD
    A["An attribute needs to hold multiple elements"] --> B{"Need lookup by a dedicated key?"}
    B -- "Yes" --> M["Map<K,V> and suitable key mapping"]
    B -- "No" --> C{"Are duplicate elements needed?"}
    C -- "No" --> S["Set<T> and stable equality"]
    C -- "Yes" --> D{"Need to persist positional order?"}
    D -- "Yes" --> L["List<T> with @OrderColumn"]
    D -- "No" --> G["Bag / Collection<T>"]
    S --> E["Choose ElementCollection or entity association"]
    L --> E
    G --> E
    M --> E
    E --> F["Define schema, constraints, fetching, and transactions"]
~~~

This flow covers the basic semantic choice. If the collection involves child entities, ordering by another field, composite keys, or per-row quantity updates, you must also evaluate the actual domain and relationships.

## 19. Practice exercise: the same dataset across four mappings

Given data:

~~~text
"A", "B", "A"
~~~

Determine the semantics when stored using four collection types.

### Case A — `List` with `@OrderColumn`

~~~java
List<String> values = new ArrayList<>(List.of("A", "B", "A"));
~~~

Mapping:

~~~java
@ElementCollection
@CollectionTable(name = "values_list", joinColumns = @JoinColumn(name = "owner_id"))
@OrderColumn(name = "value_index")
@Column(name = "value_text")
private List<String> values = new ArrayList<>();
~~~

Meaning: there are three **positions** `0,1,2`; two positions both contain `"A"`. Calling `Collections.swap(values, 0, 1)` changes the order to `B,A,A` and the mapping has the metadata required to persist the new positions.

### Case B — `Set`

~~~java
Set<String> values = new HashSet<>();
values.add("A");
values.add("B");
values.add("A");
~~~

Result `size() == 2`, because `"A"` appears once per Java equality. Iteration order of `HashSet` is not guaranteed.

### Case C — Bag

~~~java
Collection<String> values = new ArrayList<>();
values.add("A");
values.add("B");
values.add("A");
~~~

Result has three occurrences. Bag mapping allows storing two `"A"` entries, but has no persistent index. After reloading, you must not rely on position for business logic.

### Case D — `Map`

~~~java
Map<String, String> values = new HashMap<>();
values.put("first", "A");
values.put("second", "B");
values.put("third", "A");
~~~

Here there are **three entries**, because there are three **distinct keys**. Two `"A"` values are valid.

If replaced with:

~~~java
values.put("first", "C");
~~~

the map still has three keys; key `first` changes from value `A` to `C`. The word "duplicate" in a map must distinguish **duplicate keys** from **duplicate values**.

## 20. Self-check questions

**Question 1.** A Java field is `List<String>` without `@OrderColumn`. Can we be certain the `add(...)` order will be preserved after reloading?

**Answer:** No. A Java `List` has order in memory, but a mapping without an index column lacks persistent positional info. In Hibernate, this form can carry bag semantics depending on configuration.

**Question 2.** Does `@OrderBy("createdAt DESC")` differ from `@OrderColumn(name="position")`?

**Answer:** Yes. `@OrderBy` sorts on read based on attribute values; `@OrderColumn` stores an index to reconstruct positions and support reordering.

**Question 3.** A bag has two identical elements. Why might deleting one element cost multiple SQL statements?

**Answer:** If the table lacks a dedicated key per occurrence, the ORM struggles to identify which row is the duplicate copy to delete. Some mappings may have to delete and recreate collection rows.

**Question 4.** Does a Java `Set` replace a database unique constraint?

**Answer:** No. `Set` protects membership per equality in memory; the database needs its own constraint to prevent duplicates across all write paths.

**Question 5.** For `Map<String,String>`, which column does `@MapKeyColumn` specify?

**Answer:** The column storing the key, e.g., `language_code`; `@Column` on an element collection map specifies the column storing the value.

**Question 6.** With `@MapKey(name="isbn")` on `Map<String,Edition>`, where does the key come from?

**Answer:** From the `Edition.isbn` entity attribute, which is an already-mapped property; it does not default to creating a separate new key column.

**Question 7.** Should two bags be converted to `Set` just because a query throws `MultipleBagFetchException`?

**Answer:** Not if the business allows duplicates. Look at fetching strategies instead: split queries, batching, subselect, or projections; only change collection semantics when it matches the data.

**Question 8.** If a Java `List` is re-sorted in memory while the mapping only has `@OrderBy("name")`, will the ORM automatically change `name` to keep the new order?

**Answer:** No. Order after reloading still follows `name`; you must update the sort-key values or use a separate position-persisting design.

**Question 9.** Why should you avoid a `Set<Entity>` when `equals/hashCode` changes as a generated ID transitions from null to a real value?

**Answer:** An element's hash can change after it is already inside a `HashSet`, causing `contains/remove` operations to fail to locate the element.

**Question 10.** A shopping cart selects the same product twice. Is a bag or a cart-line entity more suitable?

**Answer:** If you only need to store occurrence counts with no other attributes, a bag can represent repetition count. In real shopping carts needing quantity, unit price, and business rules, a cart-line entity/value with a quantity attribute is usually clearer and easier to maintain.

## 21. Key takeaways when reading Hibernate mappings

**`List`, `Set`, `Map`, and bag are not only Java collection choices, but also choices about stored data semantics.**

- `List` **has a persisted index** when using an appropriate mapping such as `@OrderColumn`; this is the choice for positional order that must persist.
- `Set` defines **unique membership by equality**, without default ordering; database uniqueness still requires corresponding schema constraints.
- `Map` defines **values by key**; understand `@MapKeyColumn`, `@MapKey`, and key mutability.
- **Bag** allows **duplicates** yet **has no persisted index**; multiple identical occurrences can make updates and fetching more complex.
- `@OrderBy` describes **value-based sorting on read**, unlike `@OrderColumn` which stores position. The two concepts cannot be swapped simply by changing annotations.
- Collection semantics must be evaluated in the context of `@ElementCollection` vs. entity association, foreign keys, cascades, schema, fetching, and transactions.

When designing a collection, start with the questions: **"Can data duplicate, what order must be kept, and does each element have its own key?"**. Answering these three questions accurately guides the choice of collection type and mapping, avoiding lost order on reload, accidental deletion of duplicates, or unexpected SQL costs.
