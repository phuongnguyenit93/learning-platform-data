# Separating the Count Query from the Data Query When Join Shapes Differ

When paginating an entity list with Hibernate, the UI typically needs two kinds of results: **the records on the current page** and **the total number of records matching the filters**. Therefore, applications commonly run two queries:

1. **Data query:** selects the data to display, ordered and bounded to a page.
2. **Count query:** counts the total number of *logical objects* matching the filters, without page limits.

It can look tempting to take the data query, replace `select b` with `select count(b)`, and drop `order by`. However, when the data query includes a `JOIN`—especially `JOIN FETCH` or a join to a `@OneToMany`/`@ManyToMany` collection—that mechanical transformation breaks easily. A single entity may appear on **multiple SQL rows**; a join used purely to fetch display data does not belong in the count query; and a join used for **filtering** cannot simply be dropped without changing the set of qualifying entities.

**Rule:** the count query must preserve the **exact same filter semantics** as the data query, yet **does not need the same SQL shape or the same set of `JOIN`s**. Optimizing a count query starts by asking "what are we counting?" rather than "which SQL should we copy?".

This lesson belongs to the **Results and Pagination** chapter and uses Hibernate ORM 6.x, HQL/JPQL, the Criteria API, and Spring Data JPA examples. SQL snippets illustrate relational mechanics and are not guaranteed to render identically across every Hibernate `Dialect`.

## 1. Two Queries Serving Two Different Contracts

Suppose a book listing page displays up to 20 books, sorted by creation date. The API must return:

~~~json
{
  "content": [
    {"id": 101, "title": "Hibernate Basics"},
    {"id": 102, "title": "JPA in Practice"}
  ],
  "page": 0,
  "size": 20,
  "totalElements": 137,
  "totalPages": 7
}
~~~

`content` holds the books on the current page; `totalElements` is **the number of books matching all search filters prior to pagination**. The total of 137 is neither the number of SQL rows returned by the page-0 data query nor the number of elements in `content`.

### 1.1. Data Query

A data query may need to:

- Select the entities or DTOs to display.
- Filter by status, keyword, author, tenant, and access permissions.
- `JOIN` related tables to filter or read fields.
- `FETCH` associations that the UI genuinely requires.
- Sort deterministically via `ORDER BY`.
- Apply `setFirstResult` and `setMaxResults`, or an equivalent keyset/cursor mechanism.

HQL example:

~~~java
List<Book> books = em.createQuery(
        "select b from Book b " +
        "where b.status = :status " +
        "order by b.createdAt desc, b.id desc",
        Book.class
    )
    .setParameter("status", BookStatus.PUBLISHED)
    .setFirstResult(0)
    .setMaxResults(20)
    .getResultList();
~~~

### 1.2. Count Query

A count query only needs to determine how many root entities match the filters:

~~~java
Long total = em.createQuery(
        "select count(b) from Book b " +
        "where b.status = :status",
        Long.class
    )
    .setParameter("status", BookStatus.PUBLISHED)
    .getSingleResult();
~~~

No `ORDER BY`, `JOIN FETCH`, or entity-graph loading is needed for this count. `count(...)` returns `Long` in JPA, even when the table is small.

### 1.3. Two Separate Questions

| Question | Data query | Count query |
| --- | --- | --- |
| What does the result represent? | Entities/DTOs on the page | Total qualifying logical elements |
| Does it select UI display fields? | Yes | No |
| Does it have `ORDER BY`? | Yes, needs stable ordering | Usually no |
| Does it have limit/offset? | Yes, if using offset pagination | No |
| Does it fetch associations? | Potentially | No |
| Are fetch-only `JOIN`s needed? | Potentially | No |
| Are filter `JOIN`s needed? | Potentially | Preserve filter semantics; can rewrite with `EXISTS` |
| Can `count(b)` be used directly? | Not the purpose | Only when each root is counted once |

## 2. Illustrative Data Model

A publisher has many books, and each book has many tags. A screen filters by status and tag prefix while also displaying the publisher.

~~~java
import jakarta.persistence.*;
import java.time.Instant;
import java.util.HashSet;
import java.util.Set;

@Entity
@Table(name = "books")
public class Book {
    @Id
    private Long id;

    @Column(nullable = false)
    private String title;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private BookStatus status;

    @Column(nullable = false)
    private Instant createdAt;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "publisher_id")
    private Publisher publisher;

    @ElementCollection
    @CollectionTable(
        name = "book_tags",
        joinColumns = @JoinColumn(name = "book_id")
    )
    @Column(name = "tag", nullable = false)
    private Set<String> tags = new HashSet<>();

    protected Book() {}

    public Long getId() { return id; }
    public String getTitle() { return title; }
    public Instant getCreatedAt() { return createdAt; }
    public Publisher getPublisher() { return publisher; }
    public Set<String> getTags() { return tags; }
}

@Entity
@Table(name = "publishers")
public class Publisher {
    @Id
    private Long id;

    @Column(nullable = false)
    private String name;

    protected Publisher() {}
    public String getName() { return name; }
}

public enum BookStatus {
    DRAFT, PUBLISHED, ARCHIVED
}
~~~

Each public type belongs in its own Java source file. To keep the focus on pagination, business constructors, setters, and schema generation config are omitted.

Conceptually, the corresponding relational tables are:

~~~sql
create table publishers (
    id bigint primary key,
    name varchar(255) not null
);

create table books (
    id bigint primary key,
    title varchar(255) not null,
    status varchar(20) not null,
    created_at timestamp not null,
    publisher_id bigint references publishers(id)
);

create table book_tags (
    book_id bigint not null references books(id),
    tag varchar(255) not null,
    primary key (book_id, tag)
);
~~~

Key point:

- `books` has **one row per `Book`**.
- `publishers` is a **to-one** relationship from `Book`.
- `book_tags` is a **to-many** relationship from `Book`; a single `Book` can produce multiple rows when joining tags.

## 3. A To-Many Join Can Multiply Rows

Suppose three books are all in `PUBLISHED` status:

| Book ID | Title | Tags matching prefix `java%` |
| --- | --- | --- |
| 10 | Java ORM | `java-jpa`, `java-hibernate` |
| 11 | Java Concurrency | `java-threads` |
| 12 | Java Testing | `java-junit` |

SQL query:

~~~sql
select b.id, b.title, t.tag
from books b
join book_tags t on t.book_id = b.id
where b.status = 'PUBLISHED'
  and t.tag like 'java%';
~~~

Returns:

| b.id | b.title | t.tag |
| --- | --- | --- |
| 10 | Java ORM | java-jpa |
| 10 | Java ORM | java-hibernate |
| 11 | Java Concurrency | java-threads |
| 12 | Java Testing | java-junit |

That is **4 SQL rows but only 3 `Book`s**.

If you write:

~~~sql
select count(*)
from books b
join book_tags t on t.book_id = b.id
where b.status = 'PUBLISHED'
  and t.tag like 'java%';
~~~

