# Choosing `List`, `Set`, `Collection`, and `Map` Based on Data Semantics

In JPA, an entity can hold multiple values or associate with multiple other entities through fields of type `java.util.List`, `Set`, `Collection`, and `Map`. They all help represent *collections* of data, yet they do not share the same semantics. Choosing the wrong collection type can cause an application to accidentally lose order, accept duplicate elements, drop valid data, use the wrong lookup key, or execute too many SQL statements when updating.

For example, a playlist's song list needs **user-defined order**; an article's tag set needs **no duplicates**; a group of event records may simply need **multiple elements without caring about order or uniqueness**; and an account's settings usually need lookup by **setting name key**. These suggest `List`, `Set`, `Collection`, and `Map`, respectively.

JPA provides annotations to map those semantics down to a relational database: `@OneToMany`, `@ManyToMany`, `@ElementCollection`, `@OrderBy`, `@OrderColumn`, `@MapKey`, `@MapKeyColumn`, and related annotations. What matters is that **the collection semantics in Java and the storage structure in the database must correspond to each other**.

This lesson explains when to choose each type, how to configure mappings, how to handle `equals()/hashCode()`, ordering, duplicates, lifecycles, SQL costs, and common real-world scenarios.

## 1. Start from Business Questions, Not Annotations

When designing a collection attribute, ask:

1. **Is order meaningful to the business?** For example, a priority list or sequence of workflow steps.
2. **Are duplicate elements allowed?** A song may appear twice in a playlist, whereas a tag attached to an article usually should not repeat.
3. **Is there a natural lookup key?** For example, `languageCode -> Translation` or `settingName -> settingValue`.
4. **Are elements values or entities with their own identity?** For example, `String`, `Money`, `Address` are values; `Tag`, `OrderLine`, `Employee` may be entities.
5. **How large can the collection grow?** A collection of a few elements and a collection of millions of elements require different access APIs.
6. **What does mutating the collection mean?** Adding/removing an element, changing a position, changing a map key, or deleting a child entity?

An initial decision table:

| Java Type | Primary Semantics | Ordered by Position? | Allows Duplicates? | Suitable Scenarios |
|---|---|---|---|---|
| `List<E>` | Sequence of elements with order and index | Yes in Java; to **persist order**, requires appropriate mapping | Yes | Playlists, workflow steps, ordered lists |
| `Set<E>` | Set of elements distinguished by equality | No guaranteed order at the `Set` level | No, per `equals/hashCode` | Tags, permissions, memberships |
| `Collection<E>` | General collection, committing to neither list nor set semantics via its interface | No | Not guaranteed by the interface itself; depends on implementation/mapping | Groups of elements that only need iteration/add/remove without defining order or key |
| `Map<K,V>` | Mapping from unique keys to values | No guaranteed key order on general `Map`s | Duplicate keys disallowed; values may repeat | Settings by name, translations by language code, values by code |

**Note:** "Ordered in Java" does not mean "JPA will preserve the order after reloading". A `List` has positions in memory, but if the mapping does not persist order in a standardized way, the order read back from the database should not be treated as a business invariant.

### Selection Flowchart

```mermaid
flowchart TD
    A["Need to represent multiple elements"]
    B{"Is there a separate lookup key for each value?"}
    C["Map<K,V>"]
    D{"Is element position / order meaningful?"}
    E["List<E>"]
    F{"Must elements be unique by equality?"}
    G["Set<E>"]
    H["Collection<E> or design without order commitment"]

    A --> B
    B -- Yes --> C
    B -- No --> D
    D -- Yes --> E
    D -- No --> F
    F -- Yes --> G
    F -- No --> H
```

The flowchart only resolves **Java API semantics**. Afterward, you must still decide whether elements are an `@ElementCollection` or an entity association, which side owns the relationship, and whether pagination, cascade, or database constraints are needed.

## 2. Two Mapping Categories: Value Collections and Entity Collections

Before examining `List`/`Set`/`Map`, distinguish the **elements** the collection holds.

### 2.1. Collection of Basic/Embeddable Values

```java
@ElementCollection
private Set<String> tags = new HashSet<>();
```

`@ElementCollection` is commonly used for:

- Basic types such as `String`, `Integer`, `BigDecimal`, enums, or other JPA-supported types.
- Value objects annotated with `@Embeddable`, such as `Address`.
- Collections whose lifecycle depends on the containing entity.

Elements **have no independent persistence identity**. Providers typically store them in a **collection table** via `@CollectionTable`. Do not call `em.persist(tag)` on a `String` or `em.find(Address.class, id)` on a pure value embeddable.

### 2.2. Collection of Entity Associations

```java
@OneToMany(mappedBy = "order")
private List<OrderLine> lines = new ArrayList<>();
```

`OrderLine` is an entity with an `@Id` and its own table. The collection merely represents the association between the parent entity and its child entities. Rules for foreign keys, owning side, cascade, and `orphanRemoval` are determined by the association mapping.

This distinction matters for deletion:

- Removing an element from an `@ElementCollection` modifies values owned by the owning entity.
- Removing a child entity from a `@OneToMany` **does not automatically mean** deleting the child entity from the database; you must consider the owning side, `orphanRemoval`, and how the association is updated.
- Removing an entity from a `@ManyToMany` normally deletes **a join row**, without automatically deleting the entity record in the opposite table.

## 3. `List<E>`: When Position or Order Truly Matters

`List` supports indexed access `0, 1, 2, ...`; allows duplicate elements; and provides operations such as `add(index, element)`, `remove(index)`, and `get(index)`.

### Business Example

A playlist contains track URIs:

```text
Playlist "Morning"
  0. track-A
  1. track-B
  2. track-A
  3. track-C
```

Here, `track-A` appearing twice is **valid**, and swapping two entries changes playback results. `Set` does not work because it deduplicates; `Collection` does not express positions. `List` is the natural choice.

### 3.1. Mapping a `List` with `@ElementCollection` and `@OrderColumn`

```java
package example.domain;

import jakarta.persistence.CollectionTable;
import jakarta.persistence.Column;
import jakarta.persistence.ElementCollection;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.OrderColumn;
import jakarta.persistence.Table;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "playlists")
public class Playlist {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String name;

    @ElementCollection(fetch = FetchType.LAZY)
    @CollectionTable(
        name = "playlist_tracks",
        joinColumns = @JoinColumn(name = "playlist_id")
    )
    @OrderColumn(name = "position_index")
    @Column(name = "track_uri", nullable = false)
    private List<String> trackUris = new ArrayList<>();

    protected Playlist() {}

    public Playlist(String name) {
        this.name = name;
    }

    public void appendTrack(String uri) {
        if (uri == null || uri.isBlank()) {
            throw new IllegalArgumentException("Track URI required");
        }
        trackUris.add(uri);
    }

    public void moveTrack(int from, int to) {
        if (from == to) {
            return;
        }
        String uri = trackUris.remove(from);
        trackUris.add(to, uri);
    }

    public List<String> getTrackUris() {
        return List.copyOf(trackUris);
    }
}
```

