# Handling Duplicate Elements and the Impact of equals() and hashCode() in JPA Collections and Maps

## 1. Why Are Duplicate Elements an Important Issue?

In Java, **List**, **Set**, and **Map** follow different rules for duplicate elements. When placed inside Jakarta Persistence (JPA) entities, they also interact with the **persistence context**, **@ElementCollection**, **@OneToMany**, and **@ManyToMany** mappings, join tables, foreign keys, and database constraints.

Suppose an article has multiple tags:

~~~text
Article #10
  └── tags = [Tag("java"), Tag("jpa"), Tag("java")]
~~~

We must distinguish at least three questions:

1. **Does Java consider two `Tag`s the same element?** The answer depends on the collection type and how `equals()` and `hashCode()` are defined.
2. **Does the database allow two identical Article–Tag link rows?** The answer depends on `PRIMARY KEY`/`UNIQUE` constraints, not just the Java collection type.
3. **Can a `JOIN` query return duplicate root entities?** This relates to SQL row counts, `JOIN`s, and JPQL results, which is distinct from adding two duplicate elements to a `Set`.

A common mistake is choosing **Set** and concluding that every form of duplication is eliminated. `Set` only enforces uniqueness **within the Java collection according to equality**; it does not automatically create a `UNIQUE` constraint, does not guarantee existing DB data is valid, and does not fix a `JOIN` returning too many rows.

> **Principle:** Clarify whether "duplicate" refers to **values**, **entity primary keys**, **business keys**, **Map keys**, or **database join rows** before picking a data structure and implementing `equals()`/`hashCode()`.

## 2. Distinguishing List, Set, Collection, and Map

| Java Structure | Allows duplicate elements? | Ordered? | How duplicates are detected |
|---|---|---|---|
| **List<E>** | Yes | Ordered by Java index | `List` does not deduplicate on `add()`; `contains()`/`remove(Object)` use `equals()` |
| **Set<E>** | No, under `Set` rules | Depends on implementation; `HashSet` makes no order guarantee | `HashSet` normally uses `hashCode()` and `equals()`; `TreeSet` uses comparator/natural ordering |
| **Collection<E>** | Depends on implementation | Depends on implementation | General interface; does not guarantee uniqueness itself |
| **Map<K,V>** | No two distinct entries with the same key | Depends on implementation | `HashMap` normally uses `hashCode()` and `equals()` on keys |
| **Map values** | Duplicates allowed | Depends on `Map` | Values `V` are not keys and may repeat |

Plain Java example:

~~~java
List<String> names = new ArrayList<>();
names.add("JPA");
names.add("JPA");
System.out.println(names.size()); // 2

Set<String> uniqueNames = new HashSet<>();
uniqueNames.add("JPA");
uniqueNames.add("JPA");
System.out.println(uniqueNames.size()); // 1

Map<String, Integer> quantityBySku = new HashMap<>();
quantityBySku.put("SKU-1", 5);
quantityBySku.put("SKU-1", 8);
System.out.println(quantityBySku.size());       // 1
System.out.println(quantityBySku.get("SKU-1")); // 8
~~~

**`HashMap.put()`** with a key considered a duplicate **replaces the value** of the old entry instead of adding a second entry. Meanwhile, two different keys can still point to the same value.

### 2.1. Collection Types and How JPA Stores Data

JPA allows appropriate collection types to map relationships or value sets. However:

- **`List`** in Java always has indices, yet how JPA stores/returns DB order requires explicit mapping if durable ordering is desired.
- **`Set`** prevents adding two Java-equal elements to the same set, yet the database needs its own constraint to guarantee no duplicate join rows exist.
- **`Map`** expresses key-based lookup; map values can be basic values, embeddables, or entities depending on mapping, and key mapping must also be specified.
- Providers typically use custom collection wrappers to track changes on persistent collections. Therefore, code should not assume a field declared as `Set` remains a raw `HashSet` after the entity is loaded.

## 3. How equals() and hashCode() Work in HashSet and HashMap

In Java, **`equals()`** tests equality as defined by the class. **`hashCode()`** supplies a hash value so hash-based structures distribute elements/keys into buckets.

Two crucial contract rules:

1. If **`a.equals(b) == true`**, then **`a.hashCode() == b.hashCode()`** must hold.
2. If `a` and `b` have the same `hashCode`, they are **not required** to be `equals()`. Hash collisions are normal; hash structures fall back to `equals()` to distinguish elements.

For an object that overrides neither `equals()` nor `hashCode()`, `Object`'s implementation uses reference equality in the normal case. Two new Java instances with identical data remain distinct.

~~~java
final class Label {
    final String text;

    Label(String text) {
        this.text = text;
    }
}

Set<Label> labels = new HashSet<>();
labels.add(new Label("java"));
labels.add(new Label("java"));
System.out.println(labels.size()); // 2: two distinct instances
~~~

If `Label` is treated as a **value type**, define equality by value:

~~~java
import java.util.Objects;

final class Label {
    private final String text;

    Label(String text) {
        this.text = Objects.requireNonNull(text);
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof Label)) return false;
        Label that = (Label) other;
        return text.equals(that.text);
    }

    @Override
    public int hashCode() {
        return text.hashCode();
    }
}
~~~

Then two `Label`s with the same `text` are considered duplicates by `HashSet`. **This is a decision about value semantics**, not behavior JPA provides automatically for every class.

### 3.1. Why Overriding Only equals() Is Not Enough

~~~java
@Override
public boolean equals(Object other) {
    return other instanceof Label
        && text.equals(((Label) other).text);
}

// Without overriding hashCode(), Object.hashCode() is still used.
~~~

Two instances with the same `text` can return `true` from `equals()` yet have different hash codes, breaking the contract. `HashSet`/`HashMap` may place them in different buckets, causing duplicate elements or lookup failures even though `equals()` says the two objects are equal.

**Always design `equals()` and `hashCode()` together**, using components that do not change while the object is inside a hash collection.

### 3.2. Why Mutable Fields Cause Bugs

~~~java
class MutableCode {
    String code;

    MutableCode(String code) { this.code = code; }

    @Override
    public boolean equals(Object other) {
        return other instanceof MutableCode
            && Objects.equals(code, ((MutableCode) other).code);
    }

    @Override
    public int hashCode() {
        return Objects.hashCode(code);
    }
}