the result is `4`: it counts **joined rows**, not `Book`s.

In HQL, `count(b)` after a join has the same semantic problem: each post-join relationship row contributes once to the count.

~~~java
// WRONG if the goal is unique Book count.
Long total = em.createQuery(
        "select count(b) from Book b " +
        "join b.tags tag " +
        "where b.status = :status " +
        "and tag like :prefix",
        Long.class
    )
    .setParameter("status", BookStatus.PUBLISHED)
    .setParameter("prefix", "java%")
    .getSingleResult();
~~~

### 3.1. What Needs to Be Counted Are Unique Root Entities

If the API contract is "list of `Book`s", `totalElements` must be the **count of distinct `Book`s** matching the filter, not the count of `(Book, Tag)` pairs.

There are two main approaches:

1. Keep the join and use `COUNT(DISTINCT root.id)`.
2. Rewrite the collection predicate as `EXISTS` so each `Book` is counted once.

The second approach also avoids building a multiplied joined row set in the outer query just to count it.

## 4. Approach A — COUNT(DISTINCT root.id)

Keep the same join conditions as the data query while counting unique identifiers:

~~~java
Long total = em.createQuery(
        "select count(distinct b.id) from Book b " +
        "join b.tags tag " +
        "where b.status = :status " +
        "and tag like :prefix",
        Long.class
    )
    .setParameter("status", BookStatus.PUBLISHED)
    .setParameter("prefix", "java%")
    .getSingleResult();
~~~

Illustrative SQL:

~~~sql
select count(distinct b.id)
from books b
join book_tags t on t.book_id = b.id
where b.status = 'PUBLISHED'
  and t.tag like 'java%';
~~~

The result is `3` on the sample dataset.

### 4.1. DISTINCT Must Apply to the Right Identifier

`count(distinct b.id)` counts unique `Book` IDs. It is not the same as:

~~~sql
count(distinct t.tag)
~~~

because the latter counts distinct **tag values**, not `Book`s. Putting the wrong expression inside `DISTINCT` gives the total a completely different meaning.

For roots with composite primary keys, `COUNT(DISTINCT tuple)` syntax has limited portability and varies across DBMSs. When composite identifiers are hard to express with simple `distinct`, prefer `EXISTS` or count from a derived relation containing one row per root where supported by the DBMS.

### 4.2. Is Count Distinct Always Optimal?

No. `COUNT(DISTINCT ...)` may require the DBMS to hash, sort, and deduplicate a large set of joined rows. Cost depends on indexes, predicate selectivity, and the query planner.

For queries filtering by existence of a child element, `EXISTS` often expresses the problem more naturally and lets the optimizer use a semi-join. Never assume `EXISTS` is always faster; check the execution plan on the actual DBMS.

### 4.3. SELECT DISTINCT and COUNT DISTINCT Are Not the Same Operation

Data query:

~~~java
List<Book> page = em.createQuery(
        "select distinct b from Book b " +
        "join b.tags tag " +
        "where b.status = :status and tag like :prefix " +
        "order by b.createdAt desc, b.id desc",
        Book.class
    )
    .setParameter("status", BookStatus.PUBLISHED)
    .setParameter("prefix", "java%")
    .setFirstResult(offset)
    .setMaxResults(pageSize)
    .getResultList();
~~~

Here `select distinct b` states the result should contain non-duplicate `Book`s. The count query must select `count(distinct b.id)` (or an equivalent count), **not** `count(b)`.

Even when Hibernate deduplicates entity instances in memory for certain fetch joins, ORM-level deduplication **does not replace** an accurate database count. Moreover, SQL pagination must limit on matching roots rather than merely slicing multiplied join rows.

## 5. Approach B — EXISTS to Keep One Row per Book

For the question "does the `Book` have at least one tag starting with `java`?", use a correlated subquery:

~~~sql
select b.id, b.title
from books b
where b.status = 'PUBLISHED'
  and exists (
      select 1
      from book_tags t
      where t.book_id = b.id
        and t.tag like 'java%'
  );
~~~

In the outer query, each `Book` is evaluated **once**. The subquery checks existence without turning one `Book` into multiple rows.

Equivalent HQL:

~~~java
Long total = em.createQuery(
        """
        select count(b)
        from Book b
        where b.status = :status
          and exists (
              select 1
              from Book candidate
              join candidate.tags tag
              where candidate.id = b.id
                and tag like :prefix
          )
        """,
        Long.class
    )
    .setParameter("status", BookStatus.PUBLISHED)
    .setParameter("prefix", "java%")
    .getSingleResult();
~~~

No `DISTINCT` is needed in the outer count: every `Book` satisfying the existence condition is counted once.

### 5.1. The Data Query Can Use the Same EXISTS Predicate

~~~java
List<Book> page = em.createQuery(
        """
        select b
        from Book b
        left join fetch b.publisher
        where b.status = :status
          and exists (
              select 1
              from Book candidate
              join candidate.tags tag
              where candidate.id = b.id
                and tag like :prefix
          )
        order by b.createdAt desc, b.id desc
        """,
        Book.class
    )
    .setParameter("status", BookStatus.PUBLISHED)
    .setParameter("prefix", "java%")
    .setFirstResult(offset)
    .setMaxResults(pageSize)
    .getResultList();
~~~

The data query has `left join fetch b.publisher` so the UI gets the publisher name without lazy-loading each `Publisher` afterward. The count query **does not need to fetch `publisher`**, because publisher name does not affect eligibility in this example.

The two queries have different SQL shapes yet share the exact same filtering logic:

~~~mermaid
flowchart TD
    F["Shared filter: status + existence of matching tag"] --> D["Data query"]
    F --> C["Count query"]
    D --> DF["LEFT JOIN FETCH Publisher (to-one)"]
    DF --> DP["ORDER BY + limit/offset"]
    DP --> R["List<Book> for page"]
    C --> CC["COUNT(Book), no FETCH, no ORDER BY"]
    CC --> T["Long totalElements"]
~~~

### 5.2. When Does EXISTS Change Semantics?

Only replace a join with `EXISTS` if the business rule is **at least one related record exists**.

For example:

- "Book has at least one tag starting with `java`": `EXISTS` fits.
- "Book has at least one approved review": `EXISTS` fits.
- "Count reviews per Book": `EXISTS` cannot compute review counts.
- "Book must have at least two `java` tags": requires an aggregate, different subquery, or grouping condition.
- "Book must have all requested tags": a single `EXISTS` only checks for at least one, not all.

Separating query shapes never justifies altering business criteria.

## 6. Never Copy JOIN FETCH from the Data Query into the Count Query

Fetch joins exist to **initialize associations**, not to determine the number of qualifying root entities.

Data query example:

~~~java
List<Book> books = em.createQuery(
        "select b from Book b left join fetch b.publisher " +
        "where b.status = :status",
        Book.class
    )
    .setParameter("status", BookStatus.PUBLISHED)
    .getResultList();
~~~

The count query **must not** be:

~~~java
// WRONG: fetch join makes no sense for a scalar count.
Long total = em.createQuery(
        "select count(b) from Book b " +
        "left join fetch b.publisher " +
        "where b.status = :status",
        Long.class
    )
    .setParameter("status", BookStatus.PUBLISHED)
    .getSingleResult();
~~~

In Hibernate, a fetch join requires the owning entity to be selected so there is an object to attach the association onto. When selecting only `count(b)`, there is no `Book` entity to hydrate `Publisher` into. Such a query may be rejected by Hibernate because the fetch-join owner is missing from the select list.

The right count here is:

~~~java
Long total = em.createQuery(
        "select count(b) from Book b where b.status = :status",
        Long.class
    )
    .setParameter("status", BookStatus.PUBLISHED)
    .getSingleResult();
~~~

### 6.1. Distinguishing Filter JOINs from Fetch JOINs

| Join form | Purpose | Needed in count query? |
| --- | --- | --- |
| `left join fetch b.publisher` | Load `Publisher` alongside `Book` | No, if it does not affect filtering |
| `join b.publisher p where p.country = :x` | Filter `Book` by `Publisher` | Must preserve filter semantics via join/path/subquery |
| `join b.tags tag where tag like :x` | Filter `Book` by collection element | Must preserve semantics; `COUNT DISTINCT` or `EXISTS` |
| `left join b.tags tag` unfiltered, unused in select | Potentially redundant join | Remove from count query if it does not alter the root set |
| `join fetch b.tags` | Load `Book.tags` collection | Never use for counting; data pagination also has its own risks |

Even an `INNER JOIN` added "just to fetch" can filter out roots lacking that association. For example, `join fetch b.publisher` excludes books without a `Publisher` in many mappings/configurations. If the data query truly excludes those roots, the count query must match that eligible set—or the data query should switch to `LEFT JOIN FETCH` if the business does not intend to exclude them.

**Use the exact set of qualifying `Book`s as the standard**, rather than blindly keeping or dropping joins based solely on the word "fetch".

## 7. To-One Joins and To-Many Joins Have Different Counting Costs

### 7.1. To-One Join

Each `Book` has at most one `Publisher`. A valid join across a to-one association normally does not create multiple rows per `Book`:

~~~java
Long total = em.createQuery(
        """
        select count(b)
        from Book b
        join b.publisher p
        where p.name like :publisherName
        """,
        Long.class
    )
    .setParameter("publisherName", "Open%")
    .getSingleResult();
~~~

`count(b)` is fine when each `Book` produces at most one row in that query. Remember that `INNER JOIN` excludes books without a `Publisher`; if books without a `Publisher` must be counted, adjust join/filter logic per business rules.

### 7.2. To-Many Join

One `Book` can have many tags; joining can multiply rows:

~~~java
Long total = em.createQuery(
        """
        select count(distinct b.id)
        from Book b join b.tags tag
        where tag like :prefix
        """,
        Long.class
    )
    .setParameter("prefix", "java%")
    .getSingleResult();
~~~

Never assume `count(b)` is right merely because `Book` has a unique primary key. `Book`'s primary key is unique in `books`; joining `book_tags` repeats `Book` multiple times in the joined relation.

### 7.3. Multiple To-Many Joins Make the Problem Worse

If a `Book` has 4 matching tags and 3 matching reviews, joining both produces 4 × 3 = 12 SQL rows for the same `Book`:

~~~sql
select b.id
from books b
join book_tags t on t.book_id = b.id
join reviews r on r.book_id = b.id
where t.tag like 'java%'
  and r.approved = true;
~~~

`count(*)` or `count(b)` becomes heavily inflated. `count(distinct b.id)` fixes the root count semantics, yet the DB may still process the Cartesian product of the joins. Two separate `EXISTS` predicates express "has a matching tag" **and** "has an approved review" much more cleanly:

~~~sql
select count(*)
from books b
where exists (
    select 1
    from book_tags t
    where t.book_id = b.id
      and t.tag like 'java%'
)
and exists (
    select 1
    from reviews r
    where r.book_id = b.id
      and r.approved = true
);
~~~

Each `Book` is counted once logically. Proper indexes on foreign keys and predicate columns are needed for efficient existence checks.

## 8. COUNT DISTINCT Does Not Fix Every Pagination Bug

Suppose the count query is already right:

~~~sql
select count(distinct b.id)
from books b
join book_tags t on t.book_id = b.id
where t.tag like 'java%';
~~~

Yet the data query fetch-joins the entire collection:

~~~java
List<Book> books = em.createQuery(
        """
        select distinct b
        from Book b
        left join fetch b.tags
        where b.status = :status
        order by b.id
        """,
        Book.class
    )
    .setParameter("status", BookStatus.PUBLISHED)
    .setFirstResult(0)
    .setMaxResults(20)
    .getResultList();
~~~

**Another problem appears:** joining a collection creates multiple rows per root; database `LIMIT 20` on raw joined rows would slice a collection mid-way or return fewer than 20 distinct `Book`s. Hibernate may execute pagination over collection fetch joins in memory, loading the whole result set before slicing the page—causing major performance harm.

Hibernate provides `hibernate.query.fail_on_pagination_over_collection_fetch=true` to throw an error instead of silently paginating in memory for such queries. Verify the property name and behavior for your Hibernate version.

**An accurate count does not make the data query right.** Both issues must be solved separately:

1. The count query accurately counts qualifying roots.
2. The data query paginates roots properly without exploding row counts or over-loading collections.

### 8.1. With To-One Fetch Joins, the Risk Differs

Fetch-joining a to-one association does not normally multiply roots the way collection joins do. For example, `left join fetch b.publisher` can usually combine with offset/limit without triggering pagination-over-collection-fetch issues. Still verify generated SQL, optional associations, filters, and query plans.

## 9. Two-Step Strategy When a Page Needs Collection Fetching

If the UI must display all tags of each `Book`, avoid a single query combining pagination and collection fetch joins. Instead, **paginate IDs first**, then load the graph for those exact IDs.

### 9.1. Step 1: Fetch IDs by Filter and Order

~~~java
List<Long> ids = em.createQuery(
        """
        select b.id
        from Book b
        where b.status = :status
          and exists (
              select 1
              from Book candidate
              join candidate.tags tag
              where candidate.id = b.id
                and tag like :prefix
          )
        order by b.createdAt desc, b.id desc
        """,
        Long.class
    )
    .setParameter("status", BookStatus.PUBLISHED)
    .setParameter("prefix", "java%")
    .setFirstResult(offset)
    .setMaxResults(pageSize)
    .getResultList();
~~~

This selects **one ID per `Book`** without fetching collections, so offset/limit applies to roots in the expected shape.

### 9.2. Step 2: Fetch the Graph for the Page's IDs

~~~java
if (ids.isEmpty()) {
    return List.of();
}

