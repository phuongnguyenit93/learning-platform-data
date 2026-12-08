# Reducing Repeated Queries and the N+1 Problem

A task list page may display only 20 rows, yet the server sends more than 20 queries to the database. The cause is usually not the number of HTML elements, but how the ORM loads relationships. The application fetches the list of tasks in one query, and then each time it reads a task's assignee or comments, an extra query is issued. This is the **N+1 query** phenomenon.

In a Model–View–Controller (MVC) application, N+1 often appears when a Service returns entities with lazy relationships, and the Controller or View accesses those relationships inside a loop. The page still renders correctly, but response time grows with the number of records. As data scales from 10 to 100 or 1,000 rows, the number of round trips to the database can grow proportionally.

This lesson uses Spring MVC, Spring Data JPA, and Hibernate to explain how to detect and reduce repeated queries. The focus is on selecting data tailored to the screen, loading relationships intentionally, paginating safely, and measuring actual query counts.

## 1. What Is an N+1 Query?

N+1 is a query pattern in which the application executes:

1. One query to fetch a list of N primary records.
2. N additional queries, usually one per record, to fetch related data.

The total query count is approximately `1 + N`. If a screen has multiple relationships loaded separately, the query count can be even higher.

For example, a task list page needs to show each task's title and assignee's name. The initial query only fetches tasks:

```java
List<Task> tasks = taskRepository.findByProjectId(projectId);
```

The `Task` entity has a lazy relationship to `User`:

```java
@Entity
public class Task {
    @Id
    private Long id;

    private String title;

    @ManyToOne(fetch = FetchType.LAZY)
    private User assignee;
}
```

When the View reads `task.getAssignee().getDisplayName()` for each row, Hibernate may emit SQL like this:

```sql
-- Query 1: fetch N tasks
SELECT t.id, t.title, t.assignee_id
FROM task t
WHERE t.project_id = ?;

-- Query 2: fetch assignee of the first task
SELECT u.id, u.display_name
FROM app_user u
WHERE u.id = ?;

-- Query 3: fetch assignee of the second task
SELECT u.id, u.display_name
FROM app_user u
WHERE u.id = ?;

-- ... continues for the remaining tasks
```

If the list has 50 tasks and each task references a different assignee, the application may execute around 51 queries. If multiple tasks reference the same user, the first-level persistence context can reuse already-loaded entities and reduce actual queries; nevertheless, the query count can still grow with the number of distinct relationships.

```mermaid
flowchart TD
    A[Service loads Task list] --> Q1[Query 1: SELECT N Tasks]
    Q1 --> L[View loops over each Task]
    L --> Q2[Query 2: load Assignee of Task 1]
    L --> Q3[Query 3: load Assignee of Task 2]
    L --> QN[... Query N+1]
    Q2 --> R[Render HTML]
    Q3 --> R
    QN --> R
```

The core problem is that the number of database round trips scales with row count. Each individual query may be very fast, yet total network latency, statement preparation, planning, and data transfer overhead slow down the request.

## 2. Where Does N+1 Commonly Appear in MVC?

N+1 can appear anywhere an unloaded relationship is accessed, though several patterns are especially common in MVC applications.

**In the Service:** fetching a list of entities and then looping over each entity to call a repository for related data.

```java
List<Task> tasks = taskRepository.findByProjectId(projectId);

for (Task task : tasks) {
    User assignee = userRepository.findById(task.getAssigneeId()).orElse(null);
    // Prepare data for the View.
}
```

**In the View/template:** the Controller places entities into the Model, and the template reads lazy relationship properties inside a loop.

```html
<tr th:each="task : ${tasks}">
    <td th:text="${task.title}"></td>
    <td th:text="${task.assignee.displayName}"></td>
</tr>
```

**In a mapper:** the mapper converts entities to DTOs while accessing each lazy collection or relationship.

```java
return tasks.stream()
        .map(task -> new TaskRow(
                task.getId(),
                task.getTitle(),
                task.getComments().size()))
        .toList();
```