MutableCode value = new MutableCode("OLD");
Set<MutableCode> values = new HashSet<>();
values.add(value);

value.code = "NEW";
System.out.println(values.contains(value)); // May be false
~~~

When added to `HashSet`, the storage bucket depends on the hash of **OLD**. Changing `code` to **NEW** changes `hashCode`; `contains()`/`remove()` may look in the wrong bucket. This is especially dangerous for an **`@Embeddable`** used in a `Set` or an entity whose `equals/hashCode` relies on a mutable business code.

The solution is usually to **keep equality components immutable**, or remove the old element from the collection before creating and adding a replacement value. Never mutate an object already used as a `Map` key or `HashSet` element and expect the `Map`/`Set` to re-index itself.

## 4. Duplicates in Java vs. Duplicates in the Database

Suppose the tables are:

~~~sql
CREATE TABLE articles (
    id BIGINT PRIMARY KEY,
    title VARCHAR(200) NOT NULL
);

CREATE TABLE tags (
    id BIGINT PRIMARY KEY,
    code VARCHAR(40) NOT NULL UNIQUE
);

CREATE TABLE article_tags (
    article_id BIGINT NOT NULL REFERENCES articles(id),
    tag_id BIGINT NOT NULL REFERENCES tags(id)
);
~~~

If **`article_tags`** lacks a `PRIMARY KEY` or `UNIQUE(article_id, tag_id)`, the database can allow:

~~~text
article_id | tag_id
-----------+-------
10         | 5
10         | 5
~~~

A `Set<Tag>` may represent only one `Tag` with ID 5 in memory, yet **the reality in the DB still has two link rows** if rows were inserted by SQL, migration scripts, another application, or a mapping that does not enforce uniqueness.

To enforce the invariant "an article attaches a tag at most once", configure a DB constraint:

~~~sql
ALTER TABLE article_tags
ADD CONSTRAINT uq_article_tag UNIQUE (article_id, tag_id);
~~~

Or design a composite `PRIMARY KEY (article_id, tag_id)` for the join table. If duplicate rows already exist, clean up the data before adding the constraint.

**`Set` in Java and `UNIQUE` in the database complement each other**:

- Java `Set` prevents duplicates under equality logic when manipulating a collection.
- DB `UNIQUE` prevents two transactions, applications, or independent SQL statements from writing duplicate key pairs regardless of which collection type they use.

If the business **allows** the same association multiple times—for instance, a customer registering across multiple terms—do not force an inappropriate `UNIQUE` constraint. Instead, each occurrence needs its own identifier or distinguishing attribute such as `session_id`, `enrollment_id`, or `period`.

## 5. @ElementCollection: Set of Basic Values

When an entity holds a set of simple values like keywords, you can use **`@ElementCollection`** with **`Set<String>`**:

~~~java
package com.example.blog;

import jakarta.persistence.*;
import java.util.HashSet;
import java.util.Set;

@Entity
@Table(name = "articles")
public class Article {

    @Id
    @GeneratedValue
    private Long id;

    @Column(nullable = false, length = 200)
    private String title;

    @ElementCollection(fetch = FetchType.LAZY)
    @CollectionTable(
        name = "article_keywords",
        joinColumns = @JoinColumn(name = "article_id"),
        uniqueConstraints = @UniqueConstraint(
            name = "uq_article_keyword",
            columnNames = {"article_id", "keyword"}
        )
    )
    @Column(name = "keyword", nullable = false, length = 80)
    private Set<String> keywords = new HashSet<>();

    protected Article() {}

    public Article(String title) {
        this.title = title;
    }

    public boolean addKeyword(String keyword) {
        if (keyword == null || keyword.isBlank()) {
            throw new IllegalArgumentException("Invalid keyword");
        }
        return keywords.add(keyword);
    }
}
~~~

For **`String`**, `equals/hashCode` is already content-based in Java, so:

~~~java
article.addKeyword("jpa"); // true
article.addKeyword("jpa"); // false: Set already has "jpa"
~~~

However, **"JPA"** and **"jpa"** are two different strings under `String.equals()`. If the business requires case-insensitive matching, apply a consistent **normalization rule**, such as lowercasing with `Locale.ROOT` and trimming whitespace per policy:

~~~java
String normalized = keyword.trim().toLowerCase(Locale.ROOT);
keywords.add(normalized);
~~~

Required imports such as **`java.util.Locale`** must be declared in the implementation class. Normalization rules must also match database collations/indexes; `String.equals()` does not automatically follow a DB's accent- or case-insensitive comparison rules.

### 5.1. @ElementCollection Does Not Create Entities with Separate Identity

A keyword element is a **value**, with no separate `@Id` like a `Tag` entity. When the collection changes, JPA synchronizes the collection table using the provider's strategy. If keywords need separate metadata such as creator, creation date, usage count, or sharing across multiple articles, an independent **`Tag` entity** may be more appropriate than `Set<String>`.

### 5.2. Set of @Embeddable

For **`Set<Embeddable>`**, equality must be defined by the embeddable's values. For example, a label-and-language pair:

~~~java
@Embeddable
public class LocalizedLabel {

    @Column(name = "language_code", nullable = false, length = 8)
    private String languageCode;

    @Column(name = "label_text", nullable = false, length = 120)
    private String text;

    protected LocalizedLabel() {}

    public LocalizedLabel(String languageCode, String text) {
        this.languageCode = Objects.requireNonNull(languageCode);
        this.text = Objects.requireNonNull(text);
    }

    public String getLanguageCode() { return languageCode; }
    public String getText() { return text; }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof LocalizedLabel)) return false;
        LocalizedLabel that = (LocalizedLabel) other;
        return languageCode.equals(that.languageCode)
            && text.equals(that.text);
    }

    @Override
    public int hashCode() {
        return Objects.hash(languageCode, text);
    }
}
~~~

Here a `LocalizedLabel` is a value composed of **both `languageCode` and `text`**. Two entries with the same language but different text **do not collide** under `equals()`. If the business requires at most one label per language per article, `Set<LocalizedLabel>` with the equality above **does not enforce** that rule. You may need **`Map<String,String>`** keyed by language or `UNIQUE(owner_id, language_code)` in the database.