List<Book> fetched = em.createQuery(
        """
        select distinct b
        from Book b
        left join fetch b.publisher
        left join fetch b.tags
        where b.id in :ids
        """,
        Book.class
    )
    .setParameter("ids", ids)
    .getResultList();
~~~

Do not apply `setFirstResult`/`setMaxResults` in **Step 2**: the number of `Book`s is already bounded by the ID page. `select distinct b` states that root entities should not repeat due to collection joins; Hibernate 6 also deduplicates root entity results on fetch joins.

### 9.3. Preserving Page Order

`IN (:ids)` does not guarantee the DB returns results in the initial ID order. Reorder in Java:

~~~java
Map<Long, Book> byId = fetched.stream()
        .collect(Collectors.toMap(
                Book::getId,
                Function.identity(),
                (first, ignored) -> first
        ));

List<Book> ordered = ids.stream()
        .map(byId::get)
        .filter(Objects::nonNull)
        .toList();
~~~

This requires imports `java.util.*`, `java.util.function.Function`, and `java.util.stream.Collectors`. If a `Book` was deleted or altered between the two queries under an isolation level permitting snapshot drift, `byId.get(id)` may be null; the application must decide how to handle that per the page's consistency contract.

### 9.4. Step 3: Run a Separate Count Query

~~~java
Long total = em.createQuery(
        """
        select count(b)
        from Book b
        where b.status = :status
          and exists (
              select 1
              from Book candidate
              join candidate.tags tag
              where candidate.id = b.id
                and tag like :prefix
          )
        """,
        Long.class
    )
    .setParameter("status", BookStatus.PUBLISHED)
    .setParameter("prefix", "java%")
    .getSingleResult();
~~~

These are three queries with distinct purposes:

~~~text
1. ID page query       -> [101, 105, 109, ...]
2. Entity graph query  -> Book + publisher + tags for those IDs
3. Count query         -> total Books matching the same filters
~~~

They do not run in three separate transactions. For read use cases, they typically run inside a single read transaction to manage the persistence context lifecycle. Note that a `READ COMMITTED` transaction does not automatically guarantee all three see the exact same data snapshot across every DBMS; see the consistency section below.

## 10. Why You Must Not Derive Count Queries from Data Queries via String Replace

A hazardous shortcut:

~~~java
String dataHql =
        "select distinct b from Book b " +
        "left join fetch b.publisher " +
        "join b.tags t " +
        "where t like :prefix " +
        "order by b.createdAt desc";

String countHql = dataHql
        .replace("select distinct b", "select count(b)")
        .replace("order by b.createdAt desc", "");
~~~

This breaks in numerous ways:

- `left join fetch b.publisher` stays in place, invalid for scalar counts.
- `count(b)` double-counts due to the `tags` join.
- Complex queries can have subqueries or `ORDER BY` at different nesting levels, breaking replacement.
- Aliases or select substrings might match multiple times.
- Adding `GROUP BY`, `HAVING`, unions, or constructor expressions makes string replacement fragile.
- A tiny edit in the data query can silently corrupt the count without failing small-dataset tests.

**Right approach:** define the count query explicitly by semantics or use a structured query builder to construct two independent Criteria trees.

Even when a framework auto-generates count queries, understand the tool's limits regarding fetch joins, to-many joins, `distinct`, `group by`, and constructor projections.

## 11. Using Separate HQL for Data and Count Queries

You can write two explicit queries sharing the same parameter bindings:

~~~java
public record BookPage(
        List<Book> content,
        long totalElements,
        int page,
        int size
) {}

public BookPage findPage(
        EntityManager em,
        BookStatus status,
        String tagPrefix,
        int page,
        int size
) {
    if (page < 0 || size < 1 || size > 100) {
        throw new IllegalArgumentException(
                "Invalid page or page size"
        );
    }

    long offset = (long) page * size;
    if (offset > Integer.MAX_VALUE) {
        throw new IllegalArgumentException("Offset is too large");
    }

    String predicate = """
        b.status = :status
        and exists (
            select 1 from Book candidate
            join candidate.tags tag
            where candidate.id = b.id
              and tag like :prefix
        )
        """;

    List<Book> content = em.createQuery(
            "select b from Book b " +
            "left join fetch b.publisher " +
            "where " + predicate +
            " order by b.createdAt desc, b.id desc",
            Book.class
        )
        .setParameter("status", status)
        .setParameter("prefix", tagPrefix)
        .setFirstResult((int) offset)
        .setMaxResults(size)
        .getResultList();

    Long total = em.createQuery(
            "select count(b) from Book b where " + predicate,
            Long.class
        )
        .setParameter("status", status)
        .setParameter("prefix", tagPrefix)
        .getSingleResult();

    return new BookPage(content, total, page, size);
}
~~~

Here, `predicate` is a **fixed developer-authored template**, never an HQL fragment sent by a client. `status` and `tagPrefix` values are bound as parameters. When searching literal strings rather than wildcards, escape `%` and `_` per `LIKE` contract; parameter binding does not escape wildcard semantics.

Benefits of sharing a controlled `WHERE` template:

- Avoids forgetting conditions when updating filters.
- Data and count queries can have distinct `SELECT`/`FETCH`/`ORDER` structures.
- Avoids fragile string-hacking HQL parsing/replacement.
- Keeps business parameters aligned.

Drawback: template strings are not checked by the Java compiler for property paths; for dynamic multi-branch filters, the Criteria API or Specification is often better.

## 12. Criteria API: Two Query Trees, Shared Predicate Logic

With the Criteria API, create **two separate `CriteriaQuery` and two `Root` objects**: one for `Book`, one for the `Long` count.

### 12.1. Never Reuse the Same Predicate/Root Instances

A common mistake:

~~~java
CriteriaQuery<Book> dataCq = cb.createQuery(Book.class);
Root<Book> dataRoot = dataCq.from(Book.class);

Predicate statusPredicate =
        cb.equal(dataRoot.get("status"), status);

// WRONG SCOPE: predicate belongs to dataRoot.
CriteriaQuery<Long> countCq = cb.createQuery(Long.class);
Root<Book> countRoot = countCq.from(Book.class);
countCq.where(statusPredicate);
~~~

`statusPredicate` belongs to `dataRoot`'s query tree. Never pass the same `Predicate`/`Join`/`Path` across to another Criteria query expecting Hibernate to "rebind the root". Across Hibernate versions, this causes semantic/SQM tree reuse errors or invalid SQL.

Instead, write a **predicate-builder function** accepting the current root and query, and invoke it **twice** to build independent Criteria nodes.

### 12.2. A Helper Building Filters for Each Query Tree

~~~java
public record BookFilter(
        BookStatus status,
        String tagPrefix
) {}

