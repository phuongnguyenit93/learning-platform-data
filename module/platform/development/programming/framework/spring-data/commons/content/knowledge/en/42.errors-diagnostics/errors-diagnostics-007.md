# Return type, special parameter, or keyword unsupported by the store

## 1. A shared abstraction is not a uniform support guarantee

In the **Errors and diagnostics** chapter of the **SPRING_DATA_COMMONS** module, a common mistake is seeing a return type, parameter, or keyword in Commons documentation and using it across every repository.

Spring Data Commons provides shared concepts: `Repository`, CRUD, query derivation, pagination, sorting, and projections. However, each store module must provide its corresponding execution path. Even when a database has a capability, it does not mean the Spring Data module can express that capability via every query method form.

Distinguish three levels:

~~~text
Commons recognizes the abstraction or syntax
    -> the store module supports that execution path
    -> the engine, dialect, schema, and data meet the requirements
~~~

A method can be valid at the parser level yet rejected by the module. A query constructed cleanly by the module can still be rejected by the database at runtime.

The Commons return types list requires checking each store's capabilities. The keywords list carries similar limits. [Commons query return types](https://docs.spring.io/spring-data/commons/reference/repositories/query-return-types-reference.html), [Commons query keywords](https://docs.spring.io/spring-data/commons/reference/repositories/query-keywords-reference.html).

## 2. Identify the right error category before fixing

| Category | Examples | What to determine |
| --- | --- | --- |
| Return type | `Page`, `Mono`, `Stream`, projection, nested wrappers | Does the module support this result shape? |
| Special parameter | `Pageable`, `Sort`, `Limit`, `ScrollPosition` | Are parameters recognized properly and is the combination valid? |
| Keyword | `Regex`, `Near`, `Containing`, `IgnoreCase` | Can the store translate the keyword for that property? |
| Binding | Missing `Between` bound, wrong type for `In` | Are enough bindable parameters of the right types provided? |
| Property path | Wrong field name, nonexistent nested path | Did the parser identify the right property? |
| Mapping | DTO missing constructor or mismatched alias | Did the query run while failing to build result objects? |
| Engine/schema | Missing function, operator, or index | Did the module send a valid query to the right backend? |

Categories can be related without being identical. For example:

- `findByFullNameRegx` may be a property name error caused by misspelling the keyword.
- `findByFullNameRegex` may be understood by the parser while the store provides no execution path for it.
- Native SQL regex may run on one database and not on another.
- `Optional<T>` returning multiple results is a cardinality error, not an unsupported return type by itself.

Do not fix everything by switching methods to return `List`. That can drop an important contract such as uniqueness, total element count, or reactivity.

## 3. Trace the failing stage

A simplified processing path:

~~~mermaid
flowchart TD
    A["Which module manages the repository?"] --> B["Analyze method and metadata"]
    B --> C["Check return type and parameters"]
    C --> D["Derive or load declared query"]
    D --> E["Module builds store query"]
    E --> F["Driver and engine execute"]
    F --> G["Map/project results"]
    G --> H["Caller receives data, completion, or error"]
~~~

The exact order may vary across modules and versions. The diagram helps locate what evidence to look for, rather than dictating a strict sequence of internal classes.

### 3.1. Startup failures are not always database connectivity issues

A repository with an invalid method can prevent the application context from starting. The outermost exception may be a bean creation or dependency error; find the repository method and meaningful cause inside.

Illustrative chain:

~~~text
Could not create service bean
    -> Could not create repository bean
       -> Could not create query for a method
          -> Keyword, return type, or parameter combination rejected
~~~

Exact messages vary across versions. Do not rely on a single message phrasing from one Spring Data release to classify every error.

### 3.2. Errors that surface only on invocation or result consumption

Some errors are deferred until the first call, query execution, or result materialization.

With `Mono`/`Flux`/`Flow`, subscribe or collect and observe completion/error. Merely obtaining a publisher from a method does not prove the query succeeded.

If startup passes and only projection-reading code fails, inspect the mapping path too; do not blindly revert to editing keywords when the query itself was already accepted.

## 4. Sample domain for JPA examples