Once a `LocalizedLabel` is in a `HashSet`, **do not directly mutate `languageCode` or `text`** because its `hashCode` will change. Design the embeddable with an immutable API and replace the element when updates are needed. JPA may need a no-arg constructor and field/property access, but that does not require exposing public setters to clients.

## 6. Set<Entity>: Equality by ID or Business Key?

A trickier case than `Set<String>` is a **`Set` of JPA entities**. Entities have lifecycles spanning transient, managed, detached, and removed; primary keys may be assigned after `persist`. Two different Java instances can also represent **the same DB row** when loaded across two different persistence contexts.

Consider:

~~~java
EntityManager em1 = emf.createEntityManager();
EntityManager em2 = emf.createEntityManager();

Tag left = em1.find(Tag.class, 5L);
Tag right = em2.find(Tag.class, 5L);

// The two references may be two distinct Java instances.
// Yet both represent the row tags.id = 5.
~~~

Within **the same persistence context**, JPA maintains managed entity identity by primary key: calling `find` with the same entity type and ID normally returns the same managed instance. Across two contexts, however, do not rely on **`left == right`** to recognize the same record.

### 6.1. Without Overriding equals()/hashCode()

With default reference equality, two instances representing the same database row from two contexts can be treated as two distinct elements by `HashSet`:

~~~java
Set<Tag> tags = new HashSet<>();
tags.add(left);
tags.add(right);

// May have size = 2 if Tag uses Object.equals/hashCode.
~~~

This is why you must decide **entity equality semantics** if entities can be placed into a `Set`, used as `Map` keys, compared across contexts, or handled while detached.

### 6.2. Approach 1: Truly Immutable Business Key

If `Tag` has a globally unique **`code`**, assigned at creation and never modified, `code` can be used for `equals/hashCode`.

~~~java
package com.example.blog;

import jakarta.persistence.*;
import java.util.Objects;

@Entity
@Table(
    name = "tags",
    uniqueConstraints = @UniqueConstraint(
        name = "uq_tag_code",
        columnNames = "code"
    )
)
public class Tag {

    @Id
    @GeneratedValue
    private Long id;

    @Column(name = "code", nullable = false, updatable = false, length = 40)
    private String code;

    protected Tag() {}

    public Tag(String code) {
        if (code == null || code.isBlank()) {
            throw new IllegalArgumentException("code is required");
        }
        this.code = code;
    }

    public Long getId() { return id; }
    public String getCode() { return code; }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof Tag)) return false;
        Tag that = (Tag) other;
        return code != null && code.equals(that.getCode());
    }

    @Override
    public int hashCode() {
        return Objects.hashCode(code);
    }
}
~~~

This example uses **`Tag`** as a non-subclassed entity with a stable global business key. Two `Tag`s with the same `code` are considered equal by Java even before an ID is assigned. The database must also enforce an actual `UNIQUE(code)`, since a Java `Set` cannot stop a separate `INSERT` from creating duplicate data.

~~~java
Set<Tag> tags = new HashSet<>();
tags.add(new Tag("jpa")); // true
tags.add(new Tag("jpa")); // false
~~~

Drawback: if **`code` can change**, changing `hashCode` breaks `HashSet`/`HashMap`. Setting `@Column(updatable=false)` only helps stop the ORM from updating the column through standard mappings; true immutability requires appropriate domain and database rules. If `code` is only unique within a tenant, equality must reflect that scope—e.g., both `tenantId` and `code`—or use a stable ID.

### 6.3. Approach 2: Comparing by Assigned Primary Key

When business keys can change, a popular choice is comparing **non-null IDs**:

~~~java
@Entity
public class InventoryItem {

    @Id
    @GeneratedValue
    private Long id;

    private String mutableName;

    protected InventoryItem() {}

    public Long getId() { return id; }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof InventoryItem)) return false;

        InventoryItem that = (InventoryItem) other;
        return id != null && id.equals(that.getId());
    }

    @Override
    public int hashCode() {
        return InventoryItem.class.hashCode();
    }
}
~~~

**Why not compute the hash from `id`?** If `@GeneratedValue` assigns `id` after the entity was added to a `HashSet`, an `id`-based `hashCode` would change and the element might no longer be found properly. A constant class-level hash value keeps `hashCode` stable across the lifecycle. In return, many entities of the same class share one bucket, reducing `HashSet`/`HashMap` lookup performance when sets grow very large.

Important limitations:

- Two new entities with **`id = null`** are not considered equal just because both are null; they are only equal if they are the same Java reference.
- Once an ID is assigned, two instances of the same type/same ID evaluate `equals()` as true even if loaded from different contexts.
- The **`instanceof`** formula works best when the entity type does not participate in complex equality inheritance. With inheritance and proxies, preserve symmetry, transitivity, and class-check compatibility.
- ORM providers may use proxies for lazy associations. Exact **`getClass()`** checks can treat a proxy and its real entity as different classes; proxy handling is a provider-specific detail to verify.
- There is no **single `equals/hashCode` formula that fits every entity model, inheritance hierarchy, and provider**.

Another option is hashing on an immutable business key. Which choice is right depends on **immutability characteristics, ID assignment timing, and how entities are used in collections**.

### 6.4. Error-Prone Approach: id.hashCode() with Post-Insert Generated IDs

~~~java
// Do not use directly if entities are placed in a HashSet before having an ID.
@Override
public int hashCode() {
    return id == null ? 0 : id.hashCode();
}
~~~

Before `persist`, `hashCode` may be 0; after `persist`, `id` is assigned and `hashCode` becomes non-zero. `HashSet` does not automatically move the object to a new bucket. This can cause **`set.contains(entity)`** or **`set.remove(entity)`** to fail even though the object is still in the set.

Even with a constant `hashCode`, understand how equality between two instances changes once IDs are assigned when placing transient entities into collections; avoid arbitrarily sharing identity across unsynchronized objects.

## 7. @ManyToMany with Set<Tag>

Continuing the `Article` and `Tag` example, if `Tag` is an entity shared across multiple articles, **`@ManyToMany`** fits better than `@ElementCollection`.

~~~java
package com.example.blog;

import jakarta.persistence.*;
import java.util.Collections;
import java.util.HashSet;
import java.util.Set;

@Entity
@Table(name = "articles")
public class Article {

    @Id
    @GeneratedValue
    private Long id;

    @Column(nullable = false, length = 200)
    private String title;