private static Predicate buildWhere(
        CriteriaBuilder cb,
        CriteriaQuery<?> query,
        Root<Book> book,
        BookFilter filter
) {
    List<Predicate> conditions = new ArrayList<>();

    if (filter.status() != null) {
        conditions.add(
                cb.equal(book.get("status"), filter.status())
        );
    }

    if (filter.tagPrefix() != null
            && !filter.tagPrefix().isBlank()) {
        Subquery<Long> existsTag = query.subquery(Long.class);
        Root<Book> candidate = existsTag.from(Book.class);
        SetJoin<Book, String> tag =
                candidate.joinSet("tags");

        existsTag.select(cb.literal(1L))
                .where(
                    cb.equal(
                        candidate.get("id"),
                        book.get("id")
                    ),
                    cb.like(
                        cb.lower(tag),
                        filter.tagPrefix().toLowerCase(Locale.ROOT) + "%"
                    )
                );

        conditions.add(cb.exists(existsTag));
    }

    return cb.and(conditions.toArray(Predicate[]::new));
}
~~~

Relevant imports: `jakarta.persistence.criteria.*`, `java.util.*`. In production code, validate `tagPrefix` length and escape wildcards if the business requires literal prefix matching; this example accepts `%`/`_` per `LIKE` semantics.

The helper constructs a fresh `EXISTS` subquery per `CriteriaQuery`, avoiding root row multiplication. Both query trees remain isolated while sharing one filter definition.

### 12.3. Data CriteriaQuery

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Book> dataCq = cb.createQuery(Book.class);
Root<Book> book = dataCq.from(Book.class);

book.fetch("publisher", JoinType.LEFT);

dataCq.select(book)
      .where(buildWhere(cb, dataCq, book, filter))
      .orderBy(
          cb.desc(book.get("createdAt")),
          cb.desc(book.get("id"))
      );

List<Book> content = em.createQuery(dataCq)
        .setFirstResult(offset)
        .setMaxResults(size)
        .getResultList();
~~~

Here `fetch("publisher", LEFT)` appears only in the data query. Since `Publisher` is to-one, fetching it in a paginated query normally does not multiply rows like a collection fetch join.

### 12.4. Count CriteriaQuery

~~~java
CriteriaQuery<Long> countCq = cb.createQuery(Long.class);
Root<Book> countBook = countCq.from(Book.class);

countCq.select(cb.count(countBook))
       .where(buildWhere(cb, countCq, countBook, filter));

Long total = em.createQuery(countCq).getSingleResult();
~~~

No publisher fetch, no order, no pagination. Because the filter uses `EXISTS` and each `Book` root appears once, `cb.count(countBook)` is accurate.

If the count query uses a direct to-many join instead of `EXISTS`, consider:

~~~java
countCq.select(cb.countDistinct(countBook.get("id")));
~~~

Do not add `countDistinct` mechanically when the query already yields one row per root; it adds needless overhead.

### 12.5. When Is `cb.countDistinct(root)` Appropriate?

`cb.countDistinct(root)` is a Criteria option for counting distinct roots, though how Hibernate/DBMS maps `DISTINCT` across entities or composite keys varies. For roots with single-column identifiers, `cb.countDistinct(root.get("id"))` is usually clearer.

The Criteria API does not infer counting semantics on its own. Developers must still understand join cardinality and counting targets.

## 13. Spring Data JPA: Declaring an Explicit countQuery

Spring Data JPA typically returns `Page<T>` with page content and total elements. For JPQL with complex joins, declare an explicit `countQuery` instead of relying on the framework to derive one automatically.

~~~java
public interface BookRepository
        extends JpaRepository<Book, Long> {

    @Query(
        value = """
            select distinct b
            from Book b
            join b.tags tag
            left join fetch b.publisher
            where b.status = :status
              and tag like :tagPattern
            """,
        countQuery = """
            select count(distinct b.id)
            from Book b
            join b.tags tag
            where b.status = :status
              and tag like :tagPattern
            """
    )
    Page<Book> findPublishedByTagPattern(
            @Param("status") BookStatus status,
            @Param("tagPattern") String tagPattern,
            Pageable pageable
    );
}
~~~

Relevant Spring Data imports: `org.springframework.data.jpa.repository.JpaRepository`, `Query`, `org.springframework.data.repository.query.Param`, `org.springframework.data.domain.Page`, and `Pageable`.

Here:

- The data query selects `Book` and fetches `Publisher`.
- Joining `tags` **filters** `Book`s.
- The count query keeps the tag filter, drops the `Publisher` fetch, and counts distinct `Book` IDs.
- Both accept the same bound parameters.
- `Pageable` provides offset/limit and can append sorting per framework rules; restrict accepted sort paths.

### 13.1. Why Declare an Explicit countQuery?

Not every data query can be mechanically turned into a count query:

- `JOIN FETCH` makes no sense in a count selection.
- To-many joins can inflate `COUNT`.
- `DISTINCT` on data results must translate to counting distinct roots.
- `GROUP BY`/`HAVING` queries cannot count roots simply.
- Native queries with CTEs, window functions, or dialect syntax often need dedicated count SQL.
- Constructor projections should not be instantiated inside counts.

Spring Data can derive/simplify count queries in some cases and may even optimize away counts when possible. Still, with complex joins, fetches, or grouping, **defining an explicit count gives you full control over semantics**. Never trust `Page.getTotalElements()` solely because the framework returned a `Page`.

### 13.2. Alternative: Filtering Both Queries with EXISTS

You can put `EXISTS` in both data and count queries to avoid joining `tags` in the outer query:

~~~java
@Query(
    value = """
        select b
        from Book b
        left join fetch b.publisher
        where b.status = :status
          and exists (
              select 1
              from Book candidate join candidate.tags tag
              where candidate.id = b.id
                and tag like :pattern
          )
        """,
    countQuery = """
        select count(b)
        from Book b
        where b.status = :status
          and exists (
              select 1
              from Book candidate join candidate.tags tag
              where candidate.id = b.id
                and tag like :pattern
          )
        """
)
Page<Book> findUsingExists(
        @Param("status") BookStatus status,
        @Param("pattern") String pattern,
        Pageable pageable
);
~~~

Queries shaped this way do not fetch collections; to-one fetch plus `EXISTS` works well with pagination. Still enforce stable sorting and inspect the SQL for your Spring Data/Hibernate version.

## 14. When the Data Query Uses GROUP BY or HAVING

A trickier case: the screen **does not display one row per `Book`**, but one row per **Publisher group**.

Data query:

~~~sql
select
    b.publisher_id,
    count(*) as book_count
from books b
where b.status = 'PUBLISHED'
group by b.publisher_id
having count(*) >= 5
order by book_count desc, b.publisher_id;
~~~

Each result row represents **one publisher group**, not a `Book`. If 800 books belong to 20 groups and only 12 pass `HAVING`, `totalElements` for the grouped pagination screen must be **12**, not 800 or 20.

### 14.1. Counting Roots Violates the Contract

~~~sql
-- Counts Books, not qualifying groups.
select count(*)
from books b
where b.status = 'PUBLISHED';
~~~

This query ignores `GROUP BY` and `HAVING`.

### 14.2. Counting Groups from a Grouped Derived Relation

In native SQL, many DBMSs support derived tables:

~~~sql
select count(*)
from (
    select b.publisher_id
    from books b
    where b.status = :status
    group by b.publisher_id
    having count(*) >= :minimumBooks
) grouped_publishers;
~~~

This is a **noticeably different SQL shape** from the data query: it counts rows produced by the derived relation after `GROUP BY`/`HAVING`. Subquery-in-`FROM` is standard SQL; exact support in portable JPQL is limited because standard JPQL does not permit every derived-table form. When using HQL extensions or native queries, verify against your version and Dialect.

### 14.3. COUNT DISTINCT Does Not Always Replace GROUP BY

When there is no `HAVING` and you only want to count non-null publisher IDs:

~~~sql
select count(distinct b.publisher_id)
from books b
where b.status = 'PUBLISHED';
~~~

matches the count of non-null publisher groups. Watch out though:

- `COUNT(DISTINCT column)` normally **ignores `NULL`**, whereas `GROUP BY column` creates a group for `NULL`.
- With `HAVING count(*) >= 5`, `count(distinct publisher_id)` **fails to apply the `HAVING` filter**.
- With multi-column group keys, `DISTINCT` tuple syntax and `NULL` handling vary across DBMSs.
- With multi-level grouping or rollups, total count semantics must be redesigned.

**Before writing a count query, identify whether the page unit is a root entity, a group, a key pair, or a report row.**

## 15. Count Queries for Projections / DTOs

A page might display DTOs:

~~~java
public record BookRow(
        Long id,
        String title,
        String publisherName
) {}
~~~

HQL:

~~~java
List<BookRow> content = em.createQuery(
        """
        select new com.example.api.BookRow(
            b.id, b.title, p.name
        )
        from Book b
        left join b.publisher p
        where b.status = :status
        order by b.createdAt desc, b.id desc
        """,
        BookRow.class
    )
    .setParameter("status", status)
    .setFirstResult(offset)
    .setMaxResults(size)
    .getResultList();
~~~

Count query:

~~~java
Long total = em.createQuery(
        "select count(b) from Book b where b.status = :status",
        Long.class
    )
    .setParameter("status", status)
    .getSingleResult();
~~~

`BookRow` is a DTO; package `com.example.api` is illustrative and must match your real class. `LEFT JOIN publisher` in the data query only retrieves the publisher name without affecting filtering, so the count query can drop it.

If a DTO query selects one row per **combination** of `Book` and `Tag` instead of one row per `Book`, the count query must count combinations per contract—do not blindly apply `DISTINCT Book` if the UI genuinely paginates pairs. **The unit of a displayed row** dictates how to count.

## 16. COUNT vs. Skipping COUNT

Two common pagination styles exist:

### 16.1. Page: Needs Total Elements

A `Page<T>` usually carries:

- Content list.
- Page number and page size.
- Total elements before pagination.
- Total pages derived from total and page size.

If the UI shows "Page 3 of 25" or jumps to the last page, counting is part of the contract. However, count queries can be very expensive with many joins, filters, `DISTINCT`, or massive datasets.

### 16.2. Slice: Only Needs to Know If a Next Page Exists

If the UI only shows a "Load more" button, an exact total is unnecessary. Request `pageSize + 1` root results:

~~~java
List<Book> candidates = em.createQuery(
        """
        select b from Book b
        where b.status = :status
        order by b.createdAt desc, b.id desc
        """,
        Book.class
    )
    .setParameter("status", status)
    .setFirstResult(offset)
    .setMaxResults(size + 1)
    .getResultList();

boolean hasNext = candidates.size() > size;

List<Book> content = candidates.size() > size
        ? candidates.subList(0, size)
        : candidates;
~~~

This works only when the query already returns **one logical row per `Book`** prior to pagination. With a to-many join returning duplicate roots, fetching one extra SQL row does not guarantee another `Book` exists. Use `EXISTS` or ID-first/`DISTINCT` pagination so roots are paginated properly.

Spring Data offers `Slice<T>` when total counts are not required, depending on the repository query mechanism.

### 16.3. Keyset / Cursor Pagination

On large tables, high `OFFSET`s can be slow and unstable under mutating data. Keyset pagination uses the sort-key values from the last row of the previous page to fetch the next page:

~~~sql
select b.id, b.title, b.created_at
from books b
where b.status = :status
  and (
      b.created_at < :lastCreatedAt
      or (
          b.created_at = :lastCreatedAt
          and b.id < :lastId
      )
  )
order by b.created_at desc, b.id desc;
~~~

`lastCreatedAt` and `lastId` are cursor values. Handle nullable sort keys, uniqueness, database collations, and sort directions properly. Keyset does not provide total counts on its own; if the UI still needs a total count, that remains a separate query.

## 17. Consistency Between Data Query and Count Query Under Concurrent Writes

Even two **logically matching** queries can observe different points in time:

~~~mermaid
sequenceDiagram
    participant A as Page request
    participant DB as Database
    participant B as Concurrent request
    A->>DB: SELECT page Book IDs
    DB-->>A: 20 IDs
    B->>DB: INSERT/DELETE Book and COMMIT
    A->>DB: SELECT count(Book)
    DB-->>A: New total
    Note over A: Content and total may come from different snapshots
~~~

Under `READ COMMITTED`, a DBMS lets each statement see data committed as of that statement's start. Thus the total can increase or decrease between the data query and the count query.

### 17.1. Choosing Consistency Levels to Match Business Needs

- **Standard lists:** accept an approximate point-in-time total. Explain that counts may shift under concurrent operations.
- **Screens needing a coherent snapshot:** use appropriate transaction isolation per DBMS semantics (e.g., snapshot/repeatable-read where supported) or a purpose-built snapshot/report design.
- **Point-in-time exact reports:** consider materialized snapshots or a fixed versioned dataset.

`@Transactional(readOnly = true)` **does not automatically guarantee** both `SELECT`s see the same snapshot across every DBMS. It sets the framework transaction boundary; isolation level controls visibility.

### 17.2. ID Sets Can Change in Two-Step Queries

With ID page + entity graph fetch, a `Book` can be deleted or leave the filter between statements. As a result:

- A selected ID may be missing in the second query.
- Loaded entities may reflect state updated after filtering.
- Total count may differ from the root count at page-query time.

If strong consistency is required, use suitable transaction snapshots or locking. Never try to "top up to 20 arbitrary `Book`s" via an extra query, as that breaks page ordering and boundaries.

## 18. Share Business Conditions Without Copying Every JOIN

With multiple optional filters, the most common bug is **predicate drift between data and count queries**:

- Data filters `status=PUBLISHED`; count forgets `status`.
- Data enforces tenant filter; count omits tenant.
- Data filters by tag prefix; count counts all `Book`s.
- Data excludes soft-deleted rows; count forgets soft-delete.
- Data enforces owner permissions; count counts every owner.
- Data checks effective date/time; count checks a different condition.
- Data has `HAVING`; count ignores group filtering.

### 18.1. Keep/Drop Decision Table

