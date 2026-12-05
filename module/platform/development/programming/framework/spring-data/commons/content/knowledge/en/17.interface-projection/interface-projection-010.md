# Verifying what data is actually loaded at the store

An interface with only two getters does not prove the database returns only two fields. Nor does a small JSON response prove the application did not load an entire entity, large document, or related associations before building that response.

In Spring Data Commons, an interface projection provides a contract for viewing a subset of data. Each datastore module decides how to fetch data and construct projection objects. To verify efficiency, you must inspect the executed queries, returned payloads, mapping behavior, and any additional queries triggered throughout the full lifecycle of using the projection.

This lesson shows how to design verification for projections. Configuration snippets and code examples are intended for application in your project, not reports of measurements already run.

After this lesson, you will be able to:

- Separate the data visible to the application from the data the store actually retrieves and returns.
- Inspect the select list or field projection instead of guessing from getters.
- Compare closed projections, open projections, and nested projections using execution evidence.
- Recognize the effects of caching, lazy loading, serialization, and alias mapping.
- Build a repeatable verification process for the module and driver in use.

## 1. "Loaded" has multiple layers of meaning

Before concluding whether a projection is optimal, specify which layer you are talking about.

| Observation layer | Question to answer | Appropriate evidence |
|---|---|---|
| Java contract | Which getters does the projection allow calling? | Interface, repository return type |
| Command sent to store | Which columns, fields, or associations does the query request? | SQL, command, query options |
| Data returned by store | Which values travel from server to driver? | Result metadata, command projection, driver inspection if needed |
| Application mapping | Does infrastructure instantiate tuples, entities, documents, or proxies? | Mapping, provider statistics, inspecting objects in context |
| Result usage | Does reading getters or serializing trigger extra loads? | Queries and observational signals per phase |
| Physical store work | How many pages, documents, or index entries does the store read? | Execution plans and store-level metrics |

For example, SQL selecting only `id` and `display_name` proves a small select list. It does not prove the storage engine read only two values from disk: a row-oriented store may still read pages containing whole rows.

Conversely, a storage engine reading a wide page does not mean every column on that page was sent over the wire to the application. Reducing returned payload and reducing physical I/O are related goals that require separate evidence.

Never substitute one measurement for all other layers. Few queries do not prove few columns; small JSON does not prove little data was loaded.

## 2. State expectations before observing

Suppose a system has customers with the following properties:

| Property | Role in example |
|---|---|
| `id` | Identifier |
| `tenantId` | Filter scope |
| `displayName` | Name to display |
| `email` | Data not needed on this list |
| `profileText` | Content that may be large |
| `address` | Association or nested structure, depending on store |

The list screen needs only `id` and `displayName`. A clear verification expectation is:

```text
Only customers of the selected tenant
+ deterministic result order
+ content query requests only the required fields per mapping
+ profileText is not loaded just to build the projection
+ no unexpected association queries occur during reading/serialization
```

This is an expectation to compare against reality, not an automatic guarantee provided by Commons.

### 2.1. Test data should expose over-fetching

A small, purposeful test dataset can include:

- Customers with a long, easily recognizable `profileText` value.
- Multiple customers so query counts scaling with result count become visible.
- Customers without an address and customers with a full address.
- Nullable optional fields, and for document stores, omitted fields if the mapping allows it.
- Two tenants with distinct data to verify filtering.

If all unneeded fields are null or tiny, memory or response-size measurements easily mask problems. Even so, you do not need a massive dataset merely to check whether a select list includes an extra column.

### 2.2. Record the environment alongside results

Results must be tied to the Spring Data module, version, provider/driver, query type, mapping, fetch plan, cache settings, and test data.

The exact same interface can be handled differently across JPA, MongoDB, or a custom repository. Do not extrapolate one module's conclusion to every datastore simply because both use `Repository` and interface projections.

## 3. Start with a simple closed projection

### 3.1. Interface containing only required accessors

Example in Spring Data JPA, assuming `Customer` is a mapped entity:

```java
public interface CustomerSummary {
    Long getId();
    String getDisplayName();
}
```

Repository using a dedicated derived query:

```java
import java.util.List;
import org.springframework.data.repository.Repository;

public interface CustomerRepository
        extends Repository<Customer, Long> {

    List<CustomerSummary> findFirst50ByTenantIdOrderByIdAsc(
        String tenantId
    );
}
```