    @ManyToMany
    @JoinTable(
        name = "article_tags",
        joinColumns = @JoinColumn(name = "article_id"),
        inverseJoinColumns = @JoinColumn(name = "tag_id"),
        uniqueConstraints = @UniqueConstraint(
            name = "uq_article_tag",
            columnNames = {"article_id", "tag_id"}
        )
    )
    private Set<Tag> tags = new HashSet<>();

    protected Article() {}

    public Article(String title) {
        this.title = title;
    }

    public boolean addTag(Tag tag) {
        if (tag == null) throw new IllegalArgumentException("tag required");
        return tags.add(tag);
    }

    public boolean removeTag(Tag tag) {
        return tags.remove(tag);
    }

    public Set<Tag> getTags() {
        return Collections.unmodifiableSet(tags);
    }
}
~~~

In this model:

- **`Article.tags`** is a `Set`, so **`addTag`** returns `false` if the new `Tag` is considered a duplicate by the `Set`.
- **`@JoinTable`** describes the columns in the join table. `UNIQUE(article_id, tag_id)` should be genuinely enforced in the database.
- **`@ManyToMany`** does not automatically cascade-remove `Tag` when deleting an `Article`. `Tag` is an entity potentially shared by many `Article`s, so **`CascadeType.REMOVE`** on a shared relationship is usually dangerous.
- Two `Tag`s with the same `code` but different DB rows (different IDs) will be considered equal by the Java `Set` in the immutable-code equality example; DB `UNIQUE(code)` also prevents two such `Tag` rows from independent write sources.

If `Tag` has a mutable `code`, pick a different equality strategy and adjust the domain design. Do not mutate `code` on an object currently inside a `HashSet`; doing so can prevent the collection from finding or removing the `Tag`.

### 7.1. Why Do You Need Both Set and a Unique Constraint?

Suppose two independent transactions both:

1. Read an `Article`.
2. See no link between `Article #10` and `Tag #5`.
3. Add `Tag #5`.
4. Commit.

Without a DB `UNIQUE` constraint, two transactions can create two duplicate join rows when executed independently. A `Set` inside each transaction **does not protect globally**. A `UNIQUE` constraint ensures at least one conflicting write is rejected instead of accepting invalid data.

The application should handle constraint violations at the business layer with an appropriate retry/idempotency policy. Merely querying for duplicates before `INSERT` does not eliminate race conditions.

### 7.2. When Not to Use Set?

If the relationship needs **multiple occurrences with independent meaning**, such as the same user enrolling in the same course across two different terms, instead of `Set<User>` design an **`Enrollment`** entity:

~~~text
Enrollment
  ├── id
  ├── user_id
  ├── course_id
  ├── term_code
  └── enrolled_at
~~~

Each `Enrollment` has its own identity. You can add `UNIQUE(user_id, course_id, term_code)` if a person can enroll only once per term. This is **business-meaningful repetition**, not an error for `HashSet` to silently drop.

## 8. @OneToMany: List or Set?

In one-to-many relationships, choose the collection based on **domain semantics**, not habit.

| Requirement | Suggestion |
|---|---|
| Elements must not repeat by identity or business key | `Set`, combined with DB constraints if needed |
| Elements are ordered and order must be persisted | `List` with `@OrderColumn` when appropriate |
| Need to represent separate records even with identical content | Each element has an ID; `List` or appropriate collection |
| Only need to read a set regardless of order | `Set` or `Collection` matching mapping and semantics |
| Access by an element lookup key | `Map` with `@MapKey` or `@MapKeyColumn` |

### 8.1. List Accepts Equal Elements

For example, a survey template with positional options; two identical labels can still appear:

~~~java
@ElementCollection
@CollectionTable(
    name = "survey_options",
    joinColumns = @JoinColumn(name = "survey_id")
)
@OrderColumn(name = "position")
@Column(name = "option_text", nullable = false, length = 120)
private List<String> options = new ArrayList<>();
~~~

~~~java
options.add("Other");
options.add("Other");
System.out.println(options.size()); // 2
~~~

With **`@OrderColumn`**, JPA has a column storing `List` positions, maintaining order across loads per the mapping. Two items with the same text remain distinct by position if required by the business.

Merely declaring **`List`** does not always mean the database maintains Java order after reload. If durable order is needed, configure an appropriate persistence or sorting rule. **`@OrderBy`** sorts by attribute/value, unlike **`@OrderColumn`**, which persists positional indices.

### 8.2. List.remove(Object) and Set.remove(Object)

- **`List.remove(Object)`** searches for an element using `equals()` and removes the first matching occurrence, so in a `List` with duplicate values, only one occurrence is removed.
- **`Set.remove(Object)`** relies on equality and, for `HashSet`, `hashCode`; if an element's `hashCode` changes after adding, `remove` may fail to locate it.
- **`List.remove(int index)`** removes by position, not `equals()`. Watch out for this overload when a `List` holds numeric wrappers like `Integer`.

If the application needs to delete a specific child entity, operate using **a stable child identifier** rather than relying solely on content that might repeat or change.

### 8.3. orphanRemoval and Set

An aggregate like `Order` with **`@OneToMany(mappedBy = "order", orphanRemoval = true)`** can delete child records when removed from the collection under JPA rules. If the child's equality/hashCode is unstable, `remove()` may fail to locate the element:

~~~java
boolean removed = order.getLinesInternal().remove(targetLine);
// If removed == false, do not assume JPA was notified to delete the child.
~~~

This example assumes `getLinesInternal()` is an internal collection-management API, not necessarily present on other entities. In real applications, provide a **`removeLine`** helper instead of letting external code mutate freely.

With bidirectional relationships, removing a child from the parent's collection also requires synchronizing **`child.parent`** per the model; equality used for removal and owning-side mapping used to update the foreign key are two related yet distinct responsibilities.

## 9. Duplicate Root Entities from JOIN Are Not Collection Duplicates

A SQL `JOIN` query can produce multiple rows for the same parent entity:

~~~sql
SELECT a.id, a.title, t.id AS tag_id
FROM articles a
JOIN article_tags at ON at.article_id = a.id
JOIN tags t ON t.id = at.tag_id
WHERE a.id = 10;
~~~

If `Article #10` has three `Tag`s, the query returns **three SQL rows** with `Article` id 10. That does not prove the database has three articles or that a `Set` contains duplicates.