| Data query component | How count query should handle it |
| --- | --- |
| `WHERE b.status = :status` | Keep |
| Tenant/ACL/soft-delete predicates | Keep permission and data-scope semantics |
| `EXISTS` filtering `Book` by tags | Keep |
| `INNER JOIN publisher` to test a `Publisher` filter | Keep predicate via equivalent join/exists/path |
| `LEFT JOIN FETCH publisher` purely for display | Drop |
| `LEFT JOIN FETCH tags` purely for loading collection | Drop; handle data pagination separately |
| `ORDER BY b.createdAt DESC` | Drop |
| `OFFSET`/`LIMIT` | Drop |
| `SELECT NEW BookDto(...)` | Replace with count of the matching row unit |
| `DISTINCT b` due to to-many join | Use distinct ID or `EXISTS` if counting roots |
| `GROUP BY`/`HAVING` | Count groups passing `HAVING`, not raw roots |
| Aggregate/window projection | Count report rows if UI paginates report rows |
| Unused join, neither filtering nor selected | Drop if it does not change the result set |

This table describes the reasoning process, not a mechanical SQL rewrite algorithm. In particular, a join affects the root set if switching between `LEFT` and `INNER` or when `WHERE`/`HAVING` references columns on the joined table.

### 18.2. Shared Logic Beats Shared SQL Strings

Build a `BookFilter` holding the business criteria, paired with two query builders:

- `buildDataQuery(filter, sort, fetchPlan)`.
- `buildCountQuery(filter)`.

Both invoke the same predicate builder helper while instantiating fresh `Root` and `Predicate` instances for each Criteria tree. That avoids forcing the count query to carry fetch joins, projections, or sorts from the data query.

## 19. Optimizing Count Queries Without Breaking Results

### 19.1. Drop ORDER BY

`ORDER BY` never changes the logical record count. It is only needed for ordering data, not counting; in many DBMSs, `ORDER BY` inside a count query causes errors or wasted work.

### 19.2. Drop Fetch-Only JOINs

A `Publisher` join used solely for DTO display or fetching can be omitted in the count. However, if an `INNER JOIN` filters to books having a `Publisher` and the data query genuinely excludes publisher-less books, the count must preserve that exclusion.

### 19.3. Prefer EXISTS for Existence Checks

When filtering by "at least one child", `EXISTS` avoids row multiplication. Since optimizers can pick different plans, benchmark on your actual DBMS.

### 19.4. Indexes Supporting Counts

Candidate indexes depending on workload:

~~~sql
create index idx_books_status_created_id
    on books(status, created_at, id);

create index idx_book_tags_book_id
    on book_tags(book_id);

create index idx_book_tags_tag_book_id
    on book_tags(tag, book_id);
~~~

These are logical examples, not blanket advice: with `LIKE 'java%'`, index usability depends on collation, case normalization, pattern shape, and DBMS operator classes. Indexes also add write and storage costs; inspect `EXPLAIN`/execution plans and production query statistics.

### 19.5. Avoid Needless DISTINCT

If the count query reads only `books` with no row-multiplying join, `count(distinct b.id)` offers no benefit over `count(b)`. `DISTINCT` can add extra deduplication overhead. Use it only when semantics demand it.

### 19.6. When Counting Is Too Expensive

Depending on business requirements, you can:

- Return `Slice`/cursor instead of a total count.
- Compute counts on demand rather than on every request.
- Cache totals with explicit TTL/invalidation if slight staleness is acceptable.
- Maintain counters or materialized aggregates with appropriate consistency guarantees.
- Move heavy reports to pre-aggregated tables.

Never return an approximate count for an API promising an exact `totalElements` without explicitly revising the contract.

## 20. Avoiding Bugs with Dynamic Sorting and Filtering

When users choose sort fields, never concatenate raw request strings into HQL:

~~~java
// UNSAFE if sortBy comes directly from the client.
String hql = "select b from Book b order by " + sortBy;
~~~

Use an allow-list:

~~~java
public enum BookSort {
    CREATED_AT,
    TITLE
}

String sortExpression = switch (sortBy) {
    case CREATED_AT -> "b.createdAt";
    case TITLE -> "b.title";
};

String hql = "select b from Book b " +
        "where b.status = :status " +
        "order by " + sortExpression + ", b.id";
~~~

The count query **does not need** `sortExpression`. Both data and count queries must bind the same tenant and filter predicates.

Never let clients supply HQL `whereClause`/`joinClause` fragments reused across both queries. That creates both security vulnerabilities and fragile count semantics.

## 21. Scenarios Where It Is Easy to Pick the Wrong Count

### 21.1. Many-to-Many with Multi-Tag Filters

A `Book` has three matching tags. Counting after `JOIN b.tags` yields 3. Fix: `count(distinct b.id)` or `EXISTS`.

### 21.2. LEFT JOIN with Predicate in WHERE

~~~sql
select b.id
from books b
left join publishers p on p.id = b.publisher_id
where p.name like 'A%';
~~~

Even with `LEFT`, `p.name LIKE ...` in `WHERE` excludes books without a `Publisher` because `p.name` is `NULL`. A count dropping the join and predicate would overcount. Preserve the filtering semantics.

### 21.3. LEFT JOIN with Predicate in ON

~~~sql
select b.id, p.name
from books b
left join publishers p
  on p.id = b.publisher_id
 and p.name like 'A%';
~~~

Here the `ON` condition decides which `Publisher` attaches, **without excluding the root `Book`**. If all `Book`s are returned, the count can drop the left join and count all `Book`s (assuming the to-one relation does not multiply roots). Putting predicates in `WHERE` vs. `ON` is not equivalent.

### 21.4. Two Collections Joined Together

If a `Book` has many reviews and many tags, joining both produces a row product. `count(b)` is wrong; `count(distinct b.id)` fixes the root total, though separate `EXISTS` subqueries are often clearer.

### 21.5. Grouped Reports

A page displays one row per `Publisher`. The count must count `Publisher` groups passing `HAVING`, not the books inside those groups.

### 21.6. Collection FETCH with Pagination

The count query might be accurate while the data query still loads too many SQL rows or triggers Hibernate's in-memory pagination warning. Use ID-first pagination or separate collection queries.

### 21.7. DTO-Only Queries

If the DTO has one row per `Book`, count `Book`s. If the DTO has one row per `(Book, Tag)` pair, count pairs. Never guess the counting unit solely from the root entity name.

### 21.8. Nested Conditions and Soft Deletes

If the data query checks `archivedAt is null` and the count query forgets it, the total will be inflated. Define predicates once and build two separate queries so they stay aligned.

## 22. Testing Pagination and Counting Behavior

When writing persistence integration tests, seed data that exposes differences between root counts and joined row counts:

- Book A with **two** matching tags.
- Book B with **one** matching tag.
- Book C with non-matching tags.
- Book D without a `Publisher` that must still appear if the data query uses `LEFT JOIN FETCH`.
- At least one `DRAFT` `Book` that must be excluded.
- Books in another tenant or soft-deleted if the app enforces those filters.

