# When Invalid Methods or Missing Queries Are Detected

An application that compiles cleanly can still fail to start because a repository method name references a nonexistent property. Conversely, an application that starts cleanly can still fail the first time SQL runs, or when subscribing to reactive results. These two behaviors do not contradict each other: each layer can only validate the conditions it has enough information to verify.

In the **Query Strategies** chapter of **SPRING_DATA_COMMONS**, this lesson helps you identify **which errors are detected at which stage**, explains the impact of the query lookup strategy, and guides you in choosing checks so you do not confuse "the context started" with "the query is right". Scope covers shared repository abstractions; store-specific mechanisms such as JPQL and bootstrap modes are explicitly noted as Spring Data JPA examples.

## 1. There Is No Single Error-Detection Moment for All Queries

Distinguish at least five milestones:

| Milestone | What Can Be Checked | What This Milestone Does Not Prove |
| --- | --- | --- |
| Java compilation | Java syntax, types in signatures, imports, and method calls | Whether a derived query name points to a valid property; whether a query string is semantically valid |
| Repository discovery and registration | Which packages are scanned, which interfaces join configuration, matching module and infrastructure | That every repository has been fully initialized or every query has run |
| Repository initialization and query resolution | Method metadata, name parsing, declaration lookup, certain query-object creation and validation steps | That the database will accept every statement; that returned data is always right |
| Method invocation and query execution | Actual parameter binding, connectivity, syntax handled by the data store, permissions | That all results have been read and converted successfully |
| Reading all results or consuming publisher/stream | Data conversion, reading subsequent chunks, errors from deferred execution | That results satisfy all business rules without behavioral verification |

These are conceptual milestones. A module may combine several steps; a provider may defer part of validation. A broken JPA named query failing during `EntityManagerFactory` creation, for instance, can happen before Spring Data resolves the related repository method.

Therefore, the right answer is neither "a broken repository always fails at startup" nor "you only find out when calling it". You must know **which module**, **which query type**, **whether the repository has actually initialized**, and **how far execution and consumption have progressed**.

## 2. Why Does the Java Compiler Not Catch Invalid Derived Query Names?

Assume the `PurchaseOrder` domain model has these properties:

| Java Property | Type | Role |
| --- | --- | --- |
| `id` | `Long` | Identifier |
| `status` | `OrderStatus` | Order status |
| `createdAt` | `Instant` | Creation timestamp |
| `customerEmail` | `String` | Customer email |

The following interface **deliberately misspells a property name**:

```java
import java.util.List;
import org.springframework.data.repository.Repository;

public interface PurchaseOrderRepository
        extends Repository<PurchaseOrder, Long> {

    List<PurchaseOrder> findByStatuz(OrderStatus status);
}
```

`findByStatuz` is still a valid Java method name. The compiler does not know the convention "the segment after `By` must point to a domain property", so it does not check `Statuz` against `status`.

Only when Spring Data performs query derivation does it parse the name and attempt to resolve property paths. On a domain lacking `statuz`, that step typically fails with a property resolution error, which may appear in the cause chain as `PropertyReferenceException`.

The fix in this example is:

```java
List<PurchaseOrder> findByStatus(OrderStatus status);
```

Do not change it to a SQL column name like `findByOrderStatus` just because the database column is named `order_status`. Derived query names rely on Java properties recognized by the mapping model, not directly on physical column names.

### Changes That Easily Trigger This Class of Errors

- Renaming a domain property while forgetting to update related derived methods.
- Misspelling a nested property path.
- Using a keyword unsupported by the store module for that case.
- Using an operator with an incompatible parameter count or type.
- Assuming a free-form business name like `findOrdersForManualReview` automatically becomes a filter condition.

Not every error in this list throws the exact same exception or surfaces at the same moment. What they share is that the Java compiler is not a complete validator of the Spring Data query contract.

## 3. Repository Initialization Is a Key Milestone, Though Not Always at Startup

Under standard repository initialization, Spring Data creates an implementation/proxy for the interface, identifies methods needing query resolution, and uses the module's query lookup mechanism to build the corresponding query objects.

A derived query with an invalid property is usually caught during this process. If the repository bean initializes eagerly, the error typically fails application context creation before any request arrives.

