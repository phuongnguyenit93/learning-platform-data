# Choosing return types by use case and query cost

The return type of a Spring Data JPA method is part of the data-access contract. It tells callers how many results can appear, what metadata they receive, what shape each element has, and how long resources remain valid.

A search screen needing total page counts has different needs from a "load more" button. A check for whether a course code exists does not need to load the entire entity. Nor should a large export job pull an entire table into a `List` just because the call syntax is convenient.

This lesson places these choices inside the persistence layer of a learning application: choose a type sufficient for business needs, then verify the SQL and the actual amount of data loaded. Examples use Java 17, `jakarta.persistence`, and Spring Data JPA 3.5 in a Spring Boot 3 application.

## 1. Answer four questions before choosing a type

### How many results can there be?

- Zero or one: consider `Optional<T>`.
- Exactly one by business rule: still define behavior when data is missing or duplicated.
- Many yet bounded: use a capped list or a partial result slice.
- Very many needing sequential traversal: consider scrolling or streaming.

### What metadata does the caller need?

The list of elements, a "more available" signal, total result count, and a continuation position are different pieces of information. Do not ask for total counts just because a wrapper type happens to exist.

### What does each element need to contain?

An entity may be needed to run business behavior inside a transaction, whereas a course card usually only needs ID, code, title, and creation timestamp. This is a choice between entities and projections/DTOs, independent of `Page` vs. `Slice`.

### Who is responsible for resource lifecycles?

A materialized `List` or DTO does not share the same resource contract as a `Stream` tied to a query. Callers must know how long they can retain results and whether they must close resources.

You can write the selection as:

```text
Số lượng + Metadata + Hình dạng phần tử + Vòng đời tài nguyên
                           |
                           v
                Hợp đồng repository
```

For example, `Slice<CourseSummary>` expresses "a partial read result, no total count needed, each element is summary data." `Optional<Course>` expresses "there may be no matching entity."

## 2. Query cost is not just the number of SQL statements

A practical breakdown:

| Cost component | Example causes |
| --- | --- |
| Database-side work | Filtering, joins, sorting, aggregates, offset processing |
| Round trips to database | Data query, count query, triggered association queries |
| Data transferred over JDBC | Row counts and column widths |
| Java object construction | Entities, proxies, DTOs, collections |
| Persistence context | Entity tracking and holding references |
| Resource retention time | Connections, cursors, transactions |
| Post-query processing | Mapping, serialization, collecting all data in memory |

You can use a guiding expression:

```text
Thời gian đọc ≈ công việc database
              + truyền dữ liệu
              + dựng đối tượng
              + xử lý ở ứng dụng
```

This is not a benchmarking formula. It reminds us that "one query" is not necessarily cheaper than "two queries": a single join returning hundreds of thousands of rows can cost more than two small, well-indexed queries.

Similarly, changing `Page` to `Slice` addresses only the total-count metadata. It does not automatically fix a massive join, overly wide content columns, or N+1 when accessing associations.

## 3. Quick selection table by need

| Need | Typically suitable type | Cost or condition to remember |
| --- | --- | --- |
| Find by unique code | `Optional<Course>` | Does not create uniqueness or add limit 1 by itself |
| Check existence | `boolean` from `existsBy...` | Avoids loading the entity just to check |
| Count matching courses | `long` from `countBy...` | Database still computes total matching conditions |
| Show ten newest courses | `List<CourseSummary>` with `Top10` | Requires clear ordering |
| Show a page with total pages | `Page<CourseSummary>` | May execute an extra count query |
| "Load more" without total count | `Slice<CourseSummary>` | Usually reads one extra element to detect more data |
| Only need a list at a range | `List<CourseSummary>` with `Pageable` | No automatic total count or `hasNext` |
| Sequentially scan large data | `Window<CourseSummary>` with keyset | Requires sort keys and matching indexes |
| Process rows inside transaction | `Stream<CourseSummary>` | Must close stream; check provider and driver |

No single type is best for every repository. The options above follow specific usage needs, not a ranking from fastest to slowest.

## 4. Illustrative model and repository

An entity sufficient for the examples:

```java
package com.example.learning;

import java.time.Instant;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "courses")
public class Course {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true)
    private String code;

    @Column(nullable = false)
    private String title;

    @Column(nullable = false)
    private boolean published;

    @Column(nullable = false)
    private Instant createdAt;

    @Column(length = 10000)
    private String description;

    protected Course() {
    }

    public Course(
            String code,
            String title,
            boolean published,
            Instant createdAt,
            String description) {
        this.code = code;
        this.title = title;
        this.published = published;
        this.createdAt = createdAt;
        this.description = description;
    }

    public Long getId() {
        return id;
    }

    public String getCode() {
        return code;
    }

    public String getTitle() {
        return title;
    }

    public boolean isPublished() {
        return published;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }

    public String getDescription() {
        return description;
    }

    public void rename(String title) {
        this.title = title;
    }
}
```

Read DTO omitting description content:

```java
package com.example.learning;

import java.time.Instant;

public record CourseSummary(
    Long id,
    String code,
    String title,
    Instant createdAt
) {
}
```

Place each public type in its corresponding Java file in the sample project. The repository uses distinct names before `By` to indicate intent; do not declare methods differing only by return type while sharing the same name and parameters.

```java
package com.example.learning;

import java.util.List;
import java.util.Optional;
import java.util.stream.Stream;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.ScrollPosition;
import org.springframework.data.domain.Slice;
import org.springframework.data.domain.Window;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;

public interface CourseRepository
        extends JpaRepository<Course, Long> {

    Optional<Course> findByCode(String code);

    boolean existsByCode(String code);

    long countByPublishedTrue();

    Optional<CourseSummary>
        findFirstByPublishedTrueOrderByCreatedAtDescIdDesc();

    List<CourseSummary>
        findTop10ByPublishedTrueOrderByCreatedAtDescIdDesc();

    List<CourseSummary> findListByPublishedTrue(
        Pageable pageable
    );

    Page<CourseSummary> findPageByPublishedTrue(
        Pageable pageable
    );

    Slice<CourseSummary> findSliceByPublishedTrue(
        Pageable pageable
    );

    Window<CourseSummary>
        findFirst100ByPublishedTrueOrderByCreatedAtAscIdAsc(
            ScrollPosition position
        );

    @Query("""
        select new com.example.learning.CourseSummary(
            c.id, c.code, c.title, c.createdAt
        )
        from Course c
        where c.published = true
        order by c.createdAt asc, c.id asc
        """)
    Stream<CourseSummary> streamPublishedSummaries();
}
```

The record has a constructor matching the selected attributes, so it can be used as a class-based projection. Derived query methods use the result type to construct the projection. For the stream `@Query`, the example writes a constructor expression explicitly to clarify the selected columns.

The illustrative repository uses the default lookup strategy, allowing derived queries and `@Query` to coexist. Scrolling and projection methods must be verified against the project's actual Spring Data JPA version.

## 5. Optional<T>: expresses absence, not result limiting

```java
Optional<Course> findByCode(String code);
```

The contract is zero or one result:

| Matching data | Expected outcome |
| --- | --- |
| None | `Optional.empty()` |
| One | `Optional` containing the element |
| More than one | Result-size error, typically translated by Spring to `IncorrectResultSizeDataAccessException` |

`Optional` does not mean "pick an arbitrary row." For a unique course-code rule, a database unique constraint is required. Declaring `@Column(unique = true)` expresses mapping metadata; in migration-managed schemas, the migration must create the actual constraint.