`CustomerSummary` is a closed projection when its accessors correspond to domain properties and there are no open expressions requiring arbitrary access to the target.

In a module capable of optimizing this case, the infrastructure can use projection metadata to reduce selected data. Only the generated query confirms that this actually happened.

A separate method name also distinguishes the projection query from base CRUD methods. Do not assume redeclaring a CRUD method with the intent to "return a projection" will make every module turn it into a projection query; respect the module's base-method signatures and mechanics.

### 3.2. Check the SQL, not just the return type

An expected SQL statement might look like:

```sql
SELECT c.id, c.display_name
FROM customer c
WHERE c.tenant_id = ?
ORDER BY c.id ASC
LIMIT ?;
```

This is illustrative SQL; aliases, column names, and limit syntax depend on mapping and dialect.

When inspecting, note:

- Does the select list contain `profile_text`, `email`, or unexpected columns?
- Is there a join to the address table or other tables?
- Are there extra content queries, count queries, or association queries?
- Does the observed SQL genuinely correspond to the repository call under test?

Columns used in `WHERE` or `ORDER BY` do not have to be returned as result columns. Therefore, seeing `tenant_id` in the SQL is not enough to say it was loaded into the projection; check whether it is in the select list or solely in the filter predicate.

Some queries need to select extra fields for identity, sorting, or continuation mechanisms. If extra fields appear, determine the reason and module support rather than blindly counting getters vs. columns and marking it wrong.

### 3.3. Having the right getters does not guarantee the right values

In addition to field count, verify values:

```java
List<CustomerSummary> summaries = repository
    .findFirst50ByTenantIdOrderByIdAsc(tenantId);

for (CustomerSummary summary : summaries) {
    Long id = summary.getId();
    String name = summary.getDisplayName();
    consume(id, name);
}
```

`consume` represents your application's check or processing step. Actually invoke the getters within the observation window, because a proxy can defer part of its behavior until accessor invocation.

If a getter returns null even though the source data has a value, the issue may be an alias, property name, or type-mapping mismatch. Null does not prove the store skipped reading that column. Conversely, getting valid getter values does not prove there are no extra columns in the query.

## 4. Observing JPA phase by phase

### 4.1. Enable provider-appropriate tooling

Example for Hibernate supporting the categories and properties below:

```yaml
spring:
  jpa:
    properties:
      hibernate:
        format_sql: true
        generate_statistics: true

logging:
  level:
    org.hibernate.SQL: DEBUG
    org.hibernate.orm.jdbc.bind: TRACE
```

This configuration is a provider-specific example. If your project uses another provider or version, use the corresponding categories. There is no single logger provided by Spring Data Commons to prove every store type loads only a projection's getters.

SQL lets you inspect the select list; bind logging helps correlate parameters with queries. Bind values do not show the full returned data and do not need to be logged if you are only checking column lists.

Know whether a log source represents SQL generated by the provider, SQL passing through the datasource, or server-side metrics. Each source reflects a different segment of the pipeline; overlapping loggers can print the same statement multiple times.

### 4.2. Separate querying from reading and serialization

A verification run should be divided into phases:

```text
Phase A: invoke repository
Phase B: read the getters used by business logic
Phase C: construct DTO or serialize along the application's real path
Phase D: reconcile queries, entity loads, and observed data
```

If Phase A has one query while Phase B triggers 20 additional address queries, concluding "the projection runs only one query" is incomplete in scope.

If serialization runs only after the transaction ends, lazy-loading exceptions may occur instead of extra queries. If the web layer keeps the persistence context open longer, serialization may load additional data. Both are behaviors to record, not reasons to skip the serialization phase.

### 4.3. Hibernate statistics as supporting evidence

Example observing statistics in a controlled test environment:

```java
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;

SessionFactory sessionFactory = entityManagerFactory
    .unwrap(SessionFactory.class);

Statistics statistics = sessionFactory.getStatistics();
statistics.setStatisticsEnabled(true);
statistics.clear();

List<CustomerSummary> summaries = repository
    .findFirst50ByTenantIdOrderByIdAsc(tenantId);

long statementsAfterQuery = statistics.getPrepareStatementCount();
long entitiesAfterQuery = statistics.getEntityLoadCount();

for (CustomerSummary summary : summaries) {
    consume(summary.getId(), summary.getDisplayName());
}

long statementsAfterGetters = statistics.getPrepareStatementCount();
long entitiesAfterGetters = statistics.getEntityLoadCount();
```