In JPQL, when you want a list of distinct articles:

~~~java
List<Article> result = em.createQuery(
    "select distinct a from Article a join a.tags t " +
    "where t.code in :codes",
    Article.class
).setParameter("codes", List.of("java", "jpa"))
 .getResultList();
~~~

**`DISTINCT`** in JPQL has the semantics of avoiding duplicate root entity results when selecting distinct entities. How the provider pushes `DISTINCT` down to SQL or filters in memory can vary by version. This **is different from** whether `Set<Tag>` deduplicates associations in memory.

For **`join fetch`** collection queries, SQL row counts still grow with the number of child elements; fetch-joining multiple collections simultaneously can multiply rows by the Cartesian product or hit provider limitations. Using `Set` does not eliminate Cartesian product costs. When datasets are large, consider splitting queries, projections, fetch plans, and appropriate pagination.

### 9.1. DISTINCT Does Not Clean Duplicate Data in the DB

A `SELECT DISTINCT` query only changes returned results per query semantics. It does not delete duplicate join rows already written to a table. When duplication violates a data invariant, clean up the data and add DB constraints.

### 9.2. Do Not Equate Java equals with SQL Equality

SQL has **collations**, `NULL` rules, and its own data types. Java **`String.equals()`** is case-sensitive, whereas a database/column with a case-insensitive collation may treat `"JAVA"` and `"java"` as equal for a `UNIQUE` constraint.

As a result, a `Set<String>` might accept both strings while the DB rejects the second `INSERT`. Conversely, two entity objects might be equal by ID in Java while the DB holds duplicate business keys because no `UNIQUE` constraint exists.

For consistency, align business key normalization and DB constraints under the same rules as the application. Do not rely on an unverified implicit comparison behavior.

## 10. Map: Duplicate Keys, Duplicate Values, and JPA Mapping

`Map` solves the problem of "looking up a value by a key". In `HashMap`, when two keys are considered equal under **`equals/hashCode`**, the new entry overwrites the old entry's value:

~~~java
Map<String, Integer> stock = new HashMap<>();
stock.put("HCM", 5);
stock.put("HCM", 9);

System.out.println(stock.size());       // 1
System.out.println(stock.get("HCM"));   // 9
~~~

This is not a duplicate-error mechanism. If the business requires **not overwriting the old value**, check beforehand or use an appropriate operation:

~~~java
Integer old = stock.putIfAbsent("HCM", 5);
if (old != null) {
    throw new IllegalStateException("Warehouse already registered");
}
~~~

**`putIfAbsent()`** has special semantics when the value currently mapped to a key is `null`; if a `Map` allows `null` and the application needs to distinguish "key absent" from "key mapped to null", check **`containsKey()`** or forbid null values. Likewise, checking inside one process's `HashMap` does not enforce concurrency constraints across DB records.

### 10.1. Duplicate Values Are Allowed

~~~java
Map<String, String> countryByOffice = new HashMap<>();
countryByOffice.put("office-a", "VN");
countryByOffice.put("office-b", "VN");

System.out.println(countryByOffice.size()); // 2
~~~

Two entries with value **"VN"** are valid because their keys differ. If the business requires values to be unique as well, a one-way `Map` is not enough: you need extra logic and constraints, or a controlled bidirectional data model.

## 11. @ElementCollection Map with @MapKeyColumn

For example, each product has stock quantities by warehouse code, and each warehouse code has **at most one quantity** per product:

~~~java
package com.example.catalog;

import jakarta.persistence.*;
import java.util.HashMap;
import java.util.Map;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue
    private Long id;

    @ElementCollection
    @CollectionTable(
        name = "product_stock_by_warehouse",
        joinColumns = @JoinColumn(name = "product_id"),
        uniqueConstraints = @UniqueConstraint(
            name = "uq_product_warehouse",
            columnNames = {"product_id", "warehouse_code"}
        )
    )
    @MapKeyColumn(name = "warehouse_code", length = 32)
    @Column(name = "quantity", nullable = false)
    private Map<String, Integer> stockByWarehouse = new HashMap<>();

    protected Product() {}

    public void setQuantity(String warehouseCode, int quantity) {
        if (warehouseCode == null || warehouseCode.isBlank()) {
            throw new IllegalArgumentException("warehouseCode required");
        }
        if (quantity < 0) {
            throw new IllegalArgumentException("quantity must be non-negative");
        }
        stockByWarehouse.put(warehouseCode, quantity);
    }

    public Integer quantityAt(String warehouseCode) {
        return stockByWarehouse.get(warehouseCode);
    }
}
~~~

In this mapping:

- **`@ElementCollection`** stores `Map` entries in a collection table.
- **`@CollectionTable`** specifies the table and foreign key to `Product`.
- **`@MapKeyColumn`** names the column storing the `String` **key**, namely `warehouse_code`.
- **`@Column`** on the `Map` describes the `Integer` **value** column, namely `quantity`.
- **`UNIQUE(product_id, warehouse_code)`** guarantees at most one entry per warehouse per product in the DB.

Illustrative schema:

~~~sql
CREATE TABLE product_stock_by_warehouse (
    product_id BIGINT NOT NULL REFERENCES products(id),
    warehouse_code VARCHAR(32) NOT NULL,
    quantity INTEGER NOT NULL,
    CONSTRAINT uq_product_warehouse
        UNIQUE (product_id, warehouse_code)
);
~~~

Additional constraints such as `CHECK(quantity >= 0)` can be added in the database. `Map.put()` replacing a value does not guarantee the provider emits a single SQL `UPDATE`; how the collection table is synchronized depends on the ORM and persistent collection state.

### 11.1. Why Is a Unique Constraint Still Needed?

A managed `HashMap` cannot hold two entries with the same key under `equals/hashCode`. However, if the DB already contains two rows with the same **`(product_id, warehouse_code)`** from SQL outside the application, the `Map` cannot represent both as distinct keys. Providers may handle conflicting rows in their own way, and you should not rely on read order to pick which value wins.

Only an **actual `UNIQUE` constraint in the DB** is a reliable safeguard against duplicate keys across multiple transactions and write paths.

### 11.2. Normalizing Map Keys

Warehouse codes like `"hcm"`, `"HCM"`, or `"HCM "` may represent the same warehouse in the domain. If so, normalize the key before `put()` and align DB collation/indexes with the same semantics:

~~~java
String normalized = warehouseCode.trim().toUpperCase(Locale.ROOT);
stockByWarehouse.put(normalized, quantity);
~~~

Avoid mutable keys or incompatible representations for the same warehouse; that causes "duplicates in business terms that are not duplicates in Java".

## 12. @MapKey and Keys Based on Entity Attributes

For a `Map` with **entity values**, JPA can derive the key from an attribute of the value using **`@MapKey(name = "...")`**.

Suppose a product has multiple translations, each as a separate entity:

~~~java
@Entity
@Table(
    name = "product_translations",
    uniqueConstraints = @UniqueConstraint(
        name = "uq_product_locale",
        columnNames = {"product_id", "locale_code"}
    )
)
public class ProductTranslation {

    @Id
    @GeneratedValue
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "product_id", nullable = false)
    private Product product;

    @Column(name = "locale_code", nullable = false, length = 16)
    private String localeCode;

    @Column(name = "display_name", nullable = false, length = 200)
    private String displayName;

    protected ProductTranslation() {}
}
~~~

The `Product` side can use:

~~~java
@OneToMany(mappedBy = "product", cascade = CascadeType.ALL, orphanRemoval = true)
@MapKey(name = "localeCode")
private Map<String, ProductTranslation> translations = new HashMap<>();
~~~

**`@MapKey(name = "localeCode")`** states that the `Map` key is taken from the Java attribute `localeCode` on `ProductTranslation`. It differs from **`@MapKeyColumn`**: `@MapKeyColumn` normally maps a key via a separate column of the collection mapping, whereas **`@MapKey(name = ...)`** uses an already-mapped attribute of the value entity.

An important note: with keys derived from entity attributes, **changing `localeCode` after the `Map` is loaded does not guarantee the in-memory `Map` moves the entry to the new key**. Under JPA semantics, the relationship between the `Map` key and the value attribute must be kept consistent by the application. A maintainable approach is treating `localeCode` as immutable once a translation is created; if it must change, remove the old entry and create/insert a new entry following business rules and collection helpers.

### 12.1. Keeping Both Sides of the Relationship Consistent

When `ProductTranslation.product` is the FK owning side, a helper can be designed as:

~~~java
public void addTranslation(ProductTranslation translation) {
    String locale = translation.getLocaleCode();
    if (translations.containsKey(locale)) {
        throw new IllegalArgumentException("Duplicate locale: " + locale);
    }
    translation.attachToProduct(this);
    translations.put(locale, translation);
}
~~~

This snippet assumes `ProductTranslation` has `getLocaleCode()` and `attachToProduct(Product)` methods designed to manage the relationship; the goal is to illustrate **updating both the value entity and the `Map` key**. Real implementations must consider entity lifecycle, moving a translation between two `Product`s, and ensuring removal also updates the association.

**`Map.put()` does not automatically synchronize a bidirectional relationship** if code does not update the owning side. Likewise, setting `ProductTranslation.product` does not automatically update keys in an in-memory `Map` on the parent.

## 13. Entities as Map Keys: Same Risks as HashSet

A `Map` can use an object as a key:

~~~java
Map<InventoryItem, String> statusByItem = new HashMap<>();
statusByItem.put(item, "AVAILABLE");
~~~

If `InventoryItem.hashCode()` relies on an ID assigned after `Map.put()`, looking up with the same `item` after `persist` can fail because its hash changed. If `equals()` relies on product name and the name is edited, the key is also unstable.

For application data structures, it is often simpler to use **an immutable ID** as the key once the ID exists:

~~~java
Map<Long, String> statusByItemId = new HashMap<>();
statusByItemId.put(item.getId(), "AVAILABLE");
~~~

However, this only works when IDs are non-null and unique in scope. With composite IDs, the key class needs consistent `equals/hashCode`, must be `Serializable` per JPA requirements, and must not have its components mutated while used as a key.

If the domain truly needs a `Map` keyed by a **value object**, design an immutable key with value equality rather than putting an entity with a complex lifecycle into a `Map` key.

### 13.1. HashMap and TreeMap Follow Different Rules

**`HashMap`** uses `hashCode`/`equals` to detect duplicate keys. **`TreeMap`** and **`TreeSet`** rely on natural ordering or a `Comparator`. With `TreeSet`, two elements with `compare(a,b) == 0` are normally treated as duplicates under sorted-set rules, even if `equals()` says they differ. Therefore, conclusions about `HashSet` cannot be applied verbatim to `TreeSet`.

When using sorted collections with entities, the comparator must remain stable while elements are in the collection and match desired semantics. Do not compare by a mutable field like `displayName` and then edit the name while the object stays in `TreeSet`.

## 14. Entity Lifecycle and Consequences for Set

| JPA State | Typical ID State | Risk for Set/Map |
|---|---|---|
| **Transient** | May be `null` if DB/provider-generated | Two distinct objects with identical data; equality with `null` ID must be handled properly |
| **Managed** | ID assigned per strategy and timing | Primary key does not change; dirty checking tracks state |
| **Detached** | ID usually still present | Multiple instances can exist representing the same DB row |
| **Removed** | Object may still exist in Java | In-memory collections do not vanish automatically just because the entity is marked removed |

An example where ID-based `equals/hashCode` is unstable:

~~~java
Set<InventoryItem> items = new HashSet<>();
InventoryItem item = new InventoryItem();

items.add(item);      // id not yet assigned
em.persist(item);     // provider may assign id here or on INSERT
em.flush();

// If hashCode directly depends on id, the old bucket may no longer match.
boolean found = items.contains(item);
~~~

When using generated IDs, design equality around the entity lifecycle and verify pre-/post-persist scenarios. Do not conflate **a transient entity** with **a record that already has an ID**. If code has a `Set` containing thousands of entities with a constant `hashCode`, evaluate performance and consider alternative structures.

### 14.1. Proxies and getClass()

**`@ManyToOne(fetch = LAZY)`** associations can return a proxy representing the entity. Some providers use a proxy class different from the real class:

~~~java
// Example comparison that may fail with proxies.
if (getClass() != other.getClass()) return false;
~~~

Exact class checks can judge two objects representing the same row as unequal if one is a proxy. Using **`instanceof`** can be more compatible in simple hierarchies, though if entity subtypes have differing equality rules, preserve symmetry, transitivity, and consistency.