If `comments` is a lazy collection, calling `size()` can trigger a separate query per task.

**In a serializer:** an API returns entities directly; Jackson or another serializer invokes relationship getters to build JSON. Serialization inadvertently triggers lazy loading and can cause N+1 queries, circular reference loops, or lazy initialization errors.

The common thread is that display or mapping code does not realize a getter can trigger a database query. Therefore, explicitly define which data must be loaded before crossing the Controller–View boundary.

## 3. Do Not Confuse N+1 with Every Multi-Query Case

A request executing multiple queries is not automatically poor design. A page may legitimately need:

- One query to fetch the task list.
- One query to count total records for pagination.
- One query to fetch summary statistics.

This can be a reasonable and constant query count that does not grow with row count. What is concerning is an extra query executed repeatedly for each entity.

| Query Pattern | Typical Count | Assessment |
|---|---:|---|
| Single list query | 1 | Normal |
| List query and count query | 2 | Usually reasonable for `Page` |
| One list query plus one query per row | `1 + N` | Sign of N+1 |
| One list query plus one batch query per group of 32 rows | Around `1 + ceil(N/32)` | Likely batch fetching; measure and evaluate |
| Single join query fetching display data | 1 | Can be good, but inspect result size and join behavior |

The goal is not to force every request down to exactly one SQL statement. The goal is an intentional query count that does not grow linearly and unexpectedly with the number of items, while avoiding oversized joins or overfetching.

## 4. Design Data for the Screen Instead of Returning Arbitrary Entities

In MVC, a View usually only needs a specific set of fields. For example, a task list only needs ID, title, assignee name, status, and due date. The View does not need the full `User` entity, their permissions list, or all comments.

A clean design creates a **ViewModel** or DTO tailored to the screen:

```java
public record TaskListItem(
        Long id,
        String title,
        String assigneeName,
        TaskStatus status,
        LocalDate dueDate) {
}
```

The MVC flow then becomes:

```mermaid
flowchart LR
    B[Browser] --> C[TaskController]
    C --> S[TaskQueryService]
    S --> R[Screen-specific repository query]
    R --> DB[(Database)]
    DB --> R
    R --> S
    S --> DTO[TaskListItem DTO]
    DTO --> C
    C --> V[View renders available fields]
```

The View does not access repositories and does not trigger lazy loading. The Service executes a query designed for the screen and returns a fully populated DTO.

Controller and Service example:

```java
@GetMapping("/projects/{projectId}/tasks")
public String list(
        @PathVariable long projectId,
        Model model) {
    model.addAttribute("tasks", taskQueryService.getTaskList(projectId));
    return "tasks/list";
}
```

```java
@Transactional(readOnly = true)
public List<TaskListItem> getTaskList(long projectId) {
    return taskRepository.findTaskListItems(projectId);
}
```

DTO projections are often a strong choice for read screens because they express the exact data required, reduce column count, and carry no lazy relationships.

## 5. Approach 1: Use DTO Projection to Fetch Exactly the Required Fields

With Spring Data JPA, a JPQL constructor expression can return a DTO directly:

```java
public interface TaskRepository extends JpaRepository<Task, Long> {

    @Query("""
        select new com.example.tasks.TaskListItem(
            t.id,
            t.title,
            a.displayName,
            t.status,
            t.dueDate
        )
        from Task t
        left join t.assignee a
        where t.project.id = :projectId
        order by t.createdAt desc
        """)
    List<TaskListItem> findTaskListItems(@Param("projectId") long projectId);
}
```

The class name in `select new` must be the fully qualified DTO name, and the constructor must match the order and types of the expressions. The example uses a `record`, which has a matching canonical constructor.

The generated SQL joins the assignee within the same query:

```sql
SELECT t.id, t.title, u.display_name, t.status, t.due_date
FROM task t
LEFT JOIN app_user u ON u.id = t.assignee_id
WHERE t.project_id = ?
ORDER BY t.created_at DESC;
```

For read-only lists, projections offer these advantages:

- Fetches only the columns the screen needs.
- Does not return entities whose lazy relationships the View might accidentally access.
- Avoids maintaining an entire entity graph in the persistence context.
- Allows placing joins, aggregations, and filter predicates directly in the query.
- Makes the screen's data contract easy to test.

Projections are not always needed. If a business operation modifies an aggregate, invokes Model behavior, or saves entities, load the appropriate aggregate and operate within a transaction. Do not use DTO projections to bypass protecting Model invariants.

## 6. Approach 2: Use Fetch Join for Relationships Needed Together

When you need entities along with specific relationships, JPQL `join fetch` instructs Hibernate to load the relationship in the main query.

For example, a task list needing `assignee`:

```java
@Query("""
    select t
    from Task t
    left join fetch t.assignee
    where t.project.id = :projectId
    order by t.createdAt desc
    """)
List<Task> findAllWithAssignee(@Param("projectId") long projectId);
```

When `Task` is loaded, `assignee` is already present in the join result. If the View reads `task.getAssignee().getDisplayName()`, Hibernate does not need to emit an extra query per task.

Fetch join is suitable when:

- The screen or use case clearly knows which relationships are needed.
- The number of fetched relationships is controlled.
- Returned data does not produce excessive rows due to collection joins.
- Entity access lifecycle stays within an appropriate transaction.

Do not add `fetch` to every relationship just to avoid lazy loading. Fetching unnecessary relationships increases data transfer, memory usage, and SQL complexity.

### Distinguishing To-One Relationships from Collections

Fetch joining `@ManyToOne` or `@OneToOne` generally does not multiply root rows because each entity references at most one related entity. This is relatively safe for paginated lists, provided the relationship truly has the uniqueness declared in the mapping.

Fetch joining a collection such as `@OneToMany` behaves differently. A task can have many comments, so the SQL result contains multiple rows for the same task. Hibernate must deduplicate rows back into root entities and their corresponding collections.

Example:

```java
@Query("""
    select distinct t
    from Task t
    left join fetch t.comments
    where t.project.id = :projectId
    """)
List<Task> findAllWithComments(long projectId);
```

`distinct` keeps JPA-level entity results from duplicating the same `Task`; it does not eliminate the SQL rows generated by comments. If a task has 20 comments, that single task still produces roughly 20 join result rows.

## 7. Be Careful When Fetching Collections Alongside Pagination

Avoid arbitrarily combining collection `join fetch` with `Pageable`.

Suppose you want 20 tasks, each with multiple comments. The database paginates over the post-join rows rather than the 20 root entities. Results may be cut off mid-comment for a task, or Hibernate may be forced to load many rows and paginate in memory. This breaks performance expectations and can consume large amounts of RAM.

In Hibernate, paginating a collection fetch query can emit a warning about in-memory pagination. You can enable fail-fast configuration in development/test environments:

```yaml
spring:
  jpa:
    properties:
      hibernate.query.fail_on_pagination_over_collection_fetch: true
```

Behavior and configuration keys can depend on the Hibernate version; check the warnings for your version.

### First Solution: Projection for the List

If the page only needs the comment count, it does not need the entire collection. An aggregated query per task can be used:

```java
@Query(value = """
    select new com.example.tasks.TaskListItemWithCommentCount(
        t.id,
        t.title,
        a.displayName,
        t.status,
        count(c.id)
    )
    from Task t
    left join t.assignee a
    left join t.comments c
    where t.project.id = :projectId
    group by t.id, t.title, a.displayName, t.status
    order by t.id desc
    """,
    countQuery = """
        select count(t)
        from Task t
        where t.project.id = :projectId
    """)
Page<TaskListItemWithCommentCount> findTaskRows(
        @Param("projectId") long projectId,
        Pageable pageable);
```

This example joins only one collection and groups by the selected fields. When multiple collections are needed, evaluate the risk of row multiplication: joining 10 comments with 5 attachments can produce 50 rows for a single task. In that case, split aggregate queries or use separate projections rather than joining every collection in one query.