Spring Data documentation clearly separates single results, collections, and `Optional` wrappers; single results are invalid when multiple matching rows exist. [Repository Query Return Types](https://docs.spring.io/spring-data/jpa/reference/3.5/repositories/query-return-types-reference.html).

If the business requirement is "fetch the latest published course," multiple matching rows are normal. In that case use:

```java
Optional<CourseSummary>
    findFirstByPublishedTrueOrderByCreatedAtDescIdDesc();
```

`First` applies an intentional limit; `OrderBy` defines which row is chosen. `id` serves as a tie-breaker when multiple courses share `createdAt`. Do not use `First` to hide data errors that should have been unique.

If returning `Course` directly, absence might be represented by `null` or trigger exceptions under package/method nullability constraints. `Optional` makes the contract explicit. Repository methods returning collections represent absence as empty collections rather than `null`; do not wrap a `List` inside `Optional` just to express "no rows." [Null Handling of Repository Methods](https://docs.spring.io/spring-data/jpa/reference/3.5/repositories/null-handling.html).

## 6. boolean and counts: fetch only the answer needed

To answer "does this code exist yet?":

```java
boolean exists = repository.existsByCode("SPRING-101");
```

You do not need to write:

```java
boolean exists = repository.findByCode("SPRING-101").isPresent();
```

The second form may load entity columns even though the caller only wants yes/no. `existsBy...` states the intent properly and gives infrastructure the chance to use an appropriate existence check. Exact SQL depends on how the query is declared, provider version, and database; observe SQL rather than assuming every exists uses the exact same template.

If you need a total count:

```java
long publishedCount = repository.countByPublishedTrue();
```

Do not load a list and call `size()` just to count. Aggregates avoid transferring all rows to the application, though counting itself can still be costly on the database for large datasets or complex filters.

Also avoid replacing existence checks with `countBy... > 0` out of habit: counting every matching row gathers more information than "at least one exists."

Two correctness notes:

- Checking existence then inserting does not protect against two concurrent transactions; a unique constraint blocks duplicates in the database.
- Primitive types fit only when a result always has a value. Aggregates like `sum` or `avg` on an empty set can return `null`; when using them, choose wrappers/`Optional` or `coalesce` with a defined default meaning.

## 7. List<T>: simple when quantity is controlled

`List` fits small datasets or clearly bounded queries.

```java
List<CourseSummary> latest =
    repository
        .findTop10ByPublishedTrueOrderByCreatedAtDescIdDesc();
```

The limit comes from `Top10` in the query method, not from `List` itself.

A method like `List<Course> findByPublishedTrue()` can load all published courses. If the count grows from dozens to millions, the return contract stays the same while query time, memory, and response size change drastically.

You can receive a list for a range:

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

PageRequest request = PageRequest.of(
    0,
    50,
    Sort.by(
        Sort.Order.desc("createdAt"),
        Sort.Order.desc("id")
    )
);

List<CourseSummary> items =
    repository.findListByPublishedTrue(request);
```

This list does not provide `getTotalElements()` or `hasNext()`. You cannot infer with certainty "another page exists" just because 50 elements arrived: the total dataset might be exactly 50.

Operations like the following do not reduce data fetched:

```java
repository.findAll().stream().limit(50).toList();
```

`findAll()` already builds the list before the Java `Stream` applies `limit`. To make the database limit results, put limits/pagination in the query method.

Similarly, changing `List` to `Set` does not automatically add SQL `DISTINCT` or reduce rows read. Deduplicating in Java and defining uniqueness in SQL are two different things.

## 8. Page<T>: pay for total-count metadata when users need it

An admin UI might need to display "page 3 of 87" and allow jumping to arbitrary pages. In that case `Page` carries the right information:

```java
Page<CourseSummary> page =
    repository.findPageByPublishedTrue(request);

List<CourseSummary> items = page.getContent();
long total = page.getTotalElements();
int pages = page.getTotalPages();
boolean hasNext = page.hasNext();
```

To obtain the total count, Spring Data may execute an additional count query alongside the data query. A count query with multiple joins, distinct, or complex conditions can be significant.

Do not write a rule saying "`Page` always runs exactly two queries." Infrastructure optimizes away the count when total can be inferred from result size and `Pageable`. [PageableExecutionUtils API](https://docs.spring.io/spring-data/relational/reference/data-commons/api/java/org/springframework/data/support/PageableExecutionUtils.html).

When using complex `@Query`, a custom `countQuery` may be needed. The count conditions must match the data query's element set. A fast count that counts different objects produces wrong metadata.

`Page` also does not guarantee the data and count queries see the same snapshot under every isolation configuration. With changing data, define the screen's consistency requirement before treating total counts as a static truth.

Use `Page` when total counts have value for the caller. If the UI only has a "load more" button, this is usually unnecessary metadata.

## 9. Slice<T>: know whether more exists without knowing the total

```java
Slice<CourseSummary> slice =
    repository.findSliceByPublishedTrue(request);

List<CourseSummary> items = slice.getContent();

if (slice.hasNext()) {
    Pageable next = slice.nextPageable();
}
```

For normal paginated `Slice` queries, Spring Data reads up to the requested size plus one extra element to determine if more data exists. The extra element is excluded from the returned content.

For example, with page size 50:

```text
Database có thể trả tối đa 51 phần tử cho bước đọc
Ứng dụng trả tối đa 50 phần tử trong Slice
Phần tử thứ 51 cho biết hasNext = true
```

`Slice` does not need to compute a total count just to supply its metadata. `List` with `Pageable` is even simpler if `hasNext` is not needed either. These differences are covered in pagination and result-consumption docs. [Defining Query Methods](https://docs.spring.io/spring-data/jpa/reference/3.5/repositories/query-methods-details.html#repositories.special-parameters).

Switching from `Page` to `Slice` does not eliminate offsets. Page 10,000 can still force the database to scan past a lot of data before the requested position. Improving count cost and improving how the next position is found are two separate decisions.

Additionally, `Slice` does not fix a query with a collection fetch join that is being paginated in memory. Inspect actual SQL when combining limits with fetch plans.

## 10. Entity and projection: a different decision from Page vs Slice

Compare:

```java
Page<Course>
```

and:

```java
Page<CourseSummary>
```

Both request `Page` metadata. Yet each element's shape differs.

### When an entity is needed

Entities fit when the service needs to run business behavior and modify state within the persistence context:

```java
@Transactional
public void renameCourse(String code, String title) {
    Course course = repository.findByCode(code)
        .orElseThrow(() ->
            new IllegalArgumentException("Không tìm thấy khóa học")
        );

    course.rename(title);
}
```

This snippet assumes the method belongs to a Spring service called through a transaction proxy. Because the entity is managed, changes can be synchronized on flush/commit via dirty checking.

### When read data is needed

`CourseSummary` omits `description`, making it suitable for course card lists. With properly built query projections, the application can reduce selected columns and managed objects.

A DTO is read data, not a managed entity. Mutating a DTO does not make JPA automatically update database rows.

If preferring an interface, an equivalent closed projection can be:

```java
public interface CourseCard {
    Long getId();
    String getCode();
    String getTitle();
}
```

Inspect generated queries, especially when using open projections or nested association properties. Projecting through nested properties can create joins and materialize related entities more fully than expected; the name "projection" does not guarantee every case reads only a few columns. [Spring Data JPA Projections Documentation](https://docs.spring.io/spring-data/jpa/reference/3.5/repositories/projections.html).

### Mapping after loading entities does not reduce selected columns

```java
Page<CourseSummary> summaries =
    entityPage.map(course ->
        new CourseSummary(
            course.getId(),
            course.getCode(),
            course.getTitle(),
            course.getCreatedAt()
        )
    );
```

This mapping may suit the API, yet `entityPage` has already been loaded. It does not go back in time to make the initial query select only DTO columns.

Separate two goals: shaping the response as DTOs and reducing queried data. Sometimes one projection achieves both, while plain Java mapping directly solves only the first goal.

## 11. Window<T> and keyset: continue from a key instead of skipping many rows

When sequentially scanning a large dataset, keyset scrolling is an option worth evaluating.

The illustrative repository already declared:

```java
Window<CourseSummary>
    findFirst100ByPublishedTrueOrderByCreatedAtAscIdAsc(
        ScrollPosition position
    );
```

Initial position:

```java
ScrollPosition position = ScrollPosition.keyset();
```

After each window, extract the last element's position to continue reading. A job can use a service reading one window at a time:

```java
package com.example.learning;

import org.springframework.data.domain.ScrollPosition;
import org.springframework.data.domain.Window;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CourseWindowReader {

    private final CourseRepository repository;

    public CourseWindowReader(CourseRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public Window<CourseSummary> read(ScrollPosition position) {
        return repository
            .findFirst100ByPublishedTrueOrderByCreatedAtAscIdAsc(
                position
            );
    }
}
```

Job orchestration, kept outside a single transaction spanning the entire run:

```java
ScrollPosition position = ScrollPosition.keyset();

while (true) {
    Window<CourseSummary> window = reader.read(position);

    for (CourseSummary item : window) {
        process(item);
    }

    if (!window.hasNext()) {
        break;
    }

    position = window.positionAt(window.size() - 1);
}
```

`reader` here is the `CourseWindowReader` Spring bean; `process` is the job's processing step. Position is updated whenever the window has further data.

Conditions for this design to work well:

- Stable ordering with a tie-breaker key, such as `createdAt, id`.
- Non-null values for sort keys.
- Projection includes the attributes needed to extract the keyset; `CourseSummary` contains both `createdAt` and `id`.
- Indexes matching filter and sort conditions, verified via execution plans.

Spring Data JPA supports offset and keyset scrolling. `Window` itself does not indicate which was chosen; the example uses `ScrollPosition.keyset()` to express the choice. Scrolling for string-based queries also has version-dependent support limits, so the example uses a derived query. [Scrolling and Keyset-Filtering Documentation](https://docs.spring.io/spring-data/jpa/reference/3.5/jpa/query-methods.html#jpa.query-methods.scroll).

Keyset fits "read next after this position," and does not provide jumping directly to page 500. Nor does it create a fixed snapshot: if courses are published, hidden, or change sort keys between reads, the result set can shift. Jobs requiring consistent exports must also define snapshot policies, timestamps, or cutoff conditions.

## 12. Stream<T>: a resource contract that must be explicit

A service consuming a stream directly inside the transaction:

```java
package com.example.learning;

import java.util.function.Consumer;
import java.util.stream.Stream;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CourseExportService {

    private final CourseRepository repository;

    public CourseExportService(CourseRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public void processPublished(
            Consumer<CourseSummary> consumer) {

        try (Stream<CourseSummary> stream =
                repository.streamPublishedSummaries()) {

            stream.forEach(consumer);
        }
    }
}
```

The transaction must enclose the entire consumption of the stream. This example assumes the service is called through a Spring proxy and `consumer` executes synchronously within that call.

Do not return an open stream out of the service for a controller to consume after the transaction ends. Nor should you call `parallel()` to share reading tied to one persistence context across multiple threads.

Two limitations to evaluate:

1. `Stream` must be closed to release resources. `try-with-resources` makes this responsibility explicit.
2. Java's `Stream` type does not guarantee the JDBC driver fetches rows incrementally as expected. Fetch size, provider, driver, and database configuration affect actual behavior.

If the stream contains entities, read entities can also accumulate in the persistence context. DTOs in the example reduce original entity tracking, yet are not proof that the driver is not buffering the entire result set. Current return-types documentation explains transaction requirements, stream closing, and practical streaming limits. [Java Stream in Repository Query Return Types](https://docs.spring.io/spring-data/jpa/reference/repositories/query-return-types-reference.html#repositories.query-streaming).

Do not call `stream.toList()` on the whole dataset if the goal is avoiding holding all results in memory.

Beyond memory, consider connection hold time: a consumer calling a slow network service can keep the read transaction open for a long time. If per-element work is slow or needs retries, reading DTO windows in short transactions and processing outside transactions may fit better.

## 13. Lightweight-looking types that do not reduce cost by themselves

### Streamable is not synonymous with a cursor

`Streamable` is a convenience utility over a result set. Do not treat it as proof that the database is streaming rows without materializing a collection.

### Iterable does not mean lazy loading from the database

A general interface type like `Iterable` does not automatically configure batch sizes or cursor lifecycles. You must know how Spring Data JPA executes the specific method.

### CompletableFuture does not make JPA nonblocking

Async can offload calls to another executor when configured properly. It does not make JDBC nonblocking or eliminate database cost. Thread pools, connections, and transactions for the task still require design.

### Flux is not a drop-in replacement for List in JPA

Spring Data JPA relies on JPA/JDBC infrastructure. Changing a signature to a reactive type does not automatically provide a supported reactive repository like modules built for reactive data access.

This is why you should start from the specific module's execution behavior rather than relying solely on Java type names.

## 14. Remaining limits even after choosing the right wrapper

### Pagination requires stable ordering

Without an appropriate `ORDER BY`, repeated page requests can return elements in an unguaranteed order. When sorting by timestamps, adding a tie-breaker key like `id` resolves equal values.

### N+1 can still occur

`Page<Course>` limits only the number of root entities. If serializing each item accesses lazy associations, many additional queries can fire. Choose DTOs, projections, or fetch plans needed per use case and check SQL where data is actually consumed.

### Collection fetch joins can defeat limit efficiency

In Hibernate 6.6, paginating together with a collection fetch join may have to apply limits in memory rather than in the database. Returning only 50 content items does not prove only 50 rows were fetched. [Hibernate QuerySettings: pagination over collection fetch](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/cfg/QuerySettings.html).

A common design option to evaluate is paginating IDs or summary data first, then loading details for that bounded ID set; preserve order and avoid breaking total counts.

### Pageable.unpaged does not preserve safety bounds

If the API contract permits at most 50 items, do not let a branch pass `Pageable.unpaged()` and accidentally drop the limit. Page size, maximum bounds, and sort parameters must be validated at application boundaries.

### Count is not cheap just because it returns one number

A `long` value has a tiny payload, yet the database may have to scan many rows to compute it. Distinguish result size from the work required to produce the result.

## 15. Verify choices with data and SQL

You cannot measure query cost using unit tests with mocked repositories: mocks run no SQL, use no driver, and hold no persistence context.

A useful verification plan:

| What to verify | Data or observation |
| --- | --- |
| Behavior when single result absent | Nonexistent code, verify empty `Optional` |
| Uniqueness behavior | Real constraint and duplicate scenario |
| Order when values tie | Multiple rows sharing `createdAt` |
| `Slice` when more data exists | More rows than page size, then exact page size |
| `Page` with accurate total | Filter, joins, and count cover the same object set |
| Projection selects right columns | Select SQL and triggered queries |
| Deep offset | Execution plan and latency at multiple positions |
| Keyset | Continuation key, indexes, and ordered dataset |
| Stream | Fetch behavior, memory, and connection during the run |

Test data should span more than one page and include rows excluded by filters. With only three rows, a design that loads everything usually still looks fast.

When checking SQL counts, separate data-setup queries, read queries, counts, and lazy queries triggered during mapping/serialization. Do not enforce a rigid query count for `Page` while ignoring count optimizations or extra association accesses.

Performance measurements must run against a database and data volume close to operational needs. H2 is useful for testing basic behavior yet does not fully represent another DBMS's execution plans.

## 16. Applying to learning-platform use cases

| Use case | Justified output design |
| --- | --- |
| Check code before showing input feedback | `boolean existsByCode`; still keep unique constraint on write |
| Load course to rename title | `Optional<Course>` inside service transaction |
| Show ten newest courses | `List<CourseSummary>` with limit and sort |
| Admin table needing total pages | `Page<CourseSummary>` |
| Scrolling catalog to load more | `Slice<CourseSummary>` or keyset `Window` depending on navigation |
| Job scanning millions of courses | Keyset `Window` processed in chunks, or lifecycle-verified `Stream` |
| Show published course count | `long countByPublishedTrue` if exact count is needed |

To pick a type for a new method, state the caller's question in business terms first: "need to know if any exists," "need one unique record," "need 20 items and whether more remain," or "need total count to jump pages."

Then choose the item shape, data limit, metadata, and transaction lifecycle accordingly. Checking SQL confirms that the contract is fulfilled at an appropriate cost.

## 17. Practice exercise

1. Seed at least 125 published courses and a group of unpublished ones; give multiple rows the same `createdAt`.
2. Compare `Page`, `Slice`, and `List` with the same page size 50, same filter, and same sort.
3. Record the metadata each type provides and the actual SQL of each read.
4. Switch results from entity to `CourseSummary`; inspect the selected column list rather than only comparing JSON output.
5. Read with a keyset `Window` until the end and verify each ID appears exactly once when data is unchanged.
6. Test a stream job with a slow consumer, observe connection hold time, and compare against window-based processing.
7. Explain which types fit an admin screen, a load-more catalog, and an export job.

The goal is being able to explain both **the information a return type provides** and **the query work required to provide that information**.