In this example:

1. `@ElementCollection` specifies that the collection holds `String` values, not track entities.
2. `@CollectionTable` selects the storage table with foreign key `playlist_id` referencing the owner.
3. `@Column(name = "track_uri")` selects the column storing the string value.
4. **`@OrderColumn(name = "position_index")`** creates a column storing **the element's position in the `List`**. The provider manages this index when the collection changes.
5. `getTrackUris()` returns an unmodifiable copy so external code cannot mutate it directly; changes must go through `Playlist`'s business methods.

Illustrative schema:

```sql
CREATE TABLE playlists (
    id   BIGINT PRIMARY KEY,
    name VARCHAR(255)
);

CREATE TABLE playlist_tracks (
    playlist_id   BIGINT NOT NULL,
    position_index INTEGER NOT NULL,
    track_uri     VARCHAR(255) NOT NULL,
    PRIMARY KEY (playlist_id, position_index),
    FOREIGN KEY (playlist_id) REFERENCES playlists(id)
);
```

`(playlist_id, position_index)` identifies **one position**. There is no unique constraint on `track_uri`, so the same URI can appear at multiple positions. Auto-generated key syntax for `playlists.id` should be added according to your database and `GenerationType.IDENTITY` when executing real DDL.

### 3.2. Meaning of `@OrderColumn`

JPA stores order explicitly using an index column. With a three-element list, typical positions are:

```text
position_index: 0   1   2
track_uri:      A   B   C
```

If C is moved to the front:

```text
position_index: 0   1   2
track_uri:      C   A   B
```

The provider must maintain the positional representation after insertions, deletions, or reorders. Inserting at the front or middle can force **many rows to have their indices updated**, even when the business action only moved one element. Exact SQL depends on the provider and mapping.

### 3.3. Does a `List` Without `@OrderColumn` Preserve Position?

Do not treat a Java field typed as `List` as a commitment that positions are durably saved. Without an ordering persistence mechanism, a database **has no default row order**. The provider may return elements in an incidental order; that order can change when query plans, data, or provider versions change.

Example:

```java
@OneToMany(mappedBy = "order")
private List<OrderLine> lines = new ArrayList<>();
```

This mapping can be useful for iterating over a list, but **it does not by itself express** the rule "user drag-and-drop positions must be saved permanently". To persist positions, use `@OrderColumn` or design a dedicated business order attribute. The choice depends on who manages the order and the relationship model.

## 4. How Does `@OrderBy` Differ from `@OrderColumn`?

The two annotations have similar names but solve different requirements:

| Criterion | `@OrderBy` | `@OrderColumn` |
|---|---|---|
| Purpose | Sort the collection when retrieving data | Persist the **positional order** of a `List` |
| Basis of order | One or more entity/embeddable attributes | A provider-managed index column |
| Creates a new position column? | No | Yes, or uses the specified position column |
| Reflects drag-and-drop `list.add(index, ...)` by index? | Not its goal | Yes, under ordered list semantics |
| Suitable for sorting by creation time? | Usually yes | Only when managing positions independently |
| Behavior on reordering | Not durable unless the sorted field's value changes | Provider updates position data |

### 4.1. `@OrderBy` When Order Is Computed from Data

For example, an order displaying lines by creation date:

```java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
@OrderBy("createdAt DESC, id ASC")
private List<OrderLine> lines = new ArrayList<>();
```

JPA uses `createdAt` and `id` to sort when loading the collection. `createdAt` must be a persistent attribute on `OrderLine`. Using `id` as a tie-breaker makes the ordering deterministic when multiple lines share the same timestamp.

If `createdAt` is updated (when business rules allow), the sort result can change. Calling `lines.add(0, line)` **does not automatically change `createdAt`** and does not durably redefine the order.

### 4.2. `@OrderColumn` When Order Is Its Own Data

A workflow with user-ordered steps requires:

```text
1. Check application
2. Approve
3. Publish
```

If the user moves "Publish" ahead of "Approve", you must store **the position** of each step rather than just sorting by `id` or `createdAt`. `@OrderColumn` or an explicitly managed `displayPosition` column is more suitable.

Do not arbitrarily combine `@OrderBy` and `@OrderColumn` on the same collection, creating two sources of truth for ordering. Choose the semantics you intend to preserve.

## 5. `Set<E>`: When Elements Must Be Unique by Value or Chosen Identity

`Set` represents a group of **distinct** elements under Java's `equals()` and `hashCode()` rules. There is no concept of a "third element" in the standard `Set` API.

### Business Example

An article has tags:

```text
Article 25
  tags = {"java", "jpa", "database"}
```

Adding `"jpa"` a second time makes no sense. `Set<String>` fits because `String` has value equality and a stable hash code.

### 5.1. Mapping a `Set` of Basic Values

```java
package example.domain;

import jakarta.persistence.CollectionTable;
import jakarta.persistence.Column;
import jakarta.persistence.ElementCollection;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.Table;
import java.util.Collections;
import java.util.HashSet;
import java.util.Set;

@Entity
@Table(name = "articles")
public class Article {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String title;

    @ElementCollection
    @CollectionTable(
        name = "article_tags",
        joinColumns = @JoinColumn(name = "article_id")
    )
    @Column(name = "tag", nullable = false, length = 80)
    private Set<String> tags = new HashSet<>();

    protected Article() {}

    public Article(String title) {
        this.title = title;
    }

    public void addTag(String tag) {
        if (tag == null || tag.isBlank()) {
            throw new IllegalArgumentException("Tag required");
        }
        tags.add(tag);
    }

    public void removeTag(String tag) {
        tags.remove(tag);
    }

    public Set<String> getTags() {
        return Collections.unmodifiableSet(tags);
    }
}
```

Suitable schema:

```sql
CREATE TABLE article_tags (
    article_id BIGINT NOT NULL,
    tag        VARCHAR(80) NOT NULL,
    PRIMARY KEY (article_id, tag),
    FOREIGN KEY (article_id) REFERENCES articles(id)
);
```

`PRIMARY KEY(article_id, tag)` ensures the same article never has two rows with the same tag, even if another process writes directly to the database. A JPA `Set` enforces uniqueness semantics **in Java**, while a unique/primary-key constraint protects **in the database**.

**There is no durable display order** just because you initialize with `LinkedHashSet`, or because the provider happens to return tags in `INSERT` order today. If the UI needs alphabetical tags, sort in the query/DTO or presentation layer, without conflating that with user-defined positions.

### 5.2. `Set<Entity>` Depends Heavily on `equals()/hashCode()`

With `Set<String>`, `String` equality is straightforward. With `Set<Tag>` or `Set<User>`, entities themselves have a lifecycle:

```text
transient (no ID yet)
    -> managed (may be assigned an ID)
    -> detached
    -> managed again via appropriate reload/merge
```

Suppose `Tag` has an auto-generated key:

```java
@Entity
public class Tag {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String code;

    protected Tag() {}
}
```

If `hashCode()` depends solely on `id`, the object's hash code can change from `id == null` to `id != null` after `persist`. If the entity was already added to a `HashSet` before the ID appeared, changing the hash can cause `contains()` or `remove()` to fail. This is a severe bug because JPA collections also track elements to detect changes.

One design direction is using a **unique, stable natural key**:

```java
@Entity
@Table(
    name = "tags",
    uniqueConstraints = @UniqueConstraint(
        name = "uq_tags_code",
        columnNames = "code"
    )
)
public class Tag {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, updatable = false)
    private String code;

    protected Tag() {}

    public Tag(String code) {
        if (code == null || code.isBlank()) {
            throw new IllegalArgumentException("Code required");
        }
        this.code = code;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof Tag that)) return false;
        return code != null && code.equals(that.code);
    }

    @Override
    public int hashCode() {
        return code.hashCode();
    }
}
```

This example only illustrates one equality policy: `code` is treated as an immutable business identifier. It works when the system guarantees `code` is unique, immutable, and always populated on objects added to the `Set`. If codes can change, or entities are created/initialized differently, choose another equality strategy.

**There is no single `equals/hashCode` recipe right for every JPA entity.** When using generated IDs, you must also consider provider proxies, detached entities, and identity across persistence contexts. The mandatory rule for hash-based collections is that **values participating in equality/hash code must remain stable while the object is inside the `Set`**.

### 5.3. `Set` Does Not Replace Unique Constraints

Suppose two concurrent requests add tag `"jpa"` to an article, each loading the collection in a different transaction. The `Set` in each transaction cannot see uncommitted changes from the other. Java APIs alone cannot protect global uniqueness.

If the business requires uniqueness at the storage level, declare `UNIQUE(article_id, tag)` or an equivalent primary key, and handle concurrency errors or retries per your transaction policy. `Set` mapping and database unique constraints complement each other.

## 6. `Collection<E>`: General Interface When Neither Index Nor Lookup Key Is Needed

`java.util.Collection<E>` is the parent interface of many collection types. It supports iterating, adding, removing, and checking elements without forcing the API to expose indices like `List` or set algebra semantics like `Set`.

Example of an entity storing independent note strings, **without meaningful order** and occasionally having duplicate content:

```java
@Entity
public class Inspection {
    @Id
    @GeneratedValue
    private Long id;

    @ElementCollection
    @CollectionTable(
        name = "inspection_notes",
        joinColumns = @JoinColumn(name = "inspection_id")
    )
    @Column(name = "note_text")
    private Collection<String> notes = new ArrayList<>();

    protected Inspection() {}

    public void addNote(String text) {
        notes.add(text);
    }
}
```

Declaring `Collection<String>` communicates that consuming code **must not rely on positions**. The `ArrayList` implementation here can hold duplicate values in Java, yet the `Collection` interface itself guarantees neither `List` nor `Set` semantics. The provider may supply its own persistent collection implementation.

In Hibernate documentation, the term **bag** sometimes appears: a collection that allows duplicate elements and has no persistent order. This is a useful descriptive term, though **bag is not a `java.util.Bag` type in Java's standard collection API**, and you should not assume every provider interprets every `Collection` identically across all mappings.

### 6.1. Why Shouldn't You Use `Collection` for Data That Must Be Ordered?

Because callers only see the general API; you cannot express "move the second element to the front" without converting/creating an indexed structure. Moreover, the mapping does not express persisting positional order.

If order is a business invariant, choose `List` with an appropriate order-persistence strategy instead of implicitly relying on the incidental order of a `Collection`.

### 6.2. Why Shouldn't You Use `Collection` for Data That Must Be Unique?

Because `Collection.add(x)` lacks the deduplication semantics of `Set.add(x)`. When uniqueness is required, use `Set` (with stable equality) and database constraints.

### 6.3. When Is `Collection` Useful?

- The API only needs iteration and add/remove without exposing `List`/`Set` details.
- Element semantics require neither an index nor a key.
- The system has a simple mapping or needs compatibility with legacy APIs.

Even so, **declaring a general interface does not eliminate persistence costs**. For very large collections, query the child side directly with filters instead of loading the entire set into RAM.

## 7. `Map<K,V>`: When Each Element Is Accessed by a Business Key

`Map` expresses a mapping from **key** to **value**:

```text
"theme"       -> "dark"
"language"    -> "vi"
"itemsPerPage" -> "50"
```

`Map` fits when callers ask "what is the value of `theme`?" rather than "what is the fifth element?" or "does the set contain value X?".

Rules:

- Each key maps to at most one value at a time under `Map` semantics.
- Multiple keys **can** map to the same value.
- `HashMap` has no key order; `LinkedHashMap` preserves insertion order in Java, but JPA does not automatically guarantee that order survives reloading.
- Keys should have stable `equals/hashCode` while stored in the map.
- How **keys** are stored depends on the map type: a separate basic key in a collection table, a key derived from a value entity attribute, or an associated entity key.

### 7.1. `Map<String, String>` as an `@ElementCollection`

Example account settings:

```java
package example.domain;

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
@Table(name = "user_accounts")
public class UserAccount {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ElementCollection
    @CollectionTable(
        name = "user_settings",
        joinColumns = @JoinColumn(name = "user_id")
    )
    @MapKeyColumn(name = "setting_key", nullable = false, length = 80)
    @Column(name = "setting_value", length = 500)
    private Map<String, String> settings = new HashMap<>();

    protected UserAccount() {}

    public String setting(String key) {
        return settings.get(key);
    }

    public void putSetting(String key, String value) {
        if (key == null || key.isBlank()) {
            throw new IllegalArgumentException("Setting key required");
        }
        settings.put(key, value);
    }

    public void removeSetting(String key) {
        settings.remove(key);
    }

    public Map<String, String> getSettings() {
        return Map.copyOf(settings);
    }
}
```

Here:

- `@ElementCollection` maps a map holding basic values.
- `@CollectionTable` specifies the table with an FK to the `user_accounts` owner.
- **`@MapKeyColumn(name = "setting_key")`** defines the column storing the map key.
- `@Column(name = "setting_value")` defines the column storing the value.
- `settings.put("theme", "dark")` replaces or creates the value for key `theme`.

Illustrative schema:

```sql
CREATE TABLE user_settings (
    user_id       BIGINT NOT NULL,
    setting_key   VARCHAR(80) NOT NULL,
    setting_value VARCHAR(500),
    PRIMARY KEY (user_id, setting_key),
    FOREIGN KEY (user_id) REFERENCES user_accounts(id)
);
```