### Second Solution: Paginate IDs First, Then Load Data for That Page

Another strategy is:

1. First query fetches a page of task IDs in the desired order plus the total record count.
2. Second query loads the tasks for that set of IDs along with required relationships.
3. Reorder the results to match the ID order from the first page, because `IN (:ids)` does not guarantee order.
4. If large collections are needed, load them in batches or via controlled separate queries.

Repository example:

```java
@Query("""
    select t.id
    from Task t
    where t.project.id = :projectId
    order by t.createdAt desc
    """)
Page<Long> findTaskIds(@Param("projectId") long projectId, Pageable pageable);

@Query("""
    select distinct t
    from Task t
    left join fetch t.assignee
    where t.id in :ids
    """)
List<Task> findTasksWithAssignee(@Param("ids") Collection<Long> ids);
```

The Service can preserve page ordering:

```java
@Transactional(readOnly = true)
public Page<TaskListItem> getTaskPage(long projectId, Pageable pageable) {
    Page<Long> idPage = taskRepository.findTaskIds(projectId, pageable);
    if (idPage.isEmpty()) {
        return new PageImpl<>(List.of(), pageable, idPage.getTotalElements());
    }

    List<Task> loaded = taskRepository.findTasksWithAssignee(idPage.getContent());
    Map<Long, Task> byId = loaded.stream()
            .collect(Collectors.toMap(Task::getId, Function.identity()));

    List<TaskListItem> rows = idPage.getContent().stream()
            .map(byId::get)
            .filter(Objects::nonNull)
            .map(taskMapper::toListItem)
            .toList();

    return new PageImpl<>(rows, pageable, idPage.getTotalElements());
}
```

This is a sketch illustrating the strategy; production code should ensure `pageable` is normalized and preserve the ID page metadata. The detail query only fetches to-one relationships; needed collections should be handled separately via batching or aggregate queries. If data can change between the two queries and a consistent snapshot is required, choose an appropriate isolation level/transaction.

### Third Solution: Use `Slice` When Total Page Count Is Not Needed

If the UI only needs a "Next" button and does not need the total record count, `Slice` can avoid the count query. Spring Data typically fetches one extra row to determine whether a next page exists. This removes one constant query, though it is not itself a solution for N+1.

## 8. Approach 3: Use `@EntityGraph` in Spring Data JPA

`@EntityGraph` declares which relationships should be loaded with a repository query without writing `join fetch` directly in JPQL.

Example:

```java
@EntityGraph(attributePaths = "assignee")
Page<Task> findByProjectIdOrderByCreatedAtDesc(
        long projectId,
        Pageable pageable);
```

An entity graph expresses loading needs at the repository level. It can be applied to a specific method without changing the entity's default fetch strategy.

Advantages:

- Explicitly declares relationships needed for a use case.
- Avoids turning every relationship into `EAGER`.
- Combines cleanly with Spring Data query methods.
- Reduces the risk of the View accessing an unloaded to-one relationship.

Notes:

- An entity graph is a hint about the fetch plan; the provider may implement it via joins or extra queries.
- A graph containing collections still carries row multiplication and pagination risks similar to collection fetch joins.
- Inspect actual SQL and query counts for each specific method rather than assuming `@EntityGraph` always produces a single SQL statement.
- Avoid creating one giant entity graph used across every screen.

## 9. Approach 4: Batch Fetching to Group Lazy Loads

When joining all relationships is impossible or undesirable, Hibernate can group multiple lazy loads into a single query using `IN`.

For example, instead of:

```sql
SELECT * FROM task_comment WHERE task_id = 1;
SELECT * FROM task_comment WHERE task_id = 2;
SELECT * FROM task_comment WHERE task_id = 3;
-- ...
```

Hibernate can load a batch:

```sql
SELECT *
FROM task_comment
WHERE task_id IN (1, 2, 3, ..., 32);
```

You can configure a global batch size:

```yaml
spring:
  jpa:
    properties:
      hibernate.default_batch_fetch_size: 32
```

Or configure it per entity/collection:

```java
@Entity
@BatchSize(size = 32)
public class User {
    // User properties.
}
```

```java
@OneToMany(mappedBy = "task", fetch = FetchType.LAZY)
@BatchSize(size = 32)
private List<TaskComment> comments = new ArrayList<>();
```

For entity proxies, placing `@BatchSize` on the entity allows Hibernate to load multiple proxies of that type together. For collections, placing the annotation on the collection field groups loading collections across multiple owners. This annotation comes from Hibernate (`org.hibernate.annotations.BatchSize`), not standard JPA.

Batch fetching typically reduces query count from nearly `1 + N` to roughly `1 + ceil(N / B)`, where `B` is the batch size, depending on relationship type, number of IDs to load, persistence context state, and database limits. It reduces round trips rather than turning N+1 into a single query.

Choose batch size through measurement. Too small a batch still causes many round trips; too large a batch produces long `IN` clauses, uses more memory, or exceeds database parameter limits. Batch fetching is useful when you want to keep lazy loading while knowing a group of entities/collections is typically accessed together.

## 10. Approach 5: Subselect Fetching for Collections

Hibernate provides a `SUBSELECT` strategy for collections. When one collection of an entity in a group is loaded, Hibernate can use a subquery to load the corresponding collections for all parent entities queried in the persistence context.

Example:

```java
@OneToMany(mappedBy = "task", fetch = FetchType.LAZY)
@Fetch(FetchMode.SUBSELECT)
private List<TaskComment> comments = new ArrayList<>();
```

Instead of one query per task, Hibernate can load comments in one query filtered by a condition based on the preceding parent query.

Subselect fetching can be useful when a page loads a relatively well-defined set of parent entities and most of their corresponding collections are accessed. However:

- It is a Hibernate-specific feature.
- It may load more collections than actually needed.
- The set of parent entities in the persistence context affects what data is loaded.
- It does not replace projections if the screen only needs counts or a few fields of the collection.
- Actual SQL must be measured to confirm the benefit.

## 11. Avoid Changing `LAZY` to `EAGER` to Fix N+1

A problematic quick fix is changing every relationship from `LAZY` to `EAGER`. This may reduce N+1 in the current query, but it forces every use case to load relationships even when unnecessary.

Consequences can include:

- Loading larger datasets for screens needing only a few fields.
- One entity pulling in many relationships, making the data graph hard to control.
- The ORM issuing extra queries or complex joins to satisfy the eager graph.
- Slowing down other queries even when they do not display that relationship.
- Increasing the risk of cycles when serializing entities to JSON.

In JPA, `@ManyToOne` and `@OneToOne` default to `EAGER`, whereas `@OneToMany` and `@ManyToMany` default to `LAZY`. In performance-sensitive applications, it is usually better to declare conservative default fetch modes and select per-use-case fetch plans via projections, fetch joins, or entity graphs.

`EAGER` does not mean "one join query." It only specifies that the relationship must be initialized when the entity is loaded; the provider may use different execution strategies. Always inspect the actual SQL.

## 12. Set Transaction Boundaries and Avoid Lazy Loading in the View

In Spring Boot web applications, Open Session in View (OSIV) can keep the persistence context open throughout request processing and View rendering. As a result, templates can access lazy relationships after the Service finishes its transaction. While convenient early in development, this easily hides N+1: every time a template reads a relationship, SQL can fire during rendering.

A cleaner organization loads and transforms data in the Service, then hands a complete DTO/ViewModel to the Controller:

```java
@Transactional(readOnly = true)
public List<TaskListItem> getTaskList(long projectId) {
    return taskRepository.findTaskListItems(projectId);
}
```

With this approach, the View only reads available fields and does not need access to the persistence context. OSIV can be disabled in Spring Boot:

```yaml
spring:
  jpa:
    open-in-view: false
```

When disabling OSIV, ensure the Service loads all required data and builds DTOs before the transaction ends. If the View accesses an unloaded lazy relationship, the application may throw `LazyInitializationException`. That is a signal that the fetch plan or data boundary is unclear—not a reason to switch entities to `EAGER`.