```text
Application starts creating context
             |
             v
Discover repositories
             |
             v
Initialize actual repository
             |
             v
Resolve findByStatuz(...)
             |
             v
No statuz property exists
             |
             v
Failed to create repository / context fails
```

Yet if actual repository initialization is deferred, the same error may appear only when an initial task tries to use the repository. The cause is still invalid query metadata; only the trigger time for checking changed.

### 3.1. Being Injected Does Not Mean Fully Validated

A non-`null` repository field may simply hold a lazily initialized proxy. Consequently, these statements are not equivalent:

1. Spring registered a repository bean.
2. Spring injected a repository reference.
3. The target repository initialized and query methods were resolved.
4. A concrete query executed successfully.
5. Query results were read and verified to be business-correct.

Do not rely solely on a "bean exists" check to conclude query methods are valid.

### 3.2. Not Every Method Goes Through Name Derivation

Methods already implemented by the base repository, such as inherited CRUD operations, are not arbitrary names for the parser to reinterpret. Repository fragments or custom implementations also have their own execution paths.

Before diagnosing "the method name is wrong yet no error appeared", confirm whether the framework actually treats that method as a query method needing resolution. A custom implementation may bypass name derivation entirely.

## 4. Query Lookup Strategy Decides Whether a Missing Query Is an Error

Commons defines the strategy keys in `QueryLookupStrategy.Key`. The store module implements the strategies and decides concrete support.

| Strategy | How Queries Are Looked Up | Consequence When No Declaration Exists |
| --- | --- | --- |
| `CREATE` | Creates query from method name | Does not treat declarations as a prior source to search; the name must be derivable |
| `USE_DECLARED_QUERY` | Searches only for queries declared via module-supported mechanisms | Missing declaration leads to a resolution error |
| `CREATE_IF_NOT_FOUND` | Looks up declaration first; if absent, creates from name | Missing declaration may not fail if derivation succeeds |

In Spring Data JPA, `CREATE_IF_NOT_FOUND` is the default when nothing else is configured. Do not impose this default or level of support onto every Spring Data module.

### 4.1. One Method, Three Different Outcomes

Consider a method with no custom implementation:

```java
List<PurchaseOrder> findByStatus(OrderStatus status);
```

Assume there is no direct query annotation or matching named query:

- With `CREATE`, the module attempts to derive from the name; if properties and operators are supported, the method can be valid.
- With `USE_DECLARED_QUERY`, a missing declaration is an error, even though the method name is derivable.
- With `CREATE_IF_NOT_FOUND`, the module can fall back to derivation and keep working.

Therefore, "missing declared query" does not equal "the repository definitely cannot initialize". Read the active strategy.

### 4.2. A Free-Form Business Name Is Not a Valid Fallback

Consider a **Spring Data JPA** example intended to use a named query:

```java
List<PurchaseOrder> findForManualReview(OrderStatus status);
```

Under standard lookup convention, Spring Data JPA looks for the name:

```text
PurchaseOrder.findForManualReview
```

If that declaration does not exist or was not loaded:

- `USE_DECLARED_QUERY` has no query source to use.
- `CREATE_IF_NOT_FOUND` can fall back to derivation, but `findForManualReview` does not describe valid conditions on the given domain.

The framework cannot infer what status, time range, or condition "manual review" corresponds to. A missing named query in this case can cause a name-parsing error during fallback, making the outermost message look like a derived query with a bad property.

This is why you must inspect the **entire query resolution path**, rather than just renaming a property to match a suggestion in an error message and changing the original intent.

### 4.3. A Missing Declaration Can Cause Silent Business Bugs

Suppose the named query intended for `findByStatus` also excludes orders that must not be displayed. If the declaration goes missing while the method name is derivable, fallback may keep only the `status = ...` filter.

At that point, the application can:

1. Initialize the repository successfully.
2. Execute the query successfully.
3. Return wrong results because a mandatory condition was omitted.

No exception does not mean the query is right. If a repository group requires declarations, consider `USE_DECLARED_QUERY` for the appropriate scope. Also write tests for business conditions, since lookup strategies do not verify whether declared content matches business intent.

### 4.4. Not Found Differs from Found but Invalid

`CREATE_IF_NOT_FOUND` falls back when no matching declared query source is found. It is not a mechanism that ignores any broken declaration.