Core assertions:

~~~java
// Illustrates business expectations; data setup omitted.
assertEquals(2, page.content().size());
assertEquals(2L, page.totalElements());
assertEquals(
        List.of(bookAId, bookBId),
        page.content().stream().map(Book::getId).toList()
);
~~~

Across multiple pages, verify:

1. Root IDs do not repeat within a page.
2. Ordering is stable with a unique tie-breaker.
3. Merging all pages neither loses nor duplicates any `Book` on a stable snapshot.
4. `total` matches qualifying `Book`s, not tag rows.
5. Both data and count filters enforce tenant/ACL/soft-delete predicates.
6. Books without optional associations respect `LEFT`/`INNER` contract rules.
7. Empty filter results return empty content and total 0.
8. `GROUP BY`/`HAVING` queries count groups, not source records.
9. No pagination-over-collection-fetch occurs on limited queries.
10. With ID-first paging, graph fetches preserve initial ID ordering after reordering.

Tests like these catch logic bugs that single-tag fixtures completely miss.

## 23. Inspecting Actual SQL and Row Counts

When debugging wrong pagination totals, inspect the **executed SQL and returned row counts**.

Hibernate 6 provides the `org.hibernate.SQL` logger; `org.hibernate.orm.jdbc.bind` logs bind values when `TRACE` is enabled in controlled environments. Avoid broad `TRACE` parameter logging in production when data contains secrets or PII.

Hibernate statistics can be enabled in test environments:

~~~properties
hibernate.generate_statistics=true
~~~

Metrics to compare:

| Metric | Reason |
| --- | --- |
| Unique root entities | Business unit of the page |
| Post-join SQL rows | Detects row multiplication |
| Count query result | Must equal total qualifying logical roots |
| Query plan and indexes | Measures `DISTINCT`/`EXISTS` cost |
| Round trips and latency | Two queries can still beat one heavy join |
| Collection fetch sizes | Detects overly broad collection loading |
| Actual page size | Confirms pagination slices roots accurately |
| Cache/persistence context state | Avoids misreading due to already-managed entities |

An accurate `count(distinct ...)` with an expensive execution plan still warrants tuning. Conversely, a fast `count(*)` counting the wrong business unit is never acceptable.

## 24. Count Query Decision Checklist

Before writing a count query, answer in order:

1. **What is one item on a page?** A `Book`, DTO, group, or `(Book, Tag)` pair?
2. **Can each root appear multiple times in the outer result relation?** Are there to-many joins or Cartesian products?
3. **Which `JOIN`s exist purely for fetching/display?** Drop them from the count if they do not alter eligibility.
4. **Which `JOIN`s exist for filtering?** Preserve filter semantics; consider rewriting as `EXISTS`.
5. **Does the data query use `DISTINCT`?** Clarify whether `DISTINCT` deduplicates roots or projection values.
6. **Is there `GROUP BY`/`HAVING`?** Count groups passing `HAVING`, not raw roots.
7. **Is pagination combined with a collection fetch join?** If so, fix the data query too, not just the count query.
8. **Are access control/tenant/soft-delete filters identical?** Never drop any business constraint.
9. **Is `ORDER BY` in the count query?** Usually remove it.
10. **Is an exact `COUNT` truly needed?** If not, consider `Slice`/cursor and skip counting.
11. **Must both queries share a snapshot?** Pick transaction isolation matching that requirement.
12. **Have you tested with multi-child fixtures across multiple pages?** That is where count mismatches surface.

## 25. Practice Exercises

### Exercise 1 — Fixing a Total Inflated by Tags

Given:

~~~java
select b
from Book b join b.tags tag
where tag like :prefix
~~~

One `Book` has three matching tags. Write two count queries ensuring the total counts `Book`s: one using `COUNT DISTINCT` and one using `EXISTS`.

### Exercise 2 — Removing Fetch Join

Data query:

~~~java
select b
from Book b left join fetch b.publisher
where b.status = :status
~~~

Write the matching count query and explain why `LEFT JOIN FETCH` is unnecessary.

### Exercise 3 — Preserving Semantics When Filtering Associations

Data query:

~~~java
select b
from Book b join b.publisher p
where p.name like :name
~~~

Can the count query drop the `Publisher` join? Explain based on the qualifying `Book` set, not just the fact that `Publisher` is to-one.

### Exercise 4 — Two Collections

`Book` has `tags` and `reviews`. Write a count query for books with at least one `java%` tag and at least one approved review, avoiding Cartesian multiplication from two joins.

### Exercise 5 — Paginating Collections

The UI needs each `Book` with all its tags. Design the ID-page query, graph-fetch query, and count query; explain why the tag-fetch step omits limit/offset and why reordering by the ID list is required.

### Exercise 6 — Grouped Pagination

A data query groups books by `Publisher` with `HAVING` at least five books. Explain why `count(b)` does not give the UI's group count, then write native SQL counting groups passing `HAVING`.

### Exercise 7 — Consistency

One request selects the page first, another request deletes a `Book`, and then the first request runs the count query. Can `totalElements` differ from the earlier snapshot's item count? Is `@Transactional(readOnly=true)` enough to prevent this across every DBMS?

**Hints:** (1) `count(distinct b.id)` or outer `count(b)` with correlated `EXISTS`; (2) `select count(b) from Book b where b.status = :status`; (3) no, because `p.name` determines the eligible `Book` set; (4) two `EXISTS` subqueries; (5) page IDs, fetch collections without pagination, reorder; (6) count derived grouped rows; (7) yes it can differ; isolation/snapshot settings govern it.

## 26. References

- [Hibernate ORM 6.6 — HQL Query Language](https://docs.hibernate.org/orm/6.6/querylanguage/html_single/Hibernate_Query_Language.html): joins, fetch joins, distinct, aggregates, subqueries, and pagination.
- [Hibernate ORM 6.6 — User Guide](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html): Criteria, querying, fetch strategies, pagination, and transaction behavior.
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/): `COUNT`, `DISTINCT`, `GROUP BY`, `HAVING`, Criteria API, and query result semantics.
- [Spring Data JPA — Reference Documentation](https://docs.spring.io/spring-data/jpa/reference/jpa/query-methods.html): `@Query`, `countQuery`, pagination, and repository query generation.
- [Spring Data Commons — Paging and Sorting](https://docs.spring.io/spring-data/commons/reference/repositories/query-methods-details.html): `Page`, `Slice`, and repository pagination.

**Conclusion:** never copy a data query verbatim to count results. The data query may use fetch joins, projections, ordering, or filter joins; the count query must return **the number of logical page units** under **the exact same business predicates**, while dropping fetches/sorts and rewriting joins with `COUNT DISTINCT` or `EXISTS`. For collection fetches, fix data pagination too using ID-first loading or an equivalent strategy. Two queries with different SQL shapes are completely sound—as long as they describe the same logical result set, enforce the same access permissions, and uphold the consistency level the application demands.