The JPA section uses Jakarta Persistence in an application with appropriate repository/entity scanning. Public types are understood to live in separate Java files when implemented.

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "app_customer")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "full_name", nullable = false)
    private String fullName;

    @Column(nullable = false)
    private String status;

    protected Customer() {
    }

    public Customer(String fullName, String status) {
        this.fullName = fullName;
        this.status = status;
    }

    public Long getId() {
        return id;
    }

    public String getFullName() {
        return fullName;
    }

    public String getStatus() {
        return status;
    }
}
~~~

In this model:

- The Java property is `fullName`.
- The physical column is `full_name`.
- Derived queries use the domain's property paths, not column names as substitute property names.
- JPQL queries and native SQL use two different naming systems.

The fixed examples below tie to the specified module and query style; they are not interfaces you can copy verbatim to every store.

## 5. Return types: matching generics is not enough

### 5.1. `Page` requires the corresponding pagination contract

Example missing the required parameter:

~~~java
// Illustrative error method: Page query missing Pageable.
Page<Customer> findByStatus(String status);
~~~

In a corresponding paginated query method, use:

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;

public interface CustomerRepository
        extends JpaRepository<Customer, Long> {

    Page<Customer> findByStatus(String status, Pageable pageable);
}
~~~

`Page` represents both page content and metadata such as total elements. [Page API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Page.html). If the goal is only a chunk of data or knowing whether a next chunk exists, choose another shape **when supported by the module**.

Example JPA options declared with distinct method names:

~~~java
import java.util.List;

import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;

Slice<Customer> findSliceByStatus(
    String status, Pageable pageable
);

List<Customer> findListByStatus(
    String status, Pageable pageable
);
~~~

These are methods added to a repository interface, not standalone compilation units. They express different contracts; do not switch from `Page` to `List` and then return a fake total at the API layer.

Pagination metadata may require extra count work. Exact execution behavior depends on the module and query scenario; do not assert that every `Page` call always issues two queries.

### 5.2. Wrapping a type in `Mono` does not automatically make it supported

Example on Spring Data R2DBC 3.5.0:

~~~java
// Do not assume this shape is accepted by the module.
Mono<Page<CustomerRow>> findByStatus(
    String status, Pageable pageable
);
~~~