Do not copy a "standard JPA entity `equals/hashCode`" recipe without accounting for provider, inheritance, proxies, and ID generation strategy. Maintaining equality can be a long-term domain responsibility.

## 15. Why Not Use All Entity Fields in equals/hashCode?

An auto-generated equality method easily causes problems:

~~~java
// Dangerous example if applied to an entity with associations.
@Override
public int hashCode() {
    return Objects.hash(id, name, price, tags, parent);
}
~~~

Risks:

- **`name`, `price`** change frequently: `hashCode` changes while the entity is in a `HashSet`/`Map`.
- **`tags`, `parent`** may be lazy associations, causing `equals/hashCode` to trigger SQL or fail when detached.
- Bidirectional **`parent -> children -> parent`** relationships can cause infinite recursion in `equals/hashCode` and lead to `StackOverflowError`.
- Comparing entire collections is expensive and can invoke `equals` on many other entities.
- Objects receiving an ID after `persist` can change `hashCode` if the hash depends on ID.

When using Lombok, be careful with **`@Data`**, **`@EqualsAndHashCode`**, or **`@ToString`** generated from all fields. If an entity has bidirectional associations, multiple collections, and mutable attributes, explicitly choose which fields participate in equality, or write methods following an explicit domain strategy.

Lombok example:

~~~java
@ToString.Exclude
@EqualsAndHashCode.Exclude
@OneToMany(mappedBy = "parent")
private Set<Child> children = new HashSet<>();
~~~

This snippet only illustrates excluding associations from Lombok-generated methods; annotations require Lombok and JPA imports. Excluding associations is necessary in many models, yet **it does not automatically make entity equality correct** if the remaining fields are mutable or IDs are assigned late.

## 16. When Two Records Have Different IDs but the Same Business Key

Suppose `Tag` has:

~~~text
Tag A: id = 10, code = "java"
Tag B: id = 21, code = "java"
~~~

If `Tag`'s `equals/hashCode` is based on `id`, A and B **are not duplicates in Java**. If based on immutable `code`, they **are duplicates in Java**. Yet in the database, they remain **two distinct rows** with their own IDs.

Distinguish two rules:

1. **Same entity identity:** comparing by ID and entity type.
2. **Business uniqueness violation:** two different rows that should not share the same code under business rules.

If `code` must be unique, enforce an actual `UNIQUE(code)` in the database. Do not use `Tag.equals()` as a substitute for constraints and hope the ORM never writes duplicates. Nor should you use a `Set` to "hide" two rows with duplicate business keys without cleaning up the underlying data.

When deduplicating incoming data, look up by business key, normalize, use appropriate upserts/constraints, and handle race conditions. Decide which record can merge with which and update all FK references before deleting duplicate records.

## 17. Common Errors and How to Fix Them

### 17.1. Set<Entity> Still Holds Two Objects Representing the Same DB Row

The cause may be that the entity uses reference equality and the two objects came from two different `EntityManager`s. Define the desired equality and implement `equals/hashCode` properly using ID or an immutable business key.

### 17.2. HashSet.contains() Returns false After persist

`hashCode` was computed from a JPA-generated ID, changing from `null` to an actual value. Do not include mutable fields in `hashCode` when objects are used in hash collections; use a stable hash or delay putting entities into the set until IDs are assigned.

### 17.3. HashSet.remove() Fails to Remove a Modified Embeddable

An `@Embeddable` is used as a value in a `Set`, yet code mutates fields participating in `hashCode`. Design the value object as immutable, replace elements via remove/add using the old value, or use a collection with fitting semantics.

### 17.4. Map.put() Overwrites an Entry

A `Map` holds only one value per key. To store multiple values for the same code, design **`Map<K,List<V>>`** or **`Map<K,Set<V>>`** in Java, or an association entity with its own identity in JPA, rather than trying to add duplicate-key entries.

### 17.5. Using Set Yet Join Table Still Has Duplicate Data

`Set` does not protect the database from SQL outside the ORM or race conditions. Add appropriate `UNIQUE`/`PRIMARY KEY` constraints on the join columns, clean up existing duplicates, and control concurrent writes.

### 17.6. Java String.equals() Differs from DB UNIQUE

Different collations compare case or accents differently. Align code normalization across Java, DB indexes, and external protocols.

### 17.7. Using List and Expecting Order to Persist Automatically

`List` is ordered in Java, yet persisting positions requires `@OrderColumn` or a suitable ordering mechanism. `@OrderBy` sorts by attributes rather than persisting `List` indices.

### 17.8. Assuming DISTINCT Fixes All Duplicate Data

JPQL `DISTINCT` resolves duplicates in **query results** per query semantics; it does not delete duplicate join-table rows in the DB and does not replace `UNIQUE` constraints.

### 17.9. Map with @MapKey Where the Key Property Changes After Load

The `Map` key may remain stale in memory when the entity attribute changes. Keep the key property immutable or manage remove/reinsert properly in the collection.

### 17.10. equals/hashCode Traversing Bidirectional Associations

Can trigger infinite recursion, `LazyInitializationException`, or N+1 queries. Do not compute hashes from relationships/collections, and avoid Lombok `@Data` directly on complex entities without careful control.

### 17.11. Using Set to Avoid JOIN Duplicates and Assuming Optimized SQL

`Set` can express a deduplicated logical collection in Java, yet it does not stop SQL `JOIN`s from returning multiple rows or multiplying results across multiple collections. Optimize fetch strategies, queries, pagination, and indexes.

### 17.12. Mutating a Child in an orphanRemoval Set and Expecting Proper Deletion

If the child's hash changes after adding, `remove` may fail to find it. Use relationship-management helpers, stable equality, and verify the right entity is removed from the collection.

## 18. Practice Exercises

### Exercise 1: String and Map

~~~java
Set<String> a = new HashSet<>();
a.add("jpa");
a.add("jpa");
a.add("JPA");

Map<String, Integer> b = new HashMap<>();
b.put("HCM", 5);
b.put("HCM", 10);
~~~

**Question:** What are `a.size()`, `b.size()`, and `b.get("HCM")`?

**Answer:** `a.size() = 2` because `"jpa"` and `"JPA"` differ under `String.equals()`; `b.size() = 1`; `b.get("HCM") = 10` because the second `put` replaces the value for the existing key.