`@Transactional(readOnly = true)` expresses a read use case and may allow provider-level optimizations depending on configuration. It does not automatically prevent N+1 or replace well-designed queries.

## 13. Multiple Relationships Can Create a Cartesian Product

Reducing the number of SQL statements does not mean joining as much as possible. Suppose a page needs both comments and attachments for each task. Joining two collections in the same query can produce a row count equal to the product of the two collection sizes.

For example, a task with 10 comments and 4 attachments can generate 40 join rows for that task alone. Across many tasks, intermediate data grows rapidly even with only a few dozen root entities.

Remedies:

- Use DTO projections for the primary display fields.
- Fetch collection counts via aggregate queries rather than loading every element.
- Load each collection in a separate query scoped to the page's ID set rather than querying per task.
- Use batch fetching when collections genuinely need to be initialized.
- Split screens: load detailed comments/attachments only when the user opens that section.

For instance, the list can show `commentCount` using one query grouped by `task_id`, then merge results by ID. That remains one constant additional query per page, not one query per row.

## 14. Measuring and Detecting N+1

You cannot confirm N+1 is gone merely by reading code. Observe the actual SQL executed when data has sufficient volume and relationships.

### Enabling SQL Logging in Development

With Hibernate, SQL logging can be enabled:

```yaml
logging:
  level:
    org.hibernate.SQL: DEBUG
    org.hibernate.orm.jdbc.bind: TRACE
```

Bind parameter logging is helpful when investigating, but it may contain sensitive data. Enable it carefully only in appropriate environments; do not log full request values or personal information in production logs.

### Using Hibernate Statistics

In test environments, statistics can be enabled:

```yaml
spring:
  jpa:
    properties:
      hibernate.generate_statistics: true
```

Then obtain `SessionFactory` and assert the prepared statement count:

```java
SessionFactory sessionFactory = entityManagerFactory
        .unwrap(SessionFactory.class);
Statistics statistics = sessionFactory.getStatistics();

entityManager.flush();
entityManager.clear();
statistics.clear();

Page<TaskListItem> page = taskQueryService.getPage(projectId, pageable);

long statementCount = statistics.getPrepareStatementCount();
assertThat(statementCount).isLessThanOrEqualTo(2L);
```

This example assumes the test uses an isolated `EntityManagerFactory`, test data was set up before clearing statistics, and the method returning `Page` needs one data query plus one count query. For `Slice` or projections without total page counts, query counts may differ. Do not hardcode a fixed threshold if the repository executes additional legitimate queries not accounted for by the test.

`getPrepareStatementCount()` is a SessionFactory-level statistic and can be affected by queries from other tests running in parallel. Isolate tests, clear statistics at the right moment, and exclude setup queries. A datasource proxy or SQL observation tool can also verify query counts per request.

### Using Sufficiently Large Datasets

A list with only one task will not expose N+1 clearly. Create data with multiple records and distinct relationships—for example, 30–100 tasks with separate assignees and comments. Compare query counts as rows increase from 10 to 50 to 100.

If query count grows nearly linearly with row count, inspect loops, templates, mappers, and lazy relationships. If query count is stable yet latency remains high, inspect execution plans, indexes, returned data volume, locks, or dependent service latency.

## 15. Evaluating Performance Beyond Query Count

Reducing N+1 is important, yet a single massive join query can still be slower than a few well-tuned small queries. When comparing approaches, inspect:

- **Query count:** number of SQL statements issued per request.
- **Total database time:** total time the database spends executing the queries.
- **Rows returned:** intermediate and final row counts.
- **Bytes transferred:** data volume sent between database and application.
- **Execution plan:** indexes, join order, and scans chosen by the database.
- **Application mapping time:** time for ORM entity hydration, DTO creation, and template rendering.
- **Latency percentiles:** p50, p95, p99 under representative load.
- **Memory:** number of entities and collections held in the persistence context.