For example, a query that was found yet has broken JPQL should not be expected to be skipped in favor of running a derived query instead. Failing to distinguish these two situations leads maintainers to "fix" a binding or syntax error by switching strategies while the real cause remains.

## 5. Declared Queries: What Can Be Checked Early?

Examples in this section use **Spring Data JPA**. The domain has entity name `PurchaseOrder`, property `status`, and physical table `purchase_orders`.

### 5.1. JPQL with an Invalid Property Is Often Caught at Query Creation

**Deliberately broken** example:

```java
import java.util.List;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.Param;

public interface PurchaseOrderRepository
        extends Repository<PurchaseOrder, Long> {

    @Query("""
        select o
        from PurchaseOrder o
        where o.statuz = :status
        """)
    List<PurchaseOrder> loadByStatus(
            @Param("status") OrderStatus status);
}
```

The JPA provider has entity metadata, so it can recognize that `o.statuz` does not exist when creating or validating the JPQL query object. With eager repository initialization, this class of error typically prevents the application from starting.

However, do not elevate that observation into a guarantee that every semantic detail of every JPQL statement is fully verified before method invocation. The provider, extension functions, query type, and execution path can affect when errors surface.

### 5.2. Named Queries Can Be Checked When JPA Infrastructure Initializes

A named query declared on an entity or XML mapping is loaded through the persistence unit mechanism. The provider can validate it while building the `EntityManagerFactory`.

This creates two distinct error categories:

| Situation | Where to Look |
| --- | --- |
| Named query declaration exists, but JPQL is invalid | Error may occur when the provider loads and validates persistence unit metadata |
| Named query expected by a repository method does not exist | Error or fallback is governed by the repository's query lookup mechanism |

Changing the repository's bootstrap mode does not necessarily defer an error the provider already detects when building `EntityManagerFactory`. Identify which bean or component actually throws the root cause.

When both a direct `@Query` and a matching named query exist, Spring Data JPA gives precedence to the direct query string on the method. A passing test on that method does not prove the named query was used; furthermore, the provider can still validate another named query declaration when initializing the persistence unit.

### 5.3. Binding and Result Types Can Be Checked at Multiple Milestones

Some errors can be identified from metadata:

- A named placeholder does not match any declared parameter name.
- Parameter count does not match the derived operator.
- Return type or parameter type is unsupported by the module.
- Projection structure does not fit how the query is constructed.

Still, not every case is caught early. Binding also depends on runtime values, while result mapping also depends on actual data or metadata returned by the data store. Thus, distinguish "checkable from the signature" from "which milestone a specific module/provider checks it at".

For instance, JPQL returning an entity while the method declares an incompatible result type may fail when constructing a typed query or when converting results. Do not assume a single detection point for every kind of mismatch.

## 6. Why Does Native SQL Usually Need Execution to Confirm?

**Spring Data JPA** example—the SQL below deliberately uses a nonexistent column:

```java
@Query(
    value = """
        select o.*
        from purchase_orders o
        where o.statuz = :status
        """,
    nativeQuery = true
)
List<PurchaseOrder> loadUsingSql(@Param("status") String status);
```

The Java compiler does not understand SQL strings. Entity metadata is also insufficient for JPA to verify full SQL syntax, table/column existence, permissions, and dialect functions across every database.

The framework or provider may do partial parsing beforehand, yet that does not equate to the database accepting the statement. A nonexistent column `statuz` is typically rejected by the database engine only when the statement is sent for preparation or execution.

Even after fixing the column name, the query can still fail because:

- Environment migrations have not created the required table or column yet.
- The connection account lacks permissions.
- SQL syntax or functions are unsupported by the target database engine.
- Parameter data types do not match database-side operators.
- Columns, aliases, or result types do not match the requested entity/projection.

A repository initializing cleanly does not prove native SQL has been verified against the real schema.

### Connection to Pagination

A query returning `Page<T>` can involve both a data query and a count query. One page running cleanly does not guarantee every count-query path executed; the framework can infer the total in some cases without calling count.

If the count query is broken, the failure may appear only when a case actually triggers it. Pagination testing must cover both page content and total count, with enough data to exercise the relevant paths. For native SQL or complex queries, avoid inferring count-query correctness merely from a first page containing a few items.

## 7. How Does Bootstrap Mode in Spring Data JPA Shift Detection Milestones?