`PRIMARY KEY(user_id, setting_key)` expresses **key uniqueness per user**. Two users can both have a `theme` key, which is normal, whereas one user cannot have two different `theme` rows at the same time.

**Note:** `Map.copyOf(settings)` forbids `null` keys/values. In this example, `putSetting` validates the key but does not forbid `null` values; to ensure the getter works for all values, either disallow `null` values in `putSetting` or use `Collections.unmodifiableMap(new HashMap<>(settings))` for a copy that permits nulls. For consistent settings, disallowing null values and using `removeSetting` to represent key removal is usually clearer.

### 7.2. Querying a Map with JPQL `KEY` and `VALUE`

JPA provides map functions/expressions in JPQL:

```java
List<UserAccount> users = em.createQuery(
        "select distinct u from UserAccount u " +
        "join u.settings setting " +
        "where key(setting) = :key " +
        "and value(setting) = :value",
        UserAccount.class
    )
    .setParameter("key", "theme")
    .setParameter("value", "dark")
    .getResultList();
```

`KEY(setting)` is the key and `VALUE(setting)` is the value of the joined map entry. The provider maps them to columns `setting_key` and `setting_value`. They are not hardcoded column names in JPQL.

If the goal is checking a single user's setting without loading the whole map, you can use a similar query with condition `u.id = :userId`.

## 8. `@MapKey(name = "...")`: Key Derived from a Value Entity Attribute

`Map` is not limited to `@ElementCollection`. You can map an entity relationship as a map where **the key comes from an attribute of the value entity**.

For example, a `Department` has employees looked up by `employeeCode`:

```java
@Entity
public class Department {
    @Id
    private Long id;

    @OneToMany(mappedBy = "department")
    @MapKey(name = "employeeCode")
    private Map<String, Employee> employeesByCode = new HashMap<>();

    protected Department() {}
}
```

Child entity:

```java
@Entity
@Table(
    name = "employees",
    uniqueConstraints = @UniqueConstraint(
        name = "uq_employees_department_code",
        columnNames = {"department_id", "employee_code"}
    )
)
public class Employee {
    @Id
    @GeneratedValue
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "department_id", nullable = false)
    private Department department;

    @Column(name = "employee_code", nullable = false, updatable = false)
    private String employeeCode;

    protected Employee() {}
}
```

Explanation:

- `@MapKey(name = "employeeCode")` points to **the Java attribute `Employee.employeeCode`**.
- It does not create an independent map key column: the map key is extracted from **the `employee_code` column already belonging to `Employee`**.
- The lookup key means "employee code within a department".
- `UNIQUE(department_id, employee_code)` must be enforced in the database if codes must be unique per department.
- `mappedBy = "department"` indicates `Employee.department` owns the foreign key `department_id`.

### 8.1. Risk When Changing the Attribute Used as Map Key

Suppose `employeesByCode` is already loaded in the persistence context:

```java
Employee employee = department.getEmployeesByCode().get("E001");
// If employeeCode can change to "E002" without updating the map:
// the key in the current Java Map may remain "E001".
```

JPA **does not guarantee automatic updates to in-memory map keys** simply because the entity attribute referenced by `@MapKey` changes. That is why keys based on **stable** attributes are the safe choice. If employee codes can genuinely change, you may need to maintain the map manually, reload in a new context, or choose another collection/mapping type.

Do not assume `@MapKey(name = "employeeCode")` and `@MapKeyColumn(name = "employee_code")` are interchangeable ways to write the same thing. They model **two different key sources**:

| Annotation | Key Source |
|---|---|
| `@MapKey(name = "employeeCode")` | Key comes from an existing attribute on the value entity |
| `@MapKeyColumn(name = "setting_key")` | Key is stored in a dedicated column in the map/collection table |
| `@MapKeyJoinColumn` | Key is an entity referenced via a join column |

### 8.2. When the Map Key Is an Entity

Some models use an entity with identity as the key, such as mapping assignments by `Role`:

```java
Map<Role, Assignment> assignmentsByRole;
```

In an appropriate mapping, `@MapKeyJoinColumn` specifies the foreign key used for the **entity key**. This is a different problem from `@MapKeyColumn` for basic keys like `String` or `Integer`. With entity keys, consider equality, lifecycle, persistence context, and identifier stability.

If the mapping grows too complex or the association record gains additional business state, an association entity (`Assignment` with its own key or composite ID) is usually easier to maintain than a direct map.

## 9. `Map` Is Not a Promise of Order

`HashMap` has no key order. `LinkedHashMap` in Java preserves insertion order, and `TreeMap` orders by comparator/`Comparable`. However, when JPA loads a map from the database, **do not treat the chosen Java implementation as an automatic order-persistence mechanism**.

Example:

```java
private Map<String, String> settings = new LinkedHashMap<>();
```

When `settings` is replaced by a provider persistent map implementation or reloaded, iteration order is not a `Map` invariant. If the business needs settings displayed alphabetically, create a sorted DTO list:

```java
List<Map.Entry<String, String>> sorted = settings.entrySet()
    .stream()
    .sorted(Map.Entry.comparingByKey())
    .toList();
```

This is **sorting for display**, not persisting order with JPA. If user-configured order must be saved, a `SettingEntry` entity with a `position` field or an ordered mapped `List` is clearer.

## 10. Difference Between Uniqueness in Java and in the Database

Imagine an `article_tags` table containing two rows:

```text
article_id = 10, tag = "jpa"
article_id = 10, tag = "jpa"
```

When JPA loads the data into `Set<String>`, Java only sees one `"jpa"` value. Yet two rows still exist in the database if the schema did not block them. By nature, `Set` is an **in-memory structure**; the database only knows the constraints that are declared and enforced.

Similarly, `Map<String, String>` has a unique `theme` key in Java, but if the table allows two `(user_id = 10, setting_key = 'theme')` rows, the mapping and loaded result may no longer match `Map` semantics.

**Practical rules:**

1. Choose `Set`/`Map` based on business semantics.
2. Verify the stability of `equals()/hashCode()` or keys.
3. Place appropriate `UNIQUE`/`PRIMARY KEY` constraints in the database.
4. Define a policy for handling concurrent requests that violate uniqueness.
5. Do not treat initializing a Java entity field with `HashSet` or `HashMap` as sufficient to protect data across all write paths.

### If Duplicates Are Needed, Do Not Force Set

A `PurchaseOrder` may have two line items with the same `sku` but different promotions or line positions. If `OrderLine` equality is based solely on `sku`, putting these lines into `Set<OrderLine>` can **accidentally drop a valid line**.

When repetition is valid, model each line as an entity with its own identity; use `List` or query child entities directly instead of a `Set` keyed by product code.

## 11. One-to-Many Relationships: How Collection Type Affects the Owning Side

Suppose `PurchaseOrder` and `OrderLine`:

```java
@Entity
public class PurchaseOrder {
    @Id
    @GeneratedValue
    private Long id;

    @OneToMany(mappedBy = "order", cascade = CascadeType.ALL,
               orphanRemoval = true)
    private List<OrderLine> lines = new ArrayList<>();

    protected PurchaseOrder() {}
}
```

```java
@Entity
public class OrderLine {
    @Id
    @GeneratedValue
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    protected OrderLine() {}
}
```

This is a bidirectional association:

- `OrderLine.order` is the **owning side** because it manages the `order_lines.order_id` foreign key.
- `PurchaseOrder.lines` is the inverse side via `mappedBy = "order"`.
- Whether the parent field is `List` or `Set` **does not change which side owns the foreign key**.
- `cascade` and `orphanRemoval` control lifecycle; they **are not** what determines `List` vs. `Set`.

To keep the Java relationship consistent when adding a line:

```java
public void addLine(OrderLine line) {
    if (line == null) {
        throw new IllegalArgumentException("Line required");
    }
    lines.add(line);
    line.attachTo(this); // Helper sets the owning side.
}
```

`attachTo` should be defined on `OrderLine` to set `order`, verify a line is not attached to two orders, and preserve invariants. **Do not just call `lines.add(line)` and ignore `line.order`**, because the owning side is the source of truth for persisting the foreign key.

### 11.1. When to Use `List<OrderLine>`?

- Line order is meaningful (document line positions, user-sorted order).
- Two lines with identical attributes must still be allowed as two separate lines.
- Indexed API operations are needed.

If order must be saved, add `@OrderColumn` or an explicit position attribute. If you only need to display by `lineNo`, `@OrderBy("lineNo ASC")` may fit, along with a unique constraint `(order_id, line_no)` if line numbers are part of the business meaning.

### 11.2. When to Use `Set<OrderLine>`?

- Set members must be unique under a stable equality policy.
- There is no need for positional operations.
- Business rules disallow duplicate entities/members in the collection.

Think carefully about `equals/hashCode`, especially if `OrderLine` uses `@GeneratedValue` and is added to the `Set` before its ID is assigned.

### 11.3. When to Use Plain `Collection<OrderLine>`?

When the API needs neither indexing nor uniqueness and you do not want to restrict iteration style. Still, if the true semantics are an ordered list or a unique set, declare `List`/`Set` explicitly rather than hiding the requirement.

### 11.4. When to Use `Map<Integer, OrderLine>`?

When each line has a stable key such as `lineNo` and the business needs lookup by line number. You can use `@MapKey(name = "lineNo")` on the entity collection, provided `lineNo` is unique within an order and not changed arbitrarily.

If line numbers are merely **drag-and-drop positions** that change frequently, do not treat them as immutable keys; a `List` with an order column or an explicitly managed position column is more appropriate.

## 12. `@ManyToMany`: `Set` Is Often Intuitive, Not Mandatory

Example of users and groups:

```java
@ManyToMany
@JoinTable(
    name = "user_groups",
    joinColumns = @JoinColumn(name = "user_id"),
    inverseJoinColumns = @JoinColumn(name = "group_id")
)
private Set<Group> groups = new HashSet<>();
```

The semantics "each user is a member of a group at most once" suggest `Set<Group>`. In the database, you need:

```sql
CREATE TABLE user_groups (
    user_id BIGINT NOT NULL,
    group_id BIGINT NOT NULL,
    PRIMARY KEY (user_id, group_id),
    FOREIGN KEY (user_id) REFERENCES users(id),
    FOREIGN KEY (group_id) REFERENCES groups(id)
);
```

Here `Set` reflects non-duplicate membership, while the composite primary key on the join table enforces uniqueness.

However, if a membership carries **role, status, start date, approver**, or multiple records over time, a pure many-to-many may be insufficient. Use a `Membership` association entity with its own key/identity instead of forcing metadata into a `Set<Group>`.

Do not assume `Set` is always faster than `List` in every situation. Actual cost depends on association type, provider-generated SQL, indexes, batching, element removals, and change-detection mechanisms.

## 13. Value Collections, Entity Collections, and Element Removal

### `@ElementCollection`

```java
@ElementCollection
private Set<String> tags;
```

Removing a value tag from the `Set` modifies the owner's persistent state, typically deleting/updating the matching row in the collection table. Because values lack separate entity identity, the provider may use various delete/reinsert strategies depending on the mapping.

### `@OneToMany`

```java
@OneToMany(mappedBy = "order", orphanRemoval = true)
private List<OrderLine> lines;
```

With `orphanRemoval = true`, when an element is detached from the association under JPA semantics, the provider can delete the child entity on flush. Without orphan removal, merely removing a reference from the inverse side does not guarantee the child entity is deleted from the database; you must maintain the owning side and FK relationship properly.

### `@ManyToMany`

```java
@ManyToMany
private Set<Group> groups;
```

Removing a group from membership typically deletes **a join table row**; `Group` may still belong to other users, so you do not want to cascade `REMOVE` to `Group` merely because an association link was removed.

| Mapping | When removing an element | What to watch out for |
|---|---|---|
| `@ElementCollection` | Removes a value owned by the entity | Collection table, duplicate values, SQL update/delete |
| `@OneToMany` | Changes the link or deletes dependent entity per configuration | Owning side, cascade, `orphanRemoval`, FK |
| `@ManyToMany` | Changes rows in the join table | Avoid unintended deletion of shared entities |

## 14. Modification Costs of `List`, `Set`, and `Map`

The chosen collection type also affects the **SQL patterns** a provider executes when the collection changes.

### 14.1. `List` with `@OrderColumn`: Front Insertion Can Update Many Positions

Suppose a playlist has 10,000 items and a song is inserted at index 0. The provider may have to update indices of many subsequent items to keep `position_index` contiguous. If users frequently drag-and-drop across large lists, measure reorder costs and consider alternative business order-column strategies.

Do not use `@OrderColumn` just because the UI needs to *display* items by creation date. `@OrderBy` meets that need without forcing the provider to maintain positional indices.

### 14.2. `Set`: Stable Equality Is a Prerequisite

`Set` prevents duplicates under Java equality, yet to identify added/removed elements, the provider may rely on snapshots and element-identification policies. If `hashCode` changes after adding an entity to a `Set`, the cost is not just a Java collection bug—it can also cause unexpected association updates.

### 14.3. `Map`: Changing a Key Can Resemble Delete + Insert

With `Map<String, String>` mapped via `@MapKeyColumn`:

```java
String old = settings.remove("theme");
settings.put("ui.theme", old);
```

Changing a key from `theme` to `ui.theme` is not changing an independent attribute on an entry entity, because the entry is a key-value structure in the collection. The provider may translate it as **deleting the old row and inserting a new row**, or perform a corresponding update. Exact SQL depends on the provider and key structure.

With `@MapKey(name = "employeeCode")`, changing `employeeCode` on the value entity also raises the question of whether the in-memory Java map still holds the old key. Do not confuse this with a separate map-key column.