This snippet assumes `entityManagerFactory`, `repository`, `tenantId`, and `consume` exist in the verification context. Numbers must be read alongside SQL and getter values, never in isolation to infer full behavior.

Notes on interpretation:

- Statistics are usually scoped to the `SessionFactory`, so concurrent activity can skew counts.
- Prepared statement count is not network bytes or physical pages read.
- `entityLoadCount` of 0 does not prove no data was returned; scalar/tuple queries still return results.
- Low entity load counts do not prove the query omitted wide columns.
- Other providers have different tools and metrics; this is not a generic Commons statistics API.

### 4.4. Control caching and fixture setup

A test run right after loading full entities may reuse data in the persistence context or caches. In that case, "seeing no queries" does not prove the projection produced an optimal query.

A clean procedure is:

1. Prepare and persist test fixtures before the measurement phase.
2. Complete or flush any necessary changes per the test design.
3. Use a fresh persistence context or clear the context at an appropriate boundary.
4. Establish the state of second-level cache and query cache if enabled.
5. Start capturing queries and reset observation counters.
6. Execute strictly one read path and consume the results.

Calling `clear()` on a persistence context does not clear second-level caches, nor does it make database buffer caches cold. When benchmarking performance, report cache state separately; when verifying select lists, simply ensure you capture the exact query under test.

Do not let fixture-insert SQL, migrations, or background queries leak into the projection's query count.

## 5. Variants requiring separate verification

### 5.1. Default methods based on declared accessors

```java
public interface CustomerSummary {
    Long getId();
    String getDisplayName();

    default String getNormalizedName() {
        String name = getDisplayName();
        return name == null ? "" : name.strip();
    }
}
```

This default method computes solely from already-declared accessors. In mechanisms supporting closed projections, it does not itself request `email` or `profileText` from the target.

Still, verify the actual query and serialization path. Adding another getter in the future can alter the data contract used by the infrastructure.

### 5.2. Open projections using expressions

```java
import org.springframework.beans.factory.annotation.Value;

public interface CustomerLabel {
    Long getId();

    @Value("#{target.displayName + ' <' + target.email + '>'}")
    String getLabel();
}
```

Here, `getLabel()` needs data from `target` via an expression. The infrastructure cannot infer all data needs purely from getter names as with simple closed projections.

Do not expect the same field-reduction capability merely because the interface still has few methods. The module may need a fuller target; expressions calling other beans can also perform extra work when getters are invoked.

Observe both the initial query and when `getLabel()` is read. A correctly formed label only proves the expression had enough data; it does not prove minimal data was loaded.

### 5.3. Nested projections and joins

```java
public interface CustomerWithAddress {
    Long getId();
    String getDisplayName();
    AddressView getAddress();

    interface AddressView {
        String getCity();
    }
}
```

Readers might expect only three customer columns and one city column. In JPA, a nested property can trigger joins and materialize more of the associated data than expected. In other access paths, the getter can trigger a separate association load.

Therefore, check:

- Which joins appear in the SQL?
- Which columns appear in the select list for joined tables?
- Does reading `getAddress().getCity()` issue a new query?
- How are null associations represented?
- If expanded to a collection, how do query counts or result row counts scale?

Never assume a nested projection equals a query selecting strictly leaf fields in every store. Association mapping in JPA and embedded documents in MongoDB operate under different mechanics.

### 5.4. Fetch plans and explicitly declared queries

Entity graphs, eager associations, fetch joins, native queries, or custom repositories can change what data is fetched. A projection applied at the end does not erase data-loading instructions imposed earlier by the query or code.

If a custom repository loads entities and then calls a projection factory, the proxy's getter count only limits the visible interface; entity loading already happened. Similarly, loading a full `List<Customer>` and mapping to a DTO does not prove the initial query narrowed columns.

## 6. Verifying field projection in MongoDB

### 6.1. Separate interface projections from server-side field projections

An interface can be backed by a full document or by a server-projected result. Both can yield identical getter values while transferring and mapping very different amounts of data.