A query with many joins and many columns may reduce round trips while increasing read and hydration overhead. Conversely, many small queries can be dominated by network latency. Choose based on measurements with realistic data and load.

## 16. Indexes and Appropriately Filtered Queries

After reducing N+1, the primary query itself can become the bottleneck. Inspect the screen's filter predicates and sort order.

Example:

```sql
SELECT id, title, status, created_at
FROM task
WHERE project_id = ?
ORDER BY created_at DESC
LIMIT ? OFFSET ?;
```

An appropriate index might start with `project_id` followed by `created_at`, depending on the DBMS and query predicates:

```sql
CREATE INDEX idx_task_project_created
ON task (project_id, created_at DESC);
```

This is only an example, not a universal default index for every system. Use `EXPLAIN` or `EXPLAIN ANALYZE` on a real database to verify index usage, sort cost, and estimated vs. actual rows. Indexes speed up reads for certain patterns but slow down writes and consume storage; add them only with evidence.

## 17. Caching Can Help, but Does Not Replace a Fetch Plan

Hibernate's first-level cache within the persistence context avoids reloading the same entity within a session. A second-level cache or application cache can reduce repeated queries across requests when data fits.

However, caching is not the primary solution for N+1:

- Cache misses can still trigger a burst of queries.
- Caching can mask poor query shapes in low-load environments.
- Invalidation and data consistency strategies are required.
- Collection relationships and frequently changing data may not suit broad caching.
- A query cache does not by itself ensure lazy relationships are loaded efficiently.

First define the data required by the screen and choose an appropriate query/fetch plan. Only then evaluate caching for read-heavy, infrequently changing data with clear expiration policies.

## 18. Patterns to Avoid

| Pattern | Why It Causes Problems | Improvement |
|---|---|---|
| Controller passes entities directly to template | View can trigger lazy loading and N+1 | Return a prepared ViewModel/DTO |
| Looping over entities and calling repository inside each iteration | Issues an extra query per row | Use projection, fetch plan, or batch query |
| Changing every relationship to `EAGER` | Overfetches data across all use cases | Keep conservative defaults; choose per screen |
| Fetch joining multiple collections | Multiplies rows and bloats intermediate data | Split queries, use projections, or batch fetch |
| Fetching a collection with `Pageable` | Paginates on join rows or paginates in memory | Use projections or paginate IDs first |
| Disabling OSIV without preparing DTOs | View throws `LazyInitializationException` | Load and map data inside the Service transaction |
| Testing queries only on a single-row list | Fails to detect query growth with N | Test with datasets having multiple entities and relationships |
| Adding cache to hide repeated queries | Cache misses stay slow and consistency gets hard | Fix query shape first; cache after measuring |

## 19. Workflow for Fixing a Screen Showing N+1 Symptoms

When a list page or API slows down as record count grows, follow this sequence:

1. Identify the specific request and the dataset the screen must display.
2. Enable SQL logging or datasource instrumentation in a test environment.
3. Seed a sufficiently large dataset, then measure query count and processing time.
4. Look for repeated per-ID queries in the logs; trace back to the Service, mapper, template, or serializer triggering them.
5. Determine which relationships the screen truly needs and which fields can be dropped.
6. Prefer DTO projections for read lists; use fetch join or `@EntityGraph` for appropriate relationships.
7. For collections, consider batch fetching, aggregate queries, or paginating IDs before loading details.
8. Check for row multiplication, count queries, and result ordering after `IN` clauses.
9. Re-measure query count, total database time, row count, and p95 with equivalent data.
10. Add an integration test guarding the query count limit of the use case.

N+1 is an issue of how data is loaded across the ORM boundary, typically surfacing when a View or mapper accesses lazy relationships row by row. The sustainable fix is having the Service fetch data tailored to the screen's needs, preferring projections for read lists, using fetch joins or entity graphs selectively, and applying batch fetching when lazy loading must remain. For collections and pagination, control join row counts and how the database applies limits. Finally, measure SQL and test with large enough datasets to verify query count does not grow unexpectedly with record count.