This section describes a mechanism specific to **Spring Data JPA**, not an option guaranteed across all data stores.

| JPA Mode | General Meaning | Typical Effect on Query Errors Caught During Repository Initialization |
| --- | --- | --- |
| `DEFAULT` | Repositories usually initialize eagerly unless deferred config applies | Errors typically surface during application context creation |
| `LAZY` | Uses lazy initialization; target repository initializes on first interaction needing it | Errors may shift to the first interaction, including startup beans interacting with it |
| `DEFERRED` | Defers initially, then triggers repository initialization bound to `ContextRefreshedEvent` | Aims to check repositories as context refresh finishes instead of waiting for a first request |

Illustrative configuration example:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;
import org.springframework.data.repository.config.BootstrapMode;

@Configuration
@EnableJpaRepositories(
    basePackages = "com.example.orders.repository",
    bootstrapMode = BootstrapMode.DEFERRED
)
public class OrderRepositoryConfiguration {
}
```

The application still needs proper JPA infrastructure configuration. This example only shows selecting repository bootstrap mode within the scanned package; it does not define a query lookup strategy or execute queries.

### 7.1. Lazy Does Not Guarantee Failing Only on the First Request

If a startup bean calls the repository, a lazy repository can still initialize during startup. If a background job uses it before any HTTP request arrives, the error can appear in the background job. If no interaction triggers initialization yet, the error remains deferred.

So instead of saying "LAZY makes errors happen when users call the API", state it accurately: **LAZY can defer initialization errors until the interaction that triggers the actual repository**.

### 7.2. Deferred Does Not Test-Run All Queries

Deferred initialization moves repository resolution to the end of context refresh, but it does not fabricate data, send every native SQL statement, or test every parameter combination.

Nor does it replace an application's readiness criteria. Repository initialization checks, connection health, and business task execution are different pieces of evidence, designed per operational need.

### 7.3. Do Not Misapply This Enum to Other Modules

The presence of `BootstrapMode` in a Commons package does not prove every repository configuration annotation exposes a `bootstrapMode` attribute with identical behavior. Support for the enum and actual check timing are decided by the integrating module.

## 8. Errors at Method Invocation and Result Reading Time

A query with valid metadata can still fail due to the state of the data store or specific runtime values.

### 8.1. Cardinality Is Only Verified Against Real Results

For example:

```java
Optional<PurchaseOrder> findByCustomerEmail(String email);
```

Assume this signature is supported by the module. The intent is zero or one result. If multiple orders share the same email, the query can fail because the result count exceeds expectations.

This is not a bad method name or a missing query. Metadata can be completely valid; real data reveals that the cardinality contract does not match the domain reality.

If multiple orders are expected, choose a collection return type. If you want one newest order, express the limit and ordering through a module-supported mechanism. If true uniqueness is required, design an appropriate data constraint rather than expecting `Optional` to enforce uniqueness.

### 8.2. Projection Types and Data Can Trigger Late Errors

A query may be accepted yet return a value that cannot convert to the expected projection type, lack a required alias, or return `null` where `null` is disallowed. Errors can surface when materializing results, converting values, or accessing a projection component.

Auditing does not solve this either: creation timestamp or creator metadata does not make a query valid, fix result types, or ensure a mandatory filter was applied.

### 8.3. Returning a `Stream` Does Not Mean All Data Was Read

An API returning `Stream<T>` may perform part of the work when the method is called, while reading and converting further rows happens while iterating the stream. Depending on the module/provider, an error may appear only during traversal.

In tests, obtaining the stream object alone is not enough; consume the relevant results and manage resource lifecycles as required by the module. That is not the same as claiming every error waits until iteration: some errors can still occur immediately upon opening the query.

## 9. Reactive Repositories: Subscription Is an Additional Milestone

With reactive repositories, separate **resolving the query method** from **executing a publisher**.

```java
Flux<PurchaseOrder> orders = repository.findByStatus(OrderStatus.PAID);
```

This line may return a publisher describing work to be performed. With common cold-publisher operations, data access work happens upon subscription, and errors may be emitted as an `onError` signal.

However, do not conclude that every error waits for subscription:

- Method-name errors may already have been caught at repository initialization.
- Lazy initialization or argument checks may throw synchronously before returning a publisher.
- Connection, execution, and data-conversion errors can occur inside the reactive pipeline after subscription.

```text
Repository initialization
      |
      +--> May fail on metadata / query resolution
      |