### 14.4. Replacing the Entire Collection Instance Can Cause Side Effects

Suppose the entity is managed:

```java
order.setLines(new ArrayList<>(incomingLines));
```

Replacing the persistent collection wrapper with a brand-new collection can prevent the provider from diffing changes as intended or cause bulk delete/reinsert operations. When a collection uses `orphanRemoval`, some providers even throw an error if the managed wrapper reference is replaced.

Instead of exposing `setLines`, provide business methods like `addLine`/`removeLine`/`moveLine` that preserve invariants and bidirectional consistency. However, **do not blindly run `clear()/addAll()` on very large collections**, as these operations may load every element and trigger massive SQL. For huge sets, filtered operations on the child entity or batch jobs are usually better.

## 15. Large Collections: Do Not Assume `LAZY` Is Enough

`@OneToMany` and `@ElementCollection` default to `FetchType.LAZY` in JPA; `LAZY` normally defers loading the collection until accessed. Yet accessing:

```java
order.getLines().size();
order.getLines().stream().filter(...).toList();
order.getLines().clear();
```

can force the provider to initialize **the entire collection**, even if code only wants to count items, find a few rows, or delete a filtered subset.

For one-to-one, many-to-one, or small entities, navigating the object graph can be very convenient. For large one-to-many relationships, prefer:

1. Querying child entities directly by `parent.id` and required filters.
2. Using `setMaxResults`, offset pagination, or keyset pagination when displaying/processing chunks.
3. Using JPQL `COUNT` when only a count is needed.
4. Using DTO projections when managed entities are unnecessary.
5. Considering JPQL bulk update/delete while understanding lifecycle callbacks, cascade, and persistence context impacts.
6. Bounding transactions and managed entity counts during imports or batch processing.

Example:

```java
List<OrderLine> page = em.createQuery(
        "select l from OrderLine l " +
        "where l.order.id = :orderId " +
        "order by l.id",
        OrderLine.class
    )
    .setParameter("orderId", orderId)
    .setMaxResults(50)
    .getResultList();
```

This query does not depend on whether the owner declares `List<OrderLine>`, `Set<OrderLine>`, or any collection field at all. **The data relationship still exists via the foreign key**; the Java collection is merely a navigation API when needed.

## 16. Querying Collection Types in JPQL

JPA supports navigating collections and different expressions depending on type.

### 16.1. `JOIN` on a Collection

Example finding articles with the `jpa` tag:

```java
List<Article> articles = em.createQuery(
        "select distinct a from Article a " +
        "join a.tags tag " +
        "where tag = :tag",
        Article.class
    )
    .setParameter("tag", "jpa")
    .getResultList();
```

Here `tags` is `Set<String>`, yet the JPQL join works against the persistent values in the collection table. When results can duplicate parent entities because multiple elements match, `DISTINCT` is useful per query requirements.

### 16.2. `MEMBER OF` with Value or Entity Collections

Example:

```java
List<Article> articles = em.createQuery(
        "select a from Article a " +
        "where :tag member of a.tags",
        Article.class
    )
    .setParameter("tag", "jpa")
    .getResultList();
```

`MEMBER OF` checks whether an element belongs to a collection. Do not force loading a collection into Java just to check membership.

### 16.3. `KEY` and `VALUE` with Maps

```java
List<UserAccount> users = em.createQuery(
        "select distinct u from UserAccount u " +
        "join u.settings entry " +
        "where key(entry) = :settingKey " +
        "and value(entry) = :settingValue",
        UserAccount.class
    )
    .setParameter("settingKey", "theme")
    .setParameter("settingValue", "dark")
    .getResultList();
```

`KEY(entry)` and `VALUE(entry)` are meaningful because `u.settings` is a map join path. For `List`/`Set`, there is no map key in this sense.

### 16.4. `INDEX` When a List Has an Order Column

JPA supports the `INDEX` expression for list elements with an appropriate order column. For example, retrieving the element at index 0 of `Playlist.trackUris`:

```java
List<String> firstTracks = em.createQuery(
        "select track from Playlist p " +
        "join p.trackUris track " +
        "where p.id = :playlistId " +
        "and index(track) = 0",
        String.class
    )
    .setParameter("playlistId", playlistId)
    .getResultList();
```

`INDEX(track)` is meaningful when the list's order is actually mapped with a position column. Do not use it under the assumption that every `List` without an order column has a stable SQL index.

## 17. Why Isn't `Set` Automatically Faster Than `List`?

A common notion is that `Set` is always faster than `List` because `HashSet.contains` has better average complexity than `ArrayList.contains`. That may hold for pure Java operations on data **already in RAM**, but it is insufficient to decide a JPA mapping.

The cost of a JPA collection depends on:

- Number of records loaded and size of each entity.
- `LAZY`/`EAGER`, join fetching, batch fetching, and query plans.
- Presence of an order column, join table, collection table, or direct foreign key.
- How the provider performs snapshots/dirty checking and SQL diffs.
- Whether elements are basic/embeddable or entities with IDs.
- Indexes, uniqueness constraints, and write contention in the database.
- Number of nodes/transactions editing the collection concurrently.

For small associations, the difference between Java's `List.contains` and `Set.contains` is usually negligible. For huge collections, **load neither the `List` nor the `Set`** just to check whether one record exists; query the database by ID/key with an appropriate index.

Therefore, choose **semantics first, performance second**: pick the type that accurately expresses the business domain, then optimize access patterns, SQL, and schema.

## 18. `null` Constraints and Consistency When Using Map/Set

Java's `HashMap` allows `null` keys/values, and `HashSet` allows a `null` element. However, databases and JPA mappings may impose different constraints or rules.

Example:

```java
@MapKeyColumn(name = "setting_key", nullable = false)
@Column(name = "setting_value", nullable = false)
private Map<String, String> settings;
```

If the application calls `settings.put(null, "dark")` or `settings.put("theme", null)`, the `NOT NULL` schema constraint can reject it on flush. Do not treat a Java implementation's ability to store nulls as permission to persist nulls under the mapping.

A clear policy is:

- Map keys must have valid, non-null, stable values.
- If a value is "unset", use `remove(key)` instead of storing `null`, unless the business domain distinguishes three states.
- If a `Set` represents tags or permissions, reject null elements.
- Use Bean Validation and database constraints where appropriate, not just UI validation.

In entity collections, avoid putting the same entity into a `Set` under multiple Java instances with inconsistent equality; account for behavior across persistence contexts, proxies, and detached entities.

## 19. API Rules and Encapsulation

The collection type declared on an entity is also part of the domain model's API. Returning a mutable reference directly:

```java
public List<OrderLine> getLines() {
    return lines;
}
```

allows callers to do:

```java
order.getLines().clear();
order.getLines().add(lineFromOtherOrder);
```

These operations can break aggregate invariants and cause unpredictable database changes when the transaction flushes.