Standalone MongoDB mapping example, assuming `CustomerDocument` has a `String` ID:

```java
public interface CustomerDocumentSummary {
    String getId();
    String getDisplayName();
}
```

A query explicitly declaring fields:

```java
import java.util.List;
import org.springframework.data.mongodb.repository.MongoRepository;
import org.springframework.data.mongodb.repository.Query;

public interface CustomerDocumentRepository
        extends MongoRepository<CustomerDocument, String> {

    @Query(
        value = "{ 'tenantId': ?0 }",
        fields = "{ '_id': 1, 'displayName': 1 }"
    )
    List<CustomerDocumentSummary> findSummaries(String tenantId);
}
```

This snippet focuses on illustrating returned fields, not a complete API designed for large datasets. Limits, sorting, and multi-result pagination must be added according to real needs.

In the example, `_id` is explicitly specified and mapping translates it to the `id` property. If the domain renames fields via mapping annotations, the server command may use different field names from the Java accessor names.

### 6.2. Inspect the actual command

You can use appropriate module logging or MongoDB driver command monitoring to verify:

```text
filter:     tenantId equals the test value
projection: _id and displayName are selected
sort:       if the query requests ordering
limit:      if the query specifies a limit
```

Do not look solely at the query filter: what determines returned fields sits in the projection or corresponding aggregation stages.

If using aggregation, inspect the full pipeline. A `$project` at the end can shrink the returned payload, yet earlier stages may still read, join, or process large amounts of data. Check stages like `$lookup` and their placement when evaluating total work.

When you do not specify `fields` explicitly and rely on the module's ability to infer a projection, inspecting the command is even more critical to tell whether the module trimmed fields on the server or merely wrapped a full document in a proxy.

### 6.3. Distinguish returned fields from read documents

A server-side projection can reduce returned BSON payload and decoding overhead. It does not guarantee the storage engine avoided reading full documents internally.

To evaluate MongoDB's work, examine the execution plan and stats for the equivalent query, including:

- Documents returned.
- Documents examined.
- Index keys examined.
- Whether non-index document fetches (`FETCH`) are required.
- Whether an index covers the filter, sort, and returned fields in that specific case.

When constructing a query for plan explanation, match filter, projection, sort, and limit identically. A query with the same filter but missing the projection does not substitute for the verification you are running.

`explain` illuminates the plan and work; driver commands from the repository call confirm what query was actually sent. Use both together.

### 6.4. Driver batches are not N+1 by themselves

Reading a cursor can involve an initial command and subsequent batch fetches such as `getMore`. Do not count each batch as an N+1 association query.

Conversely, if reading each item fires another query to fetch a referenced object, separate those queries from batch fetches of the same cursor.

Identifying command types and their purpose matters far more than simply counting log lines.

## 7. Explicitly declared queries, aliases, and reactive modules

### 7.1. Queries with explicit select lists still require mapping checks

With JPQL or native SQL, align three things:

```text
Selected expression
    → output alias / result metadata
    → projection accessor
```

For instance, a `getDisplayName()` accessor must map properly to the property or alias used by the module. A `display_name` column returned by the database does not guarantee every driver and query path maps it to the same Java alias.

If a getter returns null or the wrong type, check alias names, case rules, type conversions, and actual data. Do not conclude the error proves the projection excluded the column from the query.

At the same time, a `SELECT *` query can still be mapped to an interface with few getters. A small interface does not make an explicitly wide select list narrow itself automatically.

### 7.2. Do not treat entities as a hidden middle step and ignore the cost

Compare two paths:

```text
Path A:
store selects only required values
  → narrow tuple/document
  → interface projection

Path B:
store returns full entity/document
  → application builds projection or DTO
```

Both can produce the exact same response. When the goal is reducing load at the store, identify which path is actually running.

A manually invoked projection factory can be useful for building an in-application view. It does not prove query pushdown occurred. Similarly, serialization annotations only control output formatting at the serializer; they do not alter the preceding query.

### 7.3. Reactive repositories must be consumed within the observation window

With reactive modules, merely creating a publisher does not mean the query has executed. If you call the repository and stop capturing logs before subscribing, you might mistakenly conclude the query needed no data.

A verification run needs to:

1. Prepare the environment and begin capturing.
2. Create and subscribe to the publisher using the appropriate mechanism.
3. Consume the values and getters being verified.
4. Wait for completion or error within the test scope.
5. Only then aggregate commands, mappings, and triggered queries.

Do not insert `block()` into production paths just for convenient logging. Verification harnesses can own the subscription, while application code preserves its reactive execution model.

If a subscriber cancels early after a few items, metrics reflect only what executed plus buffering/prefetch behavior. Never use an early-cancelled run to claim the full source always loads the same amount of data.

## 8. Build a verification matrix instead of testing a single case

A useful matrix can start like this:

| Case | What to observe | Conclusion allowed only after evidence |
|---|---|---|
| Closed projection with scalar getters | Select list / field projection, getter values | Whether fields are narrowed on this query path |
| Default method using existing accessors | Queries before and after invoking default method | Whether extra data or queries occur |
| Open projection with expression | Required target, queries when reading getter | Whether field optimization matches closed projection |
| Nested projection | Joins, nested columns/documents, extra queries | How broadly associations are loaded |
| Native or explicitly declared query | Select list, aliases, and data types | Whether result mapping is accurate |
| Custom projection factory | Target source prior to proxy creation | Whether projection happens before or after full loading |
| Cold/warm cache per test definition | Actually executed queries and cache hits | Whether evidence is obscured by caching |
| Serialization along application path | Invoked getters and triggered queries | Whether small response pairs with lean retrieval |

You do not need to run every cell for every tiny change. Pick the variants present in the read path being evaluated, and note clearly what remains unverified.

### 8.1. Avoid changing multiple variables at once

To isolate the impact of a projection, keep equivalent:

- Filters and parameters.
- Ordering and limits.
- Source data.
- Fetch plans, indexes, and key settings.
- Cache state matching the chosen scenario.
- Post-query processing work.

If one side reads 50 customers and the other reads 5,000, timing differences do not come solely from projections. If one side serializes full associations while the other reads only IDs, report the difference in consumption path clearly.

### 8.2. Separate count queries and secondary queries

A method returning `Page<Projection>` may need a count query. That is different from over-fetching a large field in the content query, and also different from association N+1 queries.

When reporting query counts, categorize them:

```text
Content query
Count query (if present)
Association-loading queries
Batch-fetching queries or commands
Out-of-scope background activity
```

Do not impose a rigid "must be exactly one query" expectation across every store type, return type, and mapping. Set expectations based on the contract, then verify the exact work you want to prevent from growing unexpectedly.

## 9. From evidence to conclusion

### 9.1. Template for recording a verification run

```text
Repository and method:
Module/provider/driver and version:
Projection type:
Data, filter, sort, limit:
Cache and transaction state:

Repository call phase:
  Content query/command:
  Select list or field projection:
  Secondary queries and reasons:

Getter reading phase:
  Getters invoked:
  Triggered queries:
  Were values/mappings accurate:

Serialization or DTO-building phase:
  Processing path used:
  Triggered queries:

Store plan and work if measured:
Conclusion within observed scope:
What has not been proven:
```

This template separates execution evidence from code-reading assumptions. You do not need to store full returned payloads if the goal is solely verifying fields, query counts, and mapping.

### 9.2. Well-scoped conclusions

An appropriate conclusion might read:

> With the derived query and mapping in use, the content query selects only `id` and display name. Reading the two getters and serializing along the tested path triggered no association queries. No metrics were collected to draw conclusions about physical storage-engine I/O.

Another conclusion might read:

> The interface returns the two expected values, yet the actual query still selects the large `profile` column. In this read path, the projection currently only narrows the application interface; switching the query path or using a module-supported mechanism is required to reduce data returned by the store.

These are phrasing examples, not measured outputs from the snippets in this lesson.

Avoid claiming "projections never load entities anywhere" from a single closed-projection case. Open projections, nested projections, custom queries, and custom repositories can behave differently.

### 9.3. Distinguish accurate data from faster execution

A query selecting fewer fields can reduce payload and mapping overhead. Total runtime can still be dominated by filtering, sorting, joins, networking, or other work.

Conversely, a query running faster in one test run does not prove fewer fields were selected. Caching or a different query plan can explain that difference.

If performance is the goal, measure latency, byte/payload size where observable, memory, entity loads, and store work separately. Keep field-selection evidence to explain the cause rather than reporting a single timing figure.