Invoke method
      |
      +--> May fail synchronously before returning publisher
      |
Receive publisher
      |
Subscribe and consume
      |
      +--> May emit onError from execution / data reading
```

A test that merely creates a publisher without subscribing does not prove the query executed. When testing reactive behavior, subscribe, assert elements or completion/error signals, and wait for verification to finish using tools appropriate for the reactive stack.

Do not extrapolate reactive repository subscription behavior onto synchronous JPA. Likewise, do not wrap only the publisher-creation line in `try/catch` and assume you caught every error that can happen later in the pipeline.

## 10. Reading Exceptions by Root Cause and Phase

When an error happens during repository creation, the outermost exception usually reflects Spring failing to create a bean or inject a dependency. It is not necessarily the most specific detail about the query.

Illustrative cause chain, not a fixed format:

```text
Failed to create service depending on repository
  -> Failed to create repository bean
     -> Failed to create query for method
        -> No property statuz found for type PurchaseOrder
```

Common names like `BeanCreationException`, `QueryCreationException`, or `PropertyReferenceException` help orient you. Yet wrapper classes, nesting order, and messages depend on the module, provider, version, and call context. Never diagnose from an outermost message string alone.

### Diagnostic Workflow

1. **Identify the milestone where it happened:** context creation, `EntityManagerFactory` creation, lazy repository initialization, method call, or result consumption.
2. **Locate the method and domain:** read the method name, repository type, and domain type in the cause chain.
3. **Identify the real query source:** derived, direct annotation, named query, or custom implementation.
4. **Cross-check the query lookup strategy:** did a missing declaration trigger fallback?
5. **Check metadata at the right layer:** Java properties for derived queries, entities for JPQL, physical schema for SQL.
6. **Inspect the root cause:** property error, binding, provider, database, cardinality, or result conversion.
7. **Verify with the smallest meaningful test:** initialize the repository for metadata bugs; execute against an appropriate store for SQL/data bugs; consume the pipeline for reactive bugs.

If an error appears in only one environment, compare repository configuration, loaded named-query sources, migrations/schema, and the actual storage engine. Do not rush to blame lazy initialization as a business root cause just because it delayed when the error surfaced.

## 11. Designing Checks to Catch Errors at the Right Layer

### 11.1. What Is an Initialization Test Good For?

A context-creation test is useful for catching:

- Derived queries with invalid property names when the real repository initializes.
- Missing declarations under `USE_DECLARED_QUERY`.
- Certain JPQL or named-query metadata errors checked early by the provider.
- Invalid repository or related infrastructure configuration.

For the check to mean something, make sure the repository under test is scanned and initialized in the test configuration. A context passing because the package wasn't scanned, the bean was mocked, or only a lazy proxy was created is insufficient evidence that queries are valid.

### 11.2. What Should Execution Tests Verify?

For declared queries or queries carrying important business logic, integration tests should prepare data distinguishing each condition branch and invoke the real method.

Suppose the requirement filters status `PAID` from a timestamp onward:

| Test Data | Expected Result |
| --- | --- |
| `PAID`, timestamp after cutoff | Included |
| `PAID`, timestamp equal to cutoff under `>=` | Included |
| `PAID`, timestamp before cutoff | Excluded |
| `CANCELLED`, timestamp after cutoff | Excluded |
| No matching rows | Valid empty result, not a missing-query error |

If a named query has an extra condition beyond the method name, test data must include a row excluded solely by that extra condition. Without such a row, tests can stay green while the repository silently runs a derived fallback.

### 11.3. Dialect-Specific SQL Needs an Appropriate Test Environment

A substitute database in tests may differ from the target engine in syntax, functions, data types, and collations. Therefore, tests on a substitute engine are valuable within what they verify, but do not prove all native SQL works in deployment.

Conversely, an empty schema test that only boots the context does not confirm a query can read real tables and columns. Choose integration depth based on the class of error you want to detect, rather than piling up tests that never touch the relevant execution path.

### 11.4. Do Not Test Data Errors by Hoping Startup Will Fail

Cases like multiple rows for a single-result return type, conversion errors on a particular value, mid-operation connection drops, or a count query triggered only on certain pagination branches must be exercised with appropriate data and actions.

You cannot prove they do not happen simply because the application starts once. Likewise, reactive publishers must be subscribed to, streams must be iterated, and specific pagination paths must actually be traversed.

## 12. Common Misconceptions That Lead to Fixing the Wrong Thing

| Claim | More Accurate Understanding |
| --- | --- |
| "If Java compiles, the query name must be right" | The compiler does not check derived-query semantics or JPQL/SQL strings |
| "If a method isn't called, it can't break startup" | Eager repository initialization can resolve query methods before any call |
| "Repository was injected, so all queries are checked" | The injected reference may be a lazy proxy |
| "Missing a named query always throws an error" | Fallback may succeed in deriving depending on strategy |
| "`CREATE_IF_NOT_FOUND` recovers from broken `@Query` annotations" | Falling back on missing declaration differs from ignoring a selected-but-broken one |
| "Switching to lazy fixed the repository error" | Lazy may only postpone when the error is detected |
| "Deferred runs every query as a test" | Initialization and resolution do not mean executing every query against real data |
| "If the context starts, native SQL matches the schema" | Many SQL/schema checks happen only when the database processes the statement |
| "Receiving a Flux means the query succeeded" | Many operations execute only upon subscription and can emit `onError` |
| "An empty list means the query is missing" | A valid query can simply find no records; a missing query source is a separate issue |

## 13. Case Analysis Exercises

### Scenario 1: Property Renamed, Yet Application Still Compiles

The domain renames `createdAt` to `submittedAt`, while the repository still has `findByCreatedAtAfter(...)`. The JPA application initializes repositories eagerly.

**Analysis:** the method name stays valid Java, so compilation can succeed. If no other declaration source is chosen and the framework derives from the name, resolving `createdAt` typically fails during repository initialization. Update the method and callers to reflect the property's new meaning.

Switching to lazy does not make the error vanish; it may wait until the interaction that initializes the real repository.

### Scenario 2: Named Query Deleted, Yet Context Tests Stay Green

`findByStatus(...)` was meant to use a named query containing an extra business condition. The named query was deleted, and the strategy is `CREATE_IF_NOT_FOUND`.

**Analysis:** the method name is still derivable, so context startup can succeed. Check which query source was selected and add test data distinguishing the extra business condition. Consider `USE_DECLARED_QUERY` if the whole repository scope must enforce explicit declarations.

Do not "fix" the test merely by asserting the repository bean is non-`null`; that does not verify the lost behavior.

### Scenario 3: Switched to Deferred, Yet a Named Query Still Breaks Startup

The provider reports invalid JPQL while building `EntityManagerFactory`, even though the JPA repository uses `BootstrapMode.DEFERRED`.

**Analysis:** the error occurs when the provider loads persistence unit metadata, without waiting for repository method resolution. Deferred does not promise to postpone every kind of JPA check. Fix the broken declaration and verify the real root cause instead of tweaking bootstrap modes further.

### Scenario 4: Native SQL Fails Only on the First Call

Context startup succeeds normally, yet a native query method reports a nonexistent column at runtime.

**Analysis:** the query was likely not checked by the database engine against the real schema at startup. Cross-check the SQL with migrations/schema and run an appropriate integration test. Adding a test that only creates the repository will not exercise the broken SQL path.

### Scenario 5: Reactive Test Reports No Error Even Though Database Is Unreachable

The test only invokes the method to obtain a `Flux`, then finishes without subscribing.

**Analysis:** the publisher may not have performed any data operation yet. Consume the publisher and assert error signals using reactive testing tools. Also remember metadata errors can still happen early during repository initialization, independently of subscription.

## 14. Key Takeaways

- Detection timing depends on where enough information exists to check: compiler, repository metadata, provider, data store, or result consumption step.
- Many derived-query naming errors and missing declarations surface when the real repository initializes, though repository initialization does not always coincide with application startup.
- The query lookup strategy decides whether a missing declaration causes an error or triggers derivation; a successful fallback can still violate business requirements.
- JPQL, JPA named queries, native SQL, bootstrap modes, and reactive execution have distinct validation milestones; do not apply one blanket rule across every module.
- Initialization, execution, and behavioral tests supply complementary evidence. Each test must actually reach the phase where the target class of errors can occur.