### Exercise 2: Equality of Value Objects

A `Set<LocalizedLabel>` needs to treat two elements as duplicates when both `languageCode` and `text` match.

**Requirement:** Implement consistent `equals/hashCode` and explain why neither field should be mutated after adding to `HashSet`.

**Hint:** Compare both fields in `equals()`, and compute the hash from the same two fields. Mutating a field can cause the bucket location to stop matching.

### Exercise 3: Entity with Generated ID

~~~java
Set<InventoryItem> items = new HashSet<>();
InventoryItem item = new InventoryItem();
items.add(item);
em.persist(item);
em.flush();
~~~

**Question:** Why can a `hashCode` based directly on `id` break `contains()`?

**Answer:** The ID can change from `null` to a generated value, changing `hashCode` after the element is stored in `HashSet`. Design a stable hash or change when the entity is added to the `Set`.

### Exercise 4: Duplicate Join Table

~~~text
article_tags
article_id | tag_id
10         | 5
10         | 5
~~~

**Question:** Does switching `List<Tag>` to `Set<Tag>` guarantee the DB can never hold these two rows again?

**Answer:** No. `Set` governs equality in Java; you need `UNIQUE(article_id, tag_id)` or a corresponding `PRIMARY KEY` in the DB, clean up existing data, and handle concurrent writes.

### Exercise 5: @MapKeyColumn

A `Product` has `stockByWarehouse: Map<String,Integer>`. Each warehouse has only one quantity per product.

**Requirement:** Explain the roles of `@CollectionTable`, `@MapKeyColumn`, `@Column`, and the unique constraint.

**Hint:** The collection table holds entries, the map key column holds `warehouse_code`, the value column holds `quantity`, and `UNIQUE(product_id, warehouse_code)` prevents duplicate keys in the DB.

### Exercise 6: Changing an Entity Key Attribute

`Map<String,ProductTranslation>` is mapped with `@MapKey(name="localeCode")`. A `ProductTranslation` changes `localeCode` from `"vi"` to `"en"` after the `Map` is loaded.

**Question:** Is `Map.get("en")` guaranteed to return that translation immediately?

**Answer:** No. The key in the managed `Map` may remain `"vi"`. Treat the key as immutable or use a helper that updates both the `Map` and entity consistently while respecting unique constraints.

### Exercise 7: Meaningful Duplicates in a List

A survey allows two options that both display `"Other"` at different positions.

**Question:** Should you use `Set<String>` or `List<String>`?

**Hint:** `List` with stored positions is better if both occurrences have independent meaning. Use `@OrderColumn` if JPA-indexed ordering must persist.

### Exercise 8: JOIN Producing Duplicate Rows

A query joining `Article` with `Tag` returns three SQL rows for the same `Article`. The `articles` table has only one row with `id = 10`.

**Question:** Are there three `Article` entities stored in the DB?

**Answer:** No. The `JOIN` multiplies result rows by the number of `Tag`s. If you want a distinct list of `Article`s in JPQL, use `SELECT DISTINCT` where appropriate; to optimize loading, review your query/fetch plan.

### Exercise 9: Lombok and Bidirectional Relationships

`Parent` has `Set<Child>`; `Child` has `Parent parent`; both use Lombok `@Data`.

**Question:** Why can simply calling `hashCode` or logging an object cause problems?

**Hint:** `equals/hashCode/toString` may traverse bidirectional associations, causing infinite recursion, lazy loading, or excessive queries. Control generated methods and exclude associations from equality/hashing.

### Exercise 10: Business Duplicate vs. PK Duplicate

There are `Tag A(id=10, code="jpa")` and `Tag B(id=20, code="jpa")`. `code` is required to be unique.

**Question:** Does changing `Tag`'s `equals` to compare `code` automatically fix the data?

**Answer:** No. Java may treat the two instances as equal inside a `Set`, yet the database still holds two rows. Detect and merge data in a controlled manner and add an actual `UNIQUE(code)` constraint.

## 19. Suggested Decision Process for JPA Collections and Maps

When preparing a collection field on an entity, answer in order:

1. **Are elements values or entities?** A `String`/embeddable usually has value equality; an entity has its own identity and persistence lifecycle.
2. **Are duplicates allowed by the business?** If not, define precisely which fields determine uniqueness.
3. **Is order needed?** `List` can use `@OrderColumn`; `Set` does not guarantee order under `HashSet`; if only sorting is needed, consider `@OrderBy`.
4. **Is key-based lookup needed?** `Map` with `@MapKeyColumn` or `@MapKey` fits, provided keys are stable and follow consistent rules.
5. **Can `equals/hashCode` change?** Avoid mutable fields and collections/associations; be careful with generated IDs and proxies.
6. **Where are duplicates prevented?** Use DB `UNIQUE`/`PRIMARY KEY` for data invariants, never substituting JVM `Set`/`Map`.
7. **Is duplication from queries or from data?** `JOIN`s can return multiple rows; `SELECT DISTINCT` is not a data-cleanup migration.
8. **What is the relationship's lifecycle?** Check `cascade`/`orphanRemoval`, FK owning side, and helpers keeping both sides consistent.
9. **Are there multiple transactions or nodes?** Only appropriate DB constraints and transactions prevent duplicate writes across processes.
10. **Is the business key policy clear?** Mutable codes, normalization differences from Java, or code reuse over time all affect equality.

## 20. Summary

Handling duplicate elements in JPA requires combining three layers of reasoning:

- **Java collection semantics:** `List` allows repeats; `Set` uses equality to avoid duplicate elements; `Map` holds one value per key and `put()` can replace old values.
- **Identity and equality:** `equals()`/`hashCode()` on value objects and entities must be consistent, stable across their lifecycle, and avoid unintended association traversal. Generated IDs, detached entities, proxies, and mutable business keys require special consideration.
- **Database and queries:** `UNIQUE`/`PRIMARY KEY` constraints protect data against duplicate writes across transactions; `JOIN`s can multiply result rows; `DISTINCT` in queries neither replaces constraints nor cleans up data.

Choose **`Set`**, **`List`**, or **`Map`** according to business semantics, declare matching JPA mappings, design suitable equality, and enforce uniqueness where the database can verify it. Doing so lets your application avoid unwanted duplicates without losing occurrences or duplicate records that are **meaningful** to the domain.