## 10. Diagnosing misleading signals

| Signal | What cannot be concluded yet | Where to check |
|---|---|---|
| JSON lacks `profileText` | Store did not load `profile` | Select list / field projection and secondary queries |
| Getter returns null | Column was omitted from query | Aliases, mapping, data types, source values |
| No new SQL appeared | Projection required no query | Caching, subscription, logger scope, and context |
| Only one SQL statement ran | Query fetched little data | Column count, row count, joins, and result width |
| Zero entity loads | No data was loaded | Tuple/scalar/document counts and returned results |
| Multiple commands ran | Definitely N+1 | Distinguish secondary queries, count queries, and cursor batches |
| Interface has only nested `city` | Store fetched only the `city` field | Joins or projection of nested structures |
| Query contains `tenant_id` | `tenant_id` was returned | Distinguish `SELECT` from `WHERE`/`ORDER BY` |
| Query is fast on small fixture | Projection is optimal at real scale | Execution plans, large data, and mapping cost |
| No query seen when creating `Flux` | Store access not needed | Subscription and completion timing |

Projections help shape data. They do not replace scope filters, authorization, or data-access policies at the repository path. When tuning a query to fetch fewer fields, preserve all required business conditions.

## 11. Maintaining verification as code changes

Once you understand a query path, you can add targeted regression checks in the project. Worth guarding:

- Getters return right values for representative data.
- Content queries do not select large out-of-contract columns on verified paths.
- Reading or serialization does not trigger unexpected growth in association queries.
- Aliases and type conversions continue working on explicitly declared queries.
- Nested projections and null fields follow the chosen contract.

Avoid brittle literal comparisons of full provider-generated SQL with generated aliases just to guard two columns. Aliases, whitespace, or limit syntax can change without altering behavior. Checks should focus on what matters for the read path, using capture/inspection tools suited to your store.

Changes that require re-checking evidence include adding getters, adding `@Value`, adding nested projections, editing fetch plans, changing query types, or upgrading modules/providers. These changes can alter the query path, not merely the Java interface.

## 12. Practice exercises

### Exercise 1: Two getters, wide SQL

`CustomerSummary` has only `id` and name. The SQL selects `email` and the large `profile` too, while JSON shows only two fields. What has been proven?

**Solution hint:** The response is narrowed and getters may be right, but the query has not reduced columns as expected. Check whether the projection was created from a full entity, an open projection, or a custom query/path.

### Exercise 2: One query before reading getters

A test counts one query right after the repository call. When the serializer runs, each customer triggers an extra address query. What was missing from the initial report?

**Solution hint:** The observation scope omitted projection consumption. Capture queries during getter and serialization phases, then inspect nested projections, lazy associations, or related expressions.

### Exercise 3: MongoDB returns only two fields

The command has projection `_id` and `displayName`. Can we conclude the storage engine did not read full documents?

**Solution hint:** Not yet. The command confirms which fields were requested back. Physical work requires checking the execution plan and stats, especially whether non-index document fetches occurred.

### Exercise 4: Null getter in a native query

The database has a display name, yet the projection returns null. Someone claims that proves the column was not fetched. What should be checked?

**Solution hint:** Check the select list first, then aliases, naming/casing rules, data types, and how the module maps accessors. Null caused by mapping is not equivalent to the database omitting the column.

### Exercise 5: Cache hides the query

Before measuring the projection, the test just loaded all customers in the same persistence context. No new SQL appears. Can we conclude the projection triggers no data loading?

**Solution hint:** No. Data may already be cached in context. Separate fixtures, configure context/cache under an explicit scenario, and observe a clean execution before drawing conclusions about generated queries.

## 13. Key takeaways

- An interface with few getters is a data-view contract, not proof the store returns few fields.
- Verify across layers: query, returned data, mapping, getter/serialization usage, and physical store work.
- Closed projections create optimization opportunities in supporting modules; actual queries confirm whether that opportunity was used.
- Open projections, nested projections, fetch plans, and custom repositories require separate verification.
- Caching, count queries, cursor batches, and background activity can distort metrics if not categorized.
- Fewer queried columns, smaller payloads, fewer entity loads, and lower physical I/O are distinct conclusions.
- Tie conclusions to the tested module, version, mapping, and consumption path; do not generalize one result across all stores.