In this version, R2DBC query method validation rejects executing `Page`/`Slice` wrapped in a single-value reactive wrapper alongside `Pageable`. That is a module constraint, even though `Mono`, `Page`, and `Pageable` are all real types. [R2dbcQueryMethod 3.5.0](https://github.com/spring-projects/spring-data-relational/blob/3.5.0/spring-data-r2dbc/src/main/java/org/springframework/data/r2dbc/repository/query/R2dbcQueryMethod.java).

A suitable derived query path can return elements via `Flux` and use a separate count if business logic needs a total. Section 9 presents how to organize that.

Switching to `Flux<Page<CustomerRow>>` just to slip past a check also fails to produce a valid pagination contract. Choose a shape supported by the module documentation rather than hunting for a wrapper that happens to pass bootstrap.

### 5.3. A blocking repository does not become reactive by changing the return type

If a JPA repository is managed by JPA infrastructure, changing a method to `Mono<Customer>` or `Flux<Customer>` does not turn the driver, transaction manager, and execution engine into R2DBC.

Choices must be explicit:

- Keep the repository API under the blocking model supported by the module.
- Choose a reactive module and appropriate driver if the application genuinely changes models.
- If adapting at the application boundary, treat it as a scheduling and API contract decision; it does not turn JPA into a reactive store.

Reactive/coroutine repository families are chosen according to the module and corresponding support. [Defining repository interfaces](https://docs.spring.io/spring-data/commons/reference/repositories/definition.html).

### 5.4. `Optional` is a cardinality contract, not "pick one record at random"

For a query expecting at most one result, multiple matching records can raise a result-size error.

For example:

~~~java
Optional<Customer> findByFullName(String fullName);
~~~

If multiple customers share a name, the error does not prove `Optional` is banned by the store. Choose the right contract:

- If names must be unique: check the data and required uniqueness constraints.
- If multiple people can share a name: return a collection per business rules.
- If you need the first element in order: use a limited query with deterministic sorting if supported by the module.

Do not add `First` merely to hide data violating a uniqueness invariant. "Picking the first" changes the meaning of the API.

## 6. Special parameters: not every argument binds to a predicate

`Pageable`, `Sort`, or `Limit` play query-control roles along supported paths. They are not business values matching normal placeholders.

The query infrastructure separates bindable parameters, special parameters, and dynamic projection parameters. When diagnosing binding, rely on how the infrastructure classifies parameters rather than simply counting Java arguments. [Parameter API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/query/Parameter.html).

### 6.1. `Pageable` and `Sort` must not be declared together on the same query method

Example to fix:

~~~java
Page<Customer> findByStatus(
    String status,
    Pageable pageable,
    Sort sort
);
~~~

`Pageable` already carries `Sort`; query method validation also enforces parameter rules accordingly. [QueryMethod 3.5.0](https://github.com/spring-projects/spring-data-commons/blob/3.5.0/src/main/java/org/springframework/data/repository/query/QueryMethod.java).

Combine intent at the call site:

~~~java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

PageRequest request = PageRequest.of(
    0,
    20,
    Sort.by("fullName").ascending()
        .and(Sort.by("id").ascending())
);

Page<Customer> page = repository.findByStatus("ACTIVE", request);
~~~

The secondary `id` sort key keeps ordering deterministic when names match. This is a call snippet inside a class with an injected repository, not a complete program.

### 6.2. `Pageable` and `Limit` can also conflict

Combination example to eliminate:

~~~java
List<Customer> findByStatus(
    String status, Pageable pageable, Limit limit
);
~~~

`Pageable` already conveys a page size limit. Choose one mechanism fitting the goal and module capabilities.

Special parameters cannot be repeated arbitrarily on the same method. Combinations such as `Pageable + Sort` and `Pageable + Limit` are listed as invalid in the Commons guide. [Paging, sorting, and limiting parameters](https://docs.spring.io/spring-data/commons/reference/repositories/query-methods-details.html).

### 6.3. `First`/`Top` with `Limit` differs from `First`/`Top` with `Pageable`

Do not apply a blanket rule "once limited, forbid every other limit."

- Commons notes `First`/`Top` cannot be used with a `Limit` parameter.
- `First`/`Top` can work with `Pageable` under supported semantics: overall cap and page window are two distinct roles to understand properly.
- The actual module still determines execution support.

Example to revise:

~~~java
List<Customer> findTop10ByStatus(
    String status, Limit limit
);
~~~

Choose either a fixed limit in the method name or a `Limit` parameter where supported; do not let both specify the same decision redundantly or conflictingly.

### 6.4. Check the right imports and "unused" values

Make sure `Pageable`/`Sort`/`Limit` come from `org.springframework.data.domain` in these examples. An identically named interface in another package will not be recognized by Spring Data as a special parameter.

Where the API supports it, use values like `Pageable.unpaged()`, `Sort.unsorted()`, or `Limit.unlimited()` to express corresponding intent instead of passing `null`.

Not every custom helper handles unpaged inputs identically: a helper unconditionally reading offset or page size may need to check paged state first. Bugs in such helpers differ from capabilities unsupported by the store.

### 6.5. Missing bindable argument after excluding special parameters

Example with a valid `id` property:

~~~java
// Between requires two bound values; Pageable is not the second bound.
List<Customer> findByIdBetween(
    Long lowerBound, Pageable pageable
);
~~~

A declaration with both bounds looks like:

~~~java
List<Customer> findByIdBetween(
    Long lowerBound,
    Long upperBound,
    Pageable pageable
);
~~~

Similarly, for `In`, check which collection/array types the module accepts. Do not treat a missing or mismatched bind parameter as proof that the entire keyword is banned by the store.

## 7. Keyword recognized by the parser, but untranslatable by the store

### 7.1. `Regex` example in a JPA derived query

Illustrative method:

~~~java
List<Customer> findByFullNameRegex(String pattern);
~~~

The `fullName` property really exists in the model, and `Regex` is in the Commons keyword set. That is still not enough for JPA's query derivation path to build a regex predicate.

In Spring Data JPA 3.5.0, `JpaQueryCreator` only handles predicate types provided by its implementation; unhandled types are reported as unsupported keywords. [JpaQueryCreator 3.5.0](https://github.com/spring-projects/spring-data-jpa/blob/3.5.0/spring-data-jpa/src/main/java/org/springframework/data/jpa/repository/query/JpaQueryCreator.java).

This is a capability limitation of the chosen query path, not evidence that `fullName` was misspelled.

### 7.2. Pick the fix according to search semantics

If the real requirement is case-insensitive substring matching, a JPA query can be:

~~~java
import java.util.List;
import org.springframework.data.domain.Sort;

List<Customer> findByFullNameContainingIgnoreCase(
    String text, Sort sort
);
~~~

JPA provides keywords for prefix, suffix, substring, and case-insensitive matching on compatible properties. Arguments in the `Containing`/`StartingWith`/`EndingWith` family are handled according to JPA query derivation semantics, including `LIKE` wildcard escaping. [JPA query methods](https://docs.spring.io/spring-data/jpa/reference/jpa/query-methods.html).

However, substrings and regex are not equivalent.

Example with names `Lan`, `Lun`, and `L.n`:

| Intent | Input | Conceptual result |
| --- | --- | --- |
| Search for literal substring `L.n` | `L.n` | Only values containing the string `L.n` |
| Regex using dot as a wildcard | `L.n` | Can match `Lan`, `Lun`, and `L.n` |

If the product genuinely requires regex, substituting `Containing` can let the application start while producing wrong behavior.

### 7.3. If PostgreSQL regex is needed, choose an explicit query path

A JPA native query example targeting PostgreSQL:

~~~java
import java.util.List;

import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

@Query(
    value = """
        SELECT id, full_name, status
        FROM app_customer
        WHERE full_name ~ :pattern
        ORDER BY id
        """,
    nativeQuery = true
)
List<Customer> findUsingPostgresRegex(
    @Param("pattern") String pattern
);
~~~

The `~` operator here is PostgreSQL's regex operator, not standard JPQL or an extra JPA keyword enabled somewhere. [PostgreSQL pattern matching](https://www.postgresql.org/docs/current/functions-matching.html).

This fix carries conditions that must be verified:

- The backend is truly PostgreSQL with matching semantics.
- The query selects enough columns to map the entity.
- Parameters are bound rather than concatenating input directly into SQL.
- Pattern and comparison behavior meet the application contract.
- Tests run against the right engine to confirm behavior.

This is a store-dependent choice. Do not toggle `nativeQuery = true` and treat the query as database-independent.

### 7.4. The same keyword can be supported by MongoDB

Example with a separate MongoDB model:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;

@Document("customers")
public record CustomerDocument(
    @Id String id,
    String fullName,
    String status
) {
}
~~~

~~~java
import java.util.List;
import org.springframework.data.mongodb.repository.MongoRepository;

public interface CustomerDocumentRepository
        extends MongoRepository<CustomerDocument, String> {

    List<CustomerDocument> findByFullNameRegex(String pattern);
}
~~~

Spring Data MongoDB documents that `Regex` translates into MongoDB regex criteria. This explains why a method name can be valid in one module and invalid in another. [MongoDB-specific query methods](https://docs.spring.io/spring-data/mongodb/reference/mongodb/repositories/query-methods.html).

Do not switch an interface from `MongoRepository` to `JpaRepository` and assume every method retains the same semantics and executability.

## 8. Keywords also depend on property types and interpretation

Even when a store supports a keyword, you still must check the corresponding property.

| Case | What to check |
| --- | --- |
| `IgnoreCase` on a non-string field | Does the module permit compatible comparison for that property type? |
| `IsEmpty` on a scalar property | Does the keyword require a collection? |
| `Containing` on `String` vs. collection | Is the semantics substring or collection membership? |
| `Near`/`Within` | Do coordinate model, parameter types, index, and spatial operator fit? |
| `In` | Are collection/array types and element conversion valid? |
| `Between` | Are two bounds provided with compatible comparison types? |
| `Distinct` | Is it distinguishing whole entities or specific projected values? |

A property-type error differs from "the module never supports this keyword." For example, a collection keyword does not automatically apply to `String` just because both have an informal notion of "empty."

For spatial queries, you must also determine distance units, coordinate order, and index type per store. Changing only the return type to `GeoResults` does not add spatial query capabilities to a module lacking that execution path.

### 8.1. Distinguish Java properties from storage fields

With the sample JPA entity:

~~~java
List<Customer> findByFullName(String name);
~~~

use property `fullName`. Do not rename the method to `findByFull_name` just because the SQL column is `full_name`.

Conversely, the native SQL in the earlier example must use the actual SQL column name. Queries written in another language must follow that language's naming system and mapping.

If a nested property does not exist or path resolution is ambiguous, diagnose the property path first. A "property not found" error is not reliable proof of an unsupported keyword.

## 9. R2DBC: separate reactive results from building `Page` in a service

Example relational model for R2DBC:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.relational.core.mapping.Column;
import org.springframework.data.relational.core.mapping.Table;

@Table("app_customer")
public record CustomerRow(
    @Id Long id,
    @Column("full_name") String fullName,
    String status
) {
}
~~~

Repository with separate derived methods for data and count:

~~~java
import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.reactive.ReactiveCrudRepository;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public interface ReactiveCustomerRepository
        extends ReactiveCrudRepository<CustomerRow, Long> {

    Flux<CustomerRow> findByStatus(
        String status, Pageable pageable
    );

    Mono<Long> countByStatus(String status);
}
~~~

R2DBC provides examples of derived queries returning `Flux` and taking `Pageable` to forward offset and sort to the database. That differs from asking the repository itself to execute `Mono<Page<T>>`. [R2DBC query methods](https://docs.spring.io/spring-data/relational/reference/r2dbc/query-methods.html).

If the application API genuinely needs `Page`, a service can coordinate both operations:

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageImpl;
import org.springframework.data.domain.Pageable;
import reactor.core.publisher.Mono;

public class CustomerPageReader {

    private final ReactiveCustomerRepository repository;

    public CustomerPageReader(ReactiveCustomerRepository repository) {
        this.repository = repository;
    }

    public Mono<Page<CustomerRow>> readPage(
            String status, Pageable pageable) {

        if (pageable == null || !pageable.isPaged()) {
            return Mono.error(new IllegalArgumentException(
                "This API requires a paged Pageable"
            ));
        }

        return repository.findByStatus(status, pageable)
            .collectList()
            .flatMap(content ->
                repository.countByStatus(status)
                    .map(total -> {
                        Page<CustomerRow> page = new PageImpl<>(
                            content, pageable, total
                        );
                        return page;
                    })
            );
    }
}
~~~

Here:

- `Mono<Page<CustomerRow>>` is the return type of the **custom service**.
- The repository still uses query methods supported by the module.
- The count operation runs after collecting the data.
- Extra count overhead applies if the caller needs the total.
- Page size, allowed sort properties, and load bounds must be controlled per application API rules.

The two data and count queries do not automatically form a consistent snapshot under concurrent writes. If business logic needs that consistency, evaluate transactions/isolation and backend semantics accordingly.

If you only need to scroll further through data, choose a contract that does not require a total instead of always constructing `Page`. Do not pass `content.size()` as the total of the entire result set.

## 10. `@Query` can change both the language and capabilities of a method

A common fix is adding `@Query` to a method whose name is hard to derive. This works only if the declaration matches the module and query language.

| Module | `Query` annotation package | Common language |
| --- | --- | --- |
| Spring Data JPA | `org.springframework.data.jpa.repository.Query` | JPQL or native SQL when declared accordingly |
| Spring Data JDBC | `org.springframework.data.jdbc.repository.query.Query` | SQL |
| Spring Data R2DBC | `org.springframework.data.r2dbc.repository.Query` | SQL |
| Spring Data MongoDB | `org.springframework.data.mongodb.repository.Query` | Document query using module syntax |

Having the same simple name `Query` does not mean these annotations are interchangeable.

A JPQL string using entities and properties does not automatically run as R2DBC SQL. Nor is a MongoDB JSON query understood by JPA just because the method name looks similar.

### 10.1. Derived queries and string-based queries do not necessarily support the same special parameters

In the cited R2DBC documentation, string-based `@Query` does not automatically support pagination or accept `Sort`/`Limit` as queries requiring automatic rewriting.

Example not to assume works:

~~~java
@Query("SELECT id, full_name, status FROM app_customer WHERE status = :status")
Flux<CustomerRow> readStatusRows(
    String status, Pageable pageable
);
~~~

A method may support `Pageable` on the derived query path without having the same mechanism on the string-based query path. Do not conclude either that `Pageable` is "completely banned in R2DBC" or that it "definitely works in every query."

### 10.2. If explicit SQL is needed, bind limits as regular values

PostgreSQL/R2DBC example with fixed ordering:

~~~java
import org.springframework.data.r2dbc.repository.Query;
import org.springframework.data.repository.query.Param;
import reactor.core.publisher.Flux;

@Query("""
    SELECT id, full_name, status
    FROM app_customer
    WHERE status = :status
    ORDER BY id ASC
    LIMIT :maxRows
    OFFSET :offsetRows
    """)
Flux<CustomerRow> readStatusChunk(
    @Param("status") String status,
    @Param("maxRows") int maxRows,
    @Param("offsetRows") long offsetRows
);
~~~

`maxRows` and `offsetRows` are normal bound values in this SQL, not `Pageable`/`Limit` special parameters. Callers must validate value ranges, such as positive `maxRows` and non-negative `offsetRows`.

Ordering is fixed by `id`. If dynamic sorting is needed, you cannot bind a column name as a regular data parameter and expect the database to treat it as an identifier. Use an appropriate query builder/template or an explicitly designed allowlist of sort options.

Select queries must supply columns matching the model/DTO mapping. If a query omits a required column, materialization errors or unexpected values can occur; that is a different issue from query keywords.

### 10.3. JDBC capabilities also need to be read by version and query path

Spring Data JDBC has its own guidance on query methods, `Page`/`Slice`, `Stream`, and declared SQL. Do not apply an outdated conclusion that "JDBC does not support type X" to every newer version; nor assume declared SQL has every capability of derived queries. [JDBC query methods](https://docs.spring.io/spring-data/relational/reference/jdbc/query-methods.html).

When supporting a course module or multi-version library, note the minimum version of the capability used and verify it against the actual resolved dependency.

## 11. Projections, wrappers, and coroutines require their own contracts

### 11.1. A DTO is not an arbitrary wrapper you can slap onto any query

When a repository returns a projection/DTO, check:

- Do the properties or columns supplied by the query match the data needed to build the result?
- Does an interface projection have matching accessors?
- Is the DTO constructor selected and supplied with complete data?
- Do nullable and primitive/default types accurately reflect the data?
- Does the module support that projection style on the active query path?

A DTO construction error after the query already executed does not prove the outer `List` or `Mono` type is disallowed.

JPA projection example for the sample model:

~~~java
public interface CustomerName {
    String getFullName();
}
~~~

~~~java
List<CustomerName> findNamesByStatus(String status);
~~~

This is a distinctly named method in a suitable JPA repository. Test actual projected values, not merely that the proxy returns a non-null object.

With dynamic projections, a declaration can look like:

~~~java
<T> List<T> findByStatus(String status, Class<T> projectionType);
~~~

When `Class` is recognized as the dynamic projection selector, it no longer shares the same role as a regular business bind value. If a query needs a `Class` as parameter data, design the signature and query so the module distinguishes them properly. [Projections and dynamic projections](https://docs.spring.io/spring-data/commons/reference/repositories/projections.html).

Do not alter generic types just to silence the compiler and cast the result. The compiler does not verify that the backend query returned enough data for the DTO.

### 11.2. `Window` and `ScrollPosition` are not just other names for `Page` and `Pageable`

`Window` describes a scrolling contract. If needed, verify that the store/version and query kind support scrolling accordingly.

Replacing `Page` with `Window` in an old signature does not automatically create a valid scroll position. Similarly, do not pass `Pageable` where an API expects `ScrollPosition` and treat them as interchangeable wrappers.

Preserve the API's intent: offset/total page access and resuming from a scroll position solve different needs.

### 11.3. `Stream` does not mean `Flux`

Java `Stream` and Reactor `Flux` have different execution, resource, and consumption models.

If a store supports `Stream`, stream closing and transaction/cursor lifecycles must be handled properly. A method returning `List` and calling `stream()` at the service layer only streams over an already-loaded collection; it does not prove the backend is streaming results.

Changing the return type to `Flux` in a blocking repository also does not create a reactive cursor.

### 11.4. Coroutines must use an actual coroutine-supported path

An interface pattern in a module with coroutine support:

~~~kotlin
import kotlinx.coroutines.flow.Flow
import org.springframework.data.repository.kotlin.CoroutineCrudRepository

interface CoroutineCustomerRepository :
    CoroutineCrudRepository<CustomerRow, Long> {

    fun findByStatus(status: String): Flow<CustomerRow>
}
~~~

This is a repository variant to configure for a supporting module, not an arbitrary interface to register alongside JPA examples.

The `suspend` keyword or `Flow` type does not turn an unsupported keyword into a supported one, nor change the language of a declared query. Appropriate dependencies, discovery, and reactive/coroutine infrastructure are required. [Coroutines in Spring Data Commons](https://docs.spring.io/spring-data/commons/reference/kotlin/coroutines.html).

If a `Flow` only emits errors during collection, the test must observe that failure. Do not treat calling a method that returns a `Flow` as proof that the store accepted the whole query.

## 12. Repeatable diagnostic workflow

### Step 1: Lock down the executing module and version

Record:

~~~text
Repository interface:
Base interface:
Managing Spring Data module:
Resolved Spring Data/Boot versions:
Model and mapping style:
Backend/dialect:
Failing method with full generic types:
~~~

When multiple Spring Data modules exist, check package scan and store binding. A shared generic interface or a model carrying multiple annotation kinds can invalidate assumptions about which module owns it.

Do not diagnose based on a folder named "jpa" or solely on the database product. PostgreSQL can be accessed via JPA, JDBC, or R2DBC, each with different repository contracts.

### Step 2: Identify the query path

Know whether the method is processed as:

- A CRUD method supplied by the base implementation.
- A query derived from the name.
- A query declared via annotation or named query.
- A fragment/custom implementation.
- A custom service method.

A custom method in a fragment can return an application-constructed wrapper. That does not mean derived query methods automatically support the exact same wrapper.

If a custom implementation was expected yet the method enters query derivation, check fragment wiring. Adding keywords to the method name will not fix a fragment that was never composed into the repository.

### Step 3: Break the signature into components

For example:

~~~java
Page<Customer> findByStatus(String status, Pageable pageable);
~~~

Breakdown:

~~~text
Return wrapper: Page
Element type: Customer
Subject: find
Predicate: status equals a value
Bindable parameter: status
Special parameter: Pageable
Mapping target: Customer
~~~

For more complex methods, list operators, bindable parameter count, and property paths as well. This often quickly exposes a `Between` missing a bound or a `Pageable` mistaken for a query value.

### Step 4: Read meaningful causes and preserve original context

| Clue in the error | Direction to inspect |
| --- | --- |
| Could not create query method | Signature, keywords, declared query, and binding |
| Property not found | Property name/domain path and whether the method belonged to a fragment |
| Unsupported keyword | Keyword support in the module/query creator |
| Special parameter/combination rejected | Imports, occurrence count, and parameter combination |
| Execution/return wrapper rejected | Module, blocking/reactive model, and nested generics |
| Incorrect result size | Cardinality, predicate, and data |
| Constructor/converter/materialization error | DTO/entity mapping and selected columns |
| SQL/operator/function error on server | Dialect, query language, schema, and engine capability |

These descriptions are classification guides, not a rule that one exception class maps to only one cause.

When reporting errors, preserve the method, cause chain, and relevant query if available. Writing only "the application failed to run" discards the evidence needed to fix the right layer.

### Step 5: Reduce to one method and a sufficiently contrasting fixture

Hold the module/store fixed, use a single real simple property and a small query. Then change only one factor at a time:

1. Change the wrapper while keeping the predicate.
2. Remove conflicting special parameters.
3. Change the keyword to match actual business intent.
4. If needed, switch to a declared query in the right language.
5. Only at the end expand back to projections, paging, and custom logic.

Do not simultaneously change the module, schema, return type, and keyword and then conclude one of them fixed the root cause.

### Step 6: Verify business results after the error disappears

A context starting cleanly does not prove the query is right.

Observe:

- Which records are returned.
- Whether ordering is deterministic.
- Whether `Page`/`Slice`/total make sense.
- Whether projection fields map properly.
- Whether null/empty and multi-result cases satisfy the contract.
- For reactive/coroutines, whether completion/errors were actually observed.

## 13. Testing to avoid turning an initialization failure into a silent data bug

### 13.1. Parser tests prove only the parser level

Pure unit test example:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.springframework.data.repository.query.parser.Part;
import org.springframework.data.repository.query.parser.PartTree;

class QueryKeywordParsingTest {

    @Test
    void recognizesRegexWithoutProvingStoreExecution() {
        PartTree tree = new PartTree(
            "findByFullNameRegex",
            Customer.class
        );

        Part first = tree.getParts().iterator().next();

        assertEquals(Part.Type.REGEX, first.getType());
    }
}
~~~

This test does not start JPA, build a `CriteriaQuery`, or call a database. It helps illustrate that the parser recognizing `Regex` is not enough to prove the store can execute `Regex`.

To verify JPA rejects an invalid method, you need an isolated context test registering the corresponding repository. To prove native regex works right, you need an integration test on a backend that has that operator.

### 13.2. Separate negative and positive tests

| Test | Goal |
| --- | --- |
| Context containing only the repository with the invalid signature | Catch the right error during query/configuration creation |
| Context with the fixed signature | Repository initializes in the selected module |
| Query integration test with contrasting fixture | Query returns the right data, not just avoids exceptions |
| Mapping/projection test | Results contain all expected fields with right values |
| Reactive/Flow test | Observe both data items and terminal conditions |
| Regression test for service API | Preserve total/cardinality contracts after signature changes |

Do not register dozens of broken repositories in one negative test and depend on whichever error fires first. Initialization order can let one method mask another method's failure.

Intentionally broken methods in this lesson are for analysis only; when bringing examples into a project, keep them in isolated negative-test fixtures rather than in the running application's package scan.

### 13.3. Fixtures must expose semantic differences

For the regex/containing example, you can use data:

~~~text
Lan
Lun
L.n
Bình
~~~

A test containing only `Lan` can hardly distinguish a regex query from a fix that broke the intended semantics. Check inputs containing characters that carry special meaning in patterns or wildcards if the contract covers such cases.

For pagination, include:

- More records than the page size.
- Multiple records sharing the primary sort value.
- A deterministic secondary sort key.
- Records not matching the predicate to catch dropped filter conditions.
- The last page and empty-result cases.

For single-result queries, include separate 0-, 1-, and multi-record scenarios if business constraints allow constructing that fixture.

The test examples here are design guidance; no test run on a specific project is reported here.

## 14. Choose fixes that preserve contracts

| Identified issue | Fixes to consider | What must be preserved |
| --- | --- | --- |
| `Page` query missing `Pageable` | Add `Pageable` or choose another contract | Page and total semantics |
| `Pageable` + `Sort` | Put sort inside `Pageable` | Ordering and page size |
| `Pageable` + `Limit` | Choose one mechanism per goal | Actual data limit |
| `Top`/`First` + `Limit` | Keep either fixed or dynamic limit appropriately | Result count and selection rule |
| `Mono<Page<T>>` unsupported by R2DBC query execution | Paged `Flux` and separate count in service if needed | Reactive API and total semantics |
| Keyword absent in module | Truly equivalent keyword, declared query, or fragment | Business predicate |
| Engine supports capability, derived query cannot express it | Store-specific query/template | Binding, mapping, and backend-dependency boundaries |
| Projection fails to map | Adjust fields/aliases/constructors to match contract | Required DTO data |
| Single-result query returns multiple rows | Fix data/invariant or adjust cardinality per business rules | Do not hide uniqueness violations |
| Fragment not composed | Fix discovery/wiring | Method executes in the intended implementation |

If you choose a fragment/template to use a store-specific capability, keep it as a clearly bounded extension. Do not make the entire abstraction layer pretend every store supports the same operator set.

Conversely, you do not need to abandon repositories altogether just because one query needs a custom implementation. CRUD, common derived queries, projections, and specialized extensions can coexist when contracts are clearly separated.

## 15. Knowledge self-check

1. Why does a keyword appearing in Commons not prove the store module supports it?
2. At which layer does a property path error differ from an unsupported keyword?
3. How should `Page<Customer>` missing `Pageable` be diagnosed?
4. Why does wrapping `Page` in `Mono` not automatically give R2DBC paging execution support?
5. What is wrong with combining `Pageable` with `Sort` or `Limit`?
6. How does `First`/`Top` combined with `Limit` differ from `First`/`Top` combined with `Pageable`?
7. Why can a `Between` method with two Java arguments total still lack a bind value?
8. When does replacing `Regex` with `Containing` break functionality even though the application starts?
9. How can adding `Query` change both the language and capabilities of a query method?
10. Why is `Optional` having multiple results not an unsupported-return-type error by itself?
11. How does dynamic projection affect the role of a `Class<T>` parameter?
12. What checks are needed to prove a fix preserves paging, sorting, projection, and cardinality?

Diagnosing this class of errors starts from the module, version, query path, and full method signature. Choosing return types, special parameters, and keywords according to the store's execution capabilities, then verifying business results, fixes the real cause rather than merely silencing startup exceptions.