A better design for small/medium collections is:

```java
public List<OrderLine> getLines() {
    return Collections.unmodifiableList(lines);
}

public void addLine(OrderLine line) {
    // Check business rules.
    // Add to lines and update line.order.
}

public void removeLine(OrderLine line) {
    // Unlink both sides if allowed.
}
```

**Note:** An unmodifiable wrapper prevents callers from mutating through the returned reference, yet creating a `List.copyOf` copy or iterating the whole collection can trigger loading a lazy collection. For collections with millions of elements, do not expose a getter returning the full collection; provide paginated query APIs on the service/repository and return only needed DTOs.

For `Map`, instead of returning mutable `settings`, provide:

```java
public String getSetting(String key) { return settings.get(key); }
public void putSetting(String key, String value) { /* validate + put */ }
public void removeSetting(String key) { settings.remove(key); }
```

If an unmodifiable snapshot is needed, copy into a DTO while remembering that copying a large map still consumes memory.

## 20. Four Reference Patterns by Data Semantics

### 20.1. Playlist: `List<String>` with Durable Order

**Requirement:** a track may appear multiple times and positions are user-sorted.

```java
@ElementCollection
@CollectionTable(name = "playlist_tracks",
                 joinColumns = @JoinColumn(name = "playlist_id"))
@OrderColumn(name = "position_index")
@Column(name = "track_uri")
private List<String> trackUris = new ArrayList<>();
```

**Why:** `List` keeps indices and allows duplicates; the order column persists positions in the database.

### 20.2. Article Tags: `Set<String>` with Uniqueness

**Requirement:** an article must not have two tags with identical content.

```java
@ElementCollection
@CollectionTable(name = "article_tags",
                 joinColumns = @JoinColumn(name = "article_id"))
@Column(name = "tag")
private Set<String> tags = new HashSet<>();
```

**Why:** `Set` expresses membership; a `UNIQUE(article_id, tag)` constraint enforces uniqueness in the database.

### 20.3. Inspection Notes: `Collection<String>` When Neither Order Nor Key Exists

**Requirement:** record multiple descriptive lines; two lines may have identical text, and order is not a business invariant.

```java
@ElementCollection
@CollectionTable(name = "inspection_notes",
                 joinColumns = @JoinColumn(name = "inspection_id"))
@Column(name = "note_text")
private Collection<String> notes = new ArrayList<>();
```

**Why:** The API commits to neither indices nor uniqueness. If later each note needs a creator, timestamp, edits, or independent identity, switch to an `InspectionNote` entity rather than continuing with a value collection.

### 20.4. User Settings: `Map<String,String>`

**Requirement:** look up a value by setting name, with at most one value per name per user.

```java
@ElementCollection
@CollectionTable(name = "user_settings",
                 joinColumns = @JoinColumn(name = "user_id"))
@MapKeyColumn(name = "setting_key")
@Column(name = "setting_value")
private Map<String, String> settings = new HashMap<>();
```

**Why:** `Map` expresses lookup by key; `(user_id, setting_key)` uniqueness should be constrained in the database.

## 21. Designing for Future Requirement Changes

Not every collection model stays fixed forever:

- Today each article has a `Set` of tags; tomorrow you need to preserve **tag priority order** per article. You will then need position metadata, an association entity with a position column, or an appropriate ordered list structure.
- Today a playlist only holds URIs; tomorrow each item needs **start time, custom notes, play count, and identity**. A `PlaylistItem` entity with an ID and position will then be clearer than `List<String>`.
- Today settings have string values; tomorrow values need **data types, versions, history, and edit permissions**. You may need to switch to a `SettingEntry` entity instead of a simple value map.
- Today a department maps employees by code; tomorrow employee codes are allowed to change. A map keyed by code then risks stale keys, so consider lookup queries or a more stable key.
- Today inspection notes are a `Collection` of strings; tomorrow you must distinguish two identical notes authored by **two different people**. You need an entity with identity or richer metadata, rather than `Set<String>` merely to "avoid duplicates".

**Principle:** Choose data structures from the domain's *identity, ordering, multiplicity, and lookup* properties. JPA annotations merely realize those choices on a relational schema.

## 22. Common Errors and How to Handle Them

| Symptom | Typical Cause | Fix |
|---|---|---|
| Reloaded `List` loses user-sorted positions | No order persistence mechanism | Use `@OrderColumn` or a business position column |
| Order shifts when records are added/deleted | Relying on SQL order without `ORDER BY` | Define ordering and map/query explicitly |
| `Set` loses a valid entity | `equals` treats two distinct entities as equal | Design equality around proper identity/natural key |
| `HashSet.contains` returns false after `persist` | `hashCode` changes when generated ID appears | Avoid hashing on values that mutate while in the `Set` |
| DB has duplicate elements despite Java `Set` | Missing unique constraint or concurrent writes | Add DB constraints and conflict-handling policies |
| `Map` loads missing/overwritten entries due to duplicate keys | Key not unique within owner scope | `UNIQUE`/PK on owner FK + map key |
| Entity property changed but `Map` key stays old | `@MapKey(name="...")` derives from mutable property | Use a stable key or synchronize/reload the map |
| Confused `@MapKey` with `@MapKeyColumn` | Wrong key source selected | Distinguish value-entity attribute key vs. dedicated column key |
| `@OneToMany` adds element but FK is wrong | Only inverse collection updated | Update the owning `@ManyToOne` side |
| Removing an element deletes a shared entity | Inappropriate cascade/orphan policy | Review lifecycle; avoid cascade remove on shared many-to-many |
| `List` reorder generates many SQL statements | `@OrderColumn` must update multiple indices | Measure cost; consider another position model |
| Entire collection loaded when only a few elements needed | Calling `size/stream/clear` on lazy collection | Query directly with limit, count, or DTO |
| Lazy loading error outside transaction | Collection unloaded while owner is detached | Return DTOs; query inside appropriate transaction |
| Replacing collection reference causes delete/reinsert or error | Provider relies on keeping persistent wrapper / orphan semantics | Use controlled mutation helpers |
| Two identical URIs collapsed | Used `Set` for a playlist allowing repeats | Use `List` with an order column |
| `Map` cannot store change history | Only key/value, no entity identity/timestamp | Use a separate entity for records with a lifecycle |

### Mistake 1: Using `Set` to Represent Playback Order

```java
@ElementCollection
private Set<String> playlistTracks;
```

`Set` eliminates duplicate tracks and has no index. When positions and repetition matter, use `List` with an order-persistence strategy.

### Mistake 2: Assuming `@OrderBy` Saves Drag-and-Drop Actions

```java
@OneToMany(mappedBy = "playlist")
@OrderBy("createdAt ASC")
private List<PlaylistItem> items;
```

This orders by `createdAt`. `items.add(0, existingItem)` does not change `createdAt`. To store custom positions, use an order column or a managed position attribute.

### Mistake 3: Using `Map` with a Frequently Mutated Key

```java
@OneToMany(mappedBy = "department")
@MapKey(name = "employeeCode")
private Map<String, Employee> byCode;
```

If `employeeCode` is allowed to change, the in-memory map may not immediately re-key. Consider an immutable key or looking up employees directly via queries.

### Mistake 4: Deleting All Elements with `collection.clear()` When There Are Millions of Children

```java
order.getLines().clear();
```

On a very large JPA collection, this can force loading and processing massive numbers of entities; actual delete semantics also depend on the owning side and orphan removal. Use database-level bulk/batch processes when appropriate, while respecting audit/cascade requirements.

## 23. Practice Exercises

### Exercise A — Choosing a Type for Processing History

A workflow has steps `CHECK`, `APPROVE`, `PUBLISH`; admins can reorder them, and a step type can appear twice.

**Question:** Choose `List` or `Set`? Use `@OrderBy` or `@OrderColumn`?

**Hint:** Use `List`, persisting positions with `@OrderColumn` or a business position field if each step is an entity; `Set` cannot hold duplicates, and `@OrderBy` on a fixed attribute cannot save drag-and-drop order.

### Exercise B — User Access Permissions

A user can have at most one membership per group; group order does not matter. `Group` is a shared entity.

**Hint:** `Set<Group>` with `@ManyToMany`, or a `Membership` entity if the relationship has metadata; add `UNIQUE`/PK on `(user_id, group_id)`, review `Group`'s `equals/hashCode`, and avoid cascading remove into `Group`.

### Exercise C — Prices by Currency

A product has prices in currency codes like `VND`, `USD`; each currency has one price at a time. No order needs to be saved.

**Hint:** `Map<String, BigDecimal>` with `@ElementCollection`, `@MapKeyColumn(name="currency_code")`, and `@Column(name="price_amount")`; create unique key `(product_id, currency_code)`. If price history over time is needed, switch to a `PriceRecord` entity with identity/timestamp.

### Exercise D — Spotting the `HashSet` Bug

A new `OrderLine` has `id == null` and is added to `Set<OrderLine>` before persisting. `hashCode()` uses `Objects.hash(id)`, and after `persist` the ID is assigned.

**Question:** What can happen when calling `set.remove(line)`?

**Hint:** The hash code changes while the object sits in the hash table, causing a lookup in the wrong bucket. Use a stable equality/hash strategy or choose a different collection matching the semantics.

### Exercise E — Map Key from a Value Entity Attribute

`Department.employeesByCode` uses `@MapKey(name="employeeCode")`. An employee's code can change after promotion.

**Question:** Does changing the code automatically update the key held in the `Map`?

**Hint:** Do not assume so. Update the map, reload, or design an immutable key; enforce uniqueness per department in the database.

## 24. Self-Check Questions

**1. If a collection has valid duplicate elements and position is meaningful, which type should you choose?**

`List`. If order must survive reloading, use an order-persisting mapping such as `@OrderColumn` or an explicit position model.

**2. Why doesn't `Set` guarantee uniqueness in the database by itself?**

Because `Set` only deduplicates in Java using `equals/hashCode`; the database also needs unique constraints/primary keys and concurrent transaction handling.

**3. Does `Collection` automatically carry bag semantics across every JPA provider?**

No. It is a general Java interface; how a persistent collection is represented depends on the mapping/provider. It guarantees neither order nor uniqueness via the interface itself.

**4. What is the core difference between `@OrderBy` and `@OrderColumn`?**

`@OrderBy` sorts on load based on attributes; `@OrderColumn` stores and maintains `List` element positions.

**5. When a map key is stored in a dedicated column, which annotation is used?**

`@MapKeyColumn`, such as key `setting_key` in a collection table.

**6. When a map key is derived from an attribute of the value entity, which annotation is used?**

`@MapKey(name = "employeeCode")`, where the name is the Java attribute on the value entity.

**7. Why can `Map<String, Employee>` suffer from stale keys?**

If the key comes from a mutable attribute on `Employee`, JPA is not required to automatically update keys in an already-loaded Java `Map` when that field changes.

**8. Why is a generated ID dangerous in `hashCode()` for a `Set`?**

The ID can change from `null` to an actual value after `persist`, changing the hash code while the object is already in a hash collection.

**9. Can a `List` with `@OrderColumn` insert the same value twice?**

Yes under `List` semantics; each occurrence has its own position. The database schema must not forbid duplicate values if the business permits them.

**10. Should `CascadeType.REMOVE` be used by default on `@ManyToMany Set<Group>`?**

No. `Group` is an entity that may be shared across many users; removing a membership should normally delete only the join row, not the group.

**11. If you only need the first 30 child rows of a parent that has 500,000 rows, is calling `parent.getChildren()` appropriate?**

Not as a default approach. Query children directly with `WHERE parent.id`, `ORDER BY`, and `setMaxResults(30)`, or use a projection.

**12. Why can `List.copyOf(entity.getLines())` consume lots of RAM?**

Because it iterates and copies elements; on a large lazy collection, this forces loading the entire collection before building the copy.

**13. When is an association entity needed instead of a simple `Map` or `@ManyToMany`?**

When the association record itself has identity, lifecycle, business metadata, history, status, or needs to be managed/queried independently.

**14. Is `@MapKeyColumn` used to reference an entity key?**

Not normally; for entity-valued map keys, JPA provides `@MapKeyJoinColumn` to describe the foreign-key mapping.

**15. Is `LinkedHashSet` iteration order a persisted order guaranteed by JPA?**

No. A Java implementation's iteration order does not become durable ordering metadata in the database.

## 25. Summary

Choosing `List`, `Set`, `Collection`, and `Map` in JPA should be driven by **the meaning of the data**:

- **`List`** fits positional sequences that allow duplicates. To persist user-defined order, use `@OrderColumn` or a business position model; `@OrderBy` only provides attribute-based sorting on load.
- **`Set`** fits non-duplicate membership, provided `equals/hashCode` is stable and the database has appropriate constraints.
- **`Collection`** is a general interface when you do not want to commit to indexing, uniqueness, or key lookup; do not use it to hide business invariants.
- **`Map`** fits key-based lookup: `@MapKeyColumn` stores a dedicated key column, `@MapKey(name=...)` derives the key from a value-entity attribute, and `@MapKeyJoinColumn` is for entity keys in appropriate mappings.

After choosing the Java type, continue by determining whether elements are **values or entities**, which table/foreign keys are used, whether the mapping needs **order/unique constraints**, which side is the **owning side**, and whether adding/removing elements requires **cascade/orphanRemoval**. Finally, remember that JPA collections can grow large and become expensive to initialize: use filtered queries, pagination, and DTOs for large datasets.

**A good collection does not just make code easy to manipulate; it states accurately what the business allows and what the database must protect.**
