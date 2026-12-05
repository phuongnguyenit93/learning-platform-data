# `QueryMethod`, `RepositoryQuery`, and the Role of `QueryLookupStrategy`

A declaration like `Optional<Customer> findByEmail(String email)` has no method body, yet the repository can execute it. Spring Data's infrastructure needs to understand what the method represents, determine how to create a query suited to the data store, and translate the Java call into an actual execution.

In the **Query Strategies** chapter of the `SPRING_DATA_COMMONS` module, three components explain that process:

- **`QueryMethod`**: describes the metadata of a query method.
- **`QueryLookupStrategy`**: resolves a method into an object capable of executing a query.
- **`RepositoryQuery`**: the contract for executing a query with the arguments of a specific invocation.

Distinguishing these three responsibilities helps you read source code, configure query lookup, diagnose errors, and understand why the same repository abstraction can be implemented differently in JPA, MongoDB, or other stores. Commons provides the shared contract; final query capabilities, syntax, and execution belong to the store module.

## 1. Starting from a Concrete Repository

Assume the domain model has `Customer` with properties `id`, `email`, `lastName`, and `status`. The example below assumes the active store supports derived queries and the corresponding return types:

```java
import java.util.List;
import java.util.Optional;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.Repository;

interface CustomerRepository extends Repository<Customer, Long> {

    Optional<Customer> findByEmail(String email);

    Page<Customer> findByLastName(String lastName, Pageable pageable);

    List<Customer> findByStatus(CustomerStatus status);
}
```

This is a repository declaration, not a complete application. How `Customer` maps to a table, document, or storage structure must be configured per module.

For `findByEmail`, the framework must answer distinct questions:

| Question | Primary Component |
| --- | --- |
| Which repository and domain type does the method belong to, and what are its parameters and result type? | Repository metadata together with `QueryMethod` |
| Use a pre-declared query or build one from the method name? | The store module's `QueryLookupStrategy` |
| Which email value is used for the current call and how is it executed? | `RepositoryQuery` together with the store's execution infrastructure |
| How is the result transformed into the expected shape and returned to the caller? | Repository and store result-processing infrastructure |

No single Commons class performs all of these tasks by itself across every database system.

## 2. Map from Declaration to Execution

Separate the **query resolution phase** from the **query invocation phase**.

```mermaid
flowchart TD
    A["Method declaration in repository interface"] --> B["Factory identifies query methods"]
    B --> C["QueryLookupStrategy resolves each method"]
    C --> D["QueryMethod metadata and store query mechanism"]
    D --> E["RepositoryQuery bound to method"]
    E --> F["Repository infrastructure holds method-to-query mapping"]
    G["Application calls repository method"] --> H["Repository proxy and interceptor chain"]
    H --> I["Query handler looks up corresponding RepositoryQuery"]
    F --> I
    I --> J["execute with invocation arguments"]
    J --> K["Bind parameters, execute, or create execution stream"]
    K --> L["Process result according to return type"]
```

This diagram illustrates responsibilities, not a fixed order of every internal call. A strategy may instantiate `QueryMethod` or a variant of it while creating `RepositoryQuery`; there is no requirement that all stores organize constructors identically.

In typical repository setups, queries are resolved when the repository is initialized, and the resolved object is reused across multiple calls. Lazy initialization or a module's bootstrap mode can defer that moment.

Key point to remember: **query lookup does not mean resolving or looking up the query definition on every invocation**. Even after `RepositoryQuery` has been created, the store may still defer final query construction, value binding, or data access until runtime.

## 3. `QueryMethod`: Metadata of a Query Method

`QueryMethod` is a class in Spring Data Commons, not an annotation placed on a method and not the SQL string itself.

A `java.lang.reflect.Method` object describes the Java signature. `QueryMethod` interprets that signature in the context of the repository: domain type, return type, parameters, and characteristics required by the query mechanism.

### 3.1. What Does Key Metadata Include?

| Information Group | Example | Meaning |
| --- | --- | --- |
| Java method | `findByEmail` | Links the query to a specific declaration |
| Repository domain type | `Customer` | Basis for resolving properties and results |
| Return type | `Optional<Customer>`, `Page<Customer>` | Distinguishes wrappers and result shapes to process |
| Parameters | `String`, `Pageable` | Separates bound parameters from control parameters |
| Projection metadata | DTO interface or requested projection type | Helps determine the output shape to return |
| Additional module specifics | Store-specific annotations and rules | Supplements how the query method is interpreted |

This list describes roles; it does not mean `QueryMethod` validates every rule for every store on its own. Validation of many parameter combinations or annotations resides in specialized metadata classes or the module's query-creation mechanism.

### 3.2. Reading the Return Type Properly

Consider three methods:

```java
Optional<Customer> findByEmail(String email);

Page<Customer> findByLastName(String lastName, Pageable pageable);

List<CustomerSummary> findByStatus(CustomerStatus status);
```

Inspecting only `Method.getReturnType()` shows wrapper classes like `Optional`, `Page`, or `List`, whereas the query mechanism also needs to understand the inner element type and its relationship to the domain type.

`CustomerSummary` can be a projection:

```java
interface CustomerSummary {
    String getEmail();
    String getLastName();
}
```

Result metadata helps the infrastructure select the right processing path. However, instantiating DTOs, selecting data fields, or mapping projections depends on the projection kind and store module; you cannot assume every projection automatically limits the query to reading only those two columns or fields.

Commons provides result-metadata handling such as `ResultProcessor`. Additional mapping and conversion steps may also reside in the store, provider, and repository infrastructure.

### 3.3. Bound Parameters Differ from Control Parameters

With the method:

```java
Page<Customer> findByLastName(String lastName, Pageable pageable);
```

the two arguments play different roles:

| Argument | Role |
| --- | --- |
| `lastName` | Value for the query condition |
| `pageable` | Page number, page size, and sort information |

`Pageable` is not treated as a business value to compare against a `lastName` property. Parameter infrastructure separates control types like `Pageable` and `Sort` from values to bind, within what the store supports.

Consequently, an argument's position in the invocation `Object[]` does not necessarily match a placeholder position in the store's query. Binding must rely on metadata rather than looping through the argument array and assigning sequentially.

Dynamic projection is another example:

```java
<T> List<T> findByLastName(String lastName, Class<T> type);
```

When it meets dynamic projection recognition rules, `Class<T>` specifies the result type to construct for that call. Not every `Class` parameter is automatically a projection parameter.

### 3.4. `QueryMethod` Does Not Hold Per-Request Values

`QueryMethod` can describe that the first parameter is a `String`, but the specific email of today's call is runtime data.

Distinguish:

```text
Reused metadata:
  findByEmail accepts String and returns Optional<Customer>

First invocation:
  email = "an@example.test"

Second invocation:
  email = "binh@example.test"
```

A method can be resolved once while receiving many different argument sets. Shared metadata is not a place to store values that vary per caller.

## 4. `RepositoryQuery`: The Execution Contract

The core shape of the `RepositoryQuery` contract can be illustrated as follows. This excerpt omits annotations and Javadoc to focus on its role:

```java
public interface RepositoryQuery {

    Object execute(Object[] parameters);

    QueryMethod getQueryMethod();
}
```

### 4.1. `execute` Receives the Data of a Specific Invocation

When the application calls:

```java
repository.findByEmail("an@example.test");
```

the query-dispatch branch can pass the current arguments to the corresponding `RepositoryQuery`. The store's implementation and related components carry out steps such as:

1. Reading values from arguments according to parameter metadata.
2. Preparing or retrieving the query to execute.
3. Applying pagination, sorting, or limits if supported.
4. Calling the store's API, template, provider, or driver.
5. Processing the result according to the query kind and return type.

This is a high-level division of responsibilities. Not every implementation performs all steps directly inside a single `execute` method body.

### 4.2. `RepositoryQuery` Is Not Required to Be a Query String

An implementation may use:

- A query built from an expression tree parsed from the method name.
- Query text declared via an annotation.
- A named query provided by the store's mechanism.
- A criteria API, template, or custom query structure.

Therefore, do not picture every `RepositoryQuery` as merely holding a `String sql` field. Commons does not mandate one unified query language across all stores.

### 4.3. `getQueryMethod` Links Execution Back to Metadata

`getQueryMethod()` provides access to the metadata of the query method that the execution object represents. This is the link between the Java declaration and the created execution mechanism.

For example, two implementations can both represent `findByEmail` while building the query in different ways. `QueryMethod` describes the repository-level promise; `RepositoryQuery` realizes how that promise is fulfilled in a specific store.

### 4.4. The `Object` Return Type Does Not Erase the Repository Contract

`execute` has a generic return type because the shared contract must cover many result shapes. The repository interface still declares the return type used by callers.

The result may pass through additional processing steps before the caller receives `Optional`, a collection, a projection, or an appropriate wrapper. Do not assume `execute` must immediately return an object already wrapped identically to the repository's public signature.

For reactive repositories, the returned value may be a publisher, and actual data access may happen only when subscription runs. A call to `execute` does not by itself prove data was already read at that moment.

## 5. `QueryLookupStrategy`: Turning a `Method` into a `RepositoryQuery`

`QueryLookupStrategy` is an SPI—an extension contract for store infrastructure to provide how query methods are resolved.

The core signature of the resolution operation looks like:

```java
public interface QueryLookupStrategy {

    RepositoryQuery resolveQuery(
        Method method,
        RepositoryMetadata metadata,
        ProjectionFactory factory,
        NamedQueries namedQueries
    );
}
```

This is a contract excerpt for study, not a guide to creating a class with the same name in your application. When working with a specific version, consult the API and source of the active dependency.

### 5.1. What Roles Do the Inputs Play?

| Input | Role |
| --- | --- |
| `Method` | The method to resolve into a query |
| `RepositoryMetadata` | Repository context such as domain type, id type, and interface |
| `ProjectionFactory` | Supports projection mechanisms during metadata/result processing |
| `NamedQueries` | Source of named queries supplied by repository infrastructure |

`NamedQueries` does not mean every store's named queries pass exclusively through this single source. For example, JPA also has the persistence provider's named query mechanism. A module's strategy can combine declaration sources according to its own rules.

The outcome of `resolveQuery` is a suitable `RepositoryQuery`, or resolution fails because no valid query could be found or created.

### 5.2. The Strategy Chooses How to Find and Create the Query

The strategy answers the question: **"For this method, where do we get the query and which execution object do we create?"**

It does not receive an email, customer code, or specific filter values from the current request in that signature. Those values arrive later through the execution call.

Distinguish two kinds of choices:

| Choice | Whose Responsibility? |
| --- | --- |
| Use a derived query or a declared query? | Query lookup |
| Use `"an@example.test"` for the email condition? | Runtime binding and execution |
| Execute the query via JPA or MongoDB? | The factory and store module managing the repository |
| Which execution plan does the provider use for the query? | Provider or database |

`QueryLookupStrategy` is neither an automatic router across databases based on method names nor a database execution plan optimizer.

## 6. The Three Query Lookup Strategy Keys

Spring Data Commons defines the keys in `QueryLookupStrategy.Key`: `CREATE`, `USE_DECLARED_QUERY`, and `CREATE_IF_NOT_FOUND`.

The table below describes their standard meaning. A store module may not support every key or every declared query source.

| Key | Expected Resolution | When Resolution Fails |
| --- | --- | --- |
| `CREATE` | Create query from the method name | Reports an error if no valid query can be created |
| `USE_DECLARED_QUERY` | Look up a query declared via a store-supported mechanism | Reports an error when no matching declared query exists |
| `CREATE_IF_NOT_FOUND` | Prefer a declared query; if not found, create from the method name | Reports an error if the chosen branch fails to produce a valid query |

`CREATE_IF_NOT_FOUND` is typically the default for repository query lookup in Spring Data. In practice, always check the configuration and capabilities of the store module you are using.

### 6.1. `CREATE`

With the method:

```java
List<Customer> findByLastName(String lastName);
```

the query-creation branch interprets the method name against the domain model and keywords supported by the store.

If misspelled:

```java
List<Customer> findByLastNmae(String lastName);
```

derived query creation can fail because the property cannot be resolved. A correctly spelled Java parameter `lastName` cannot fix a typo inside the method name segment `LastNmae`.

Per the meaning of `CREATE`, do not expect a declared query to substitute for name-based query derivation. If the application wants to prioritize declarations, choose a strategy matching that intent.

### 6.2. `USE_DECLARED_QUERY`

This strategy fits designs that require query methods to have explicit query declarations.

Example specific to **Spring Data JPA**:

```java
import java.util.Optional;

import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.Param;

interface CustomerJpaRepository extends Repository<Customer, Long> {

    @Query("select c from Customer c where c.email = :email")
    Optional<Customer> lookupByEmail(@Param("email") String email);
}
```

This example assumes `Customer` is a JPA entity named `Customer` with an `email` property. The query is JPQL, not SQL and not universal Commons syntax.

When a method goes through the query branch without a matching declared query, `USE_DECLARED_QUERY` does not automatically fall back to a derived query even if the method name happens to be parseable.

Specific declaration sources, naming conventions, and precedence between annotations and named queries belong to the store module. Do not apply this JPA example verbatim to MongoDB or JDBC.

### 6.3. `CREATE_IF_NOT_FOUND`

This strategy combines both approaches:

```text
Is there a matching declared query?
  Yes -> use the declared query.
  No  -> try to derive a query from the method name.
```

Suppose a JPA repository has `findByEmail` with both a derivable name and a `@Query`. With this combined strategy, the declared query takes precedence according to JPA's lookup mechanism.

If you remove the declaration while keeping the name `findByEmail`, the repository can switch to a derived query. That can alter conditions, joins, or result ordering if the previous declared query contained extra logic.

If the method has a business-oriented name like `searchPreferredCustomers`, removing the declared query may cause the derivation branch to fail. The combined strategy does not guarantee every method name can be derived.

### 6.4. "Not Found" Differs from "Found but Invalid"

This is the most important boundary of the combined key:

| Situation | Should It Trigger Automatic Fallback to Derived Query? |
| --- | --- |
| No corresponding declared query exists | Yes, per the meaning of `CREATE_IF_NOT_FOUND` |
| Declared query has a syntax error | No |
| Declared query references an invalid property | No |
| Runtime bound value is wrong or store connection is lost | No |
| Query executed but no records matched | No |

A query returning an empty collection is still a query that was chosen and executed along a deterministic path. The strategy does not see "no data" and switch to another query method.

Likewise, the combined strategy is not a `catch`-all mechanism that traps exceptions and re-derives. Whether a broken declared query is caught at startup or at execution time depends on the module and provider; late detection does not turn it into a "nonexistent" query.

## 7. Tracing a Complete Invocation

Revisit:

```java
Optional<Customer> findByEmail(String email);
```

Assume the repository uses `CREATE_IF_NOT_FOUND`, has no declared query, and the store supports this derived query.

### Phase A: Repository Initialization and Method Resolution

1. The factory has repository metadata, including domain type `Customer` and id type `Long`.
2. Infrastructure identifies `findByEmail` as a query method requiring resolution.
3. `QueryLookupStrategy` checks module-supported declared query sources.
4. Because no matching declaration is found, the strategy picks name-based query creation.
5. The query builder resolves `Email` against properties of the domain model.
6. A `RepositoryQuery` is created and bound to the method for future invocations.

At this phase, there is no request-specific email value yet. Some validation or query preparation steps may run eagerly; others may be deferred depending on the implementation.

### Phase B: The Application Invokes the Method

```java
Optional<Customer> result = repository.findByEmail("an@example.test");
```

1. The call enters the repository proxy and applicable advice.
2. The query-handling branch retrieves the execution object associated with `findByEmail`.
3. The current arguments are passed into `RepositoryQuery`'s execution path.
4. The store binds the email value and runs the data access operation using its own mechanism.
5. The result is mapped, converted, or wrapped according to the method contract.

If the method expects a single result but data returns more than permitted, a result-size error may occur. This is a runtime contract and data issue, not a sign that the strategy needs to re-pick a query.

### Second Invocation

```java
repository.findByEmail("binh@example.test");
```

Typically, this call reuses the association between the method and `RepositoryQuery` with different arguments. Do not assume the framework re-decides between declared and derived queries for every email.

Reusing the resolved object also does not mean caching query results. Two invocations can still trigger two separate data access operations.

## 8. Not Every Repository Method Goes Through Query Lookup

A repository proxy can route methods to several distinct branches.

| Method Kind | Typical Processing Path |
| --- | --- |
| Derived query like `findByEmail` | Resolved and executed via the repository query mechanism |
| Query method with a declared query | Resolved and executed via the repository query mechanism |
| Inherited CRUD like `save`, `findById` | Repository base implementation |
| Method implemented by a custom fragment | Fragment implementation in repository composition |
| `default` method with a body on the interface | Default method invocation; internally it may call other methods |

This table describes common routing. Exact method recognition rules, annotations, and implementation composition depend on the repository infrastructure and module.

### 8.1. A Method Name Alone Is Not Enough to Conclude Its Path

A method may look like a derived query yet already have an implementation provided by a custom fragment. Conversely, a method a developer meant to be custom—when its fragment is not wired properly—can be treated by infrastructure as a query method and fail during name parsing.

When seeing a method-name parsing error, check both the design intent and repository composition rather than only editing property names.

### 8.2. Lookup Configuration Does Not Rewrite Every CRUD Operation

Setting `USE_DECLARED_QUERY` does not mean you must declare queries for every inherited CRUD method already handled by the base implementation.

Similarly, changing the lookup key is not how you alter `save`'s persistence algorithm or attach auditing to entities. Auditing metadata and callbacks belong to separate mechanisms, even though they may participate in the same data access operation.

## 9. Boundary Between Commons and Store Modules

You can picture Commons asking the general question while the store module answers with a concrete mechanism:

| Shared Component | What the Store Must Supply |
| --- | --- |
| Query method metadata | Store-specific annotations, parameter rules, and validation |
| `QueryLookupStrategy` contract | How to locate declared queries and construct queries |
| `RepositoryQuery` contract | How to bind, execute, and process results |
| `Pageable`, `Sort`, projection metadata | Level of support and translation into store operations |

For example, Spring Data JPA includes components such as `JpaQueryMethod`, `JpaQueryLookupStrategy`, `PartTreeJpaQuery`, and string-based query implementations. Those names reflect JPA extensions, not a requirement that every module share an identical class layout.

`PartTree` is a common milestone in the derived-query path, yet a parsed method-name tree does not automatically turn into a universal executable query across all stores. Each store must interpret that tree according to its model and capabilities.

Therefore, when migrating a repository from one module to another, re-check at least:

- Whether derived query keywords are supported and carry the same semantics.
- Whether return types, pagination, sorting, and projections are supported.
- Whether declared query syntax and sources fit.
- Whether assumptions around transactions, count queries, or streaming still hold.

## 10. Where Do Pagination, Sorting, and Projections Fit?

The three abstractions covered here do not replace Spring Data's other abstractions. They help coordinate metadata and execution.

### 10.1. `Page` Is Not Just a `List` with Another Name

With:

```java
Page<Customer> findByLastName(String lastName, Pageable pageable);
```

infrastructure must understand both the page content request and the total element count requirement. The store may need an extra count query, or skip counting in cases where the total can be validly inferred.

Do not assume every call returning `Page` always runs exactly two queries. Nor assume that changing a return type to `Page` makes any arbitrary store support pagination the same way.

If you only need to know whether a next page exists, `Slice` has a different contract from `Page`; check the module for exact support. Query metadata helps identify the result shape, while how data is fetched belongs to the implementation.

### 10.2. `Sort` Is a Directive That Must Be Interpreted

A `Sort` parameter or the sort portion of `Pageable` must be translated into an order suitable for the active store and query. Declaring `Sort` on a method does not guarantee every arbitrary sort expression is valid.

With declared queries, whether dynamic sorting can be appended or combined with pagination depends on syntax, query type, and module. This must be verified on the chosen query path and cannot be inferred from `QueryLookupStrategy.Key` alone.

### 10.3. Projections Have Static Metadata and Runtime Selection

With static projections, the projection type appears directly in the method signature. With dynamic projections, callers can pick a suitable type per call:

```java
List<CustomerSummary> summaries = repository.findByLastName(
    "Nguyen", CustomerSummary.class
);
```

This snippet assumes the repository declared the generic method shown earlier and the store supports the corresponding projection.

The method may already have been resolved into a `RepositoryQuery` beforehand, while the concrete result shape is adjusted by the runtime argument. This does not contradict query lookup happening at repository initialization.

## 11. Configuring the Strategy Intentionally

Configuration example specific to **Spring Data JPA**:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;
import org.springframework.data.repository.query.QueryLookupStrategy;

@Configuration
@EnableJpaRepositories(
    basePackages = "com.example.customer",
    queryLookupStrategy = QueryLookupStrategy.Key.USE_DECLARED_QUERY
)
class CustomerRepositoryConfiguration {
}
```

This configures repository scanning, not a complete setup for datasource, entity manager, or transaction manager. In an application that already scans repositories, integrate this into the existing configuration and avoid overlapping declarations for the same repository package.

You can choose according to design intent:

| Intent | Key to Consider | What Must Be Checked |
| --- | --- | --- |
| Prefer naming conventions for query creation | `CREATE` | Method names and store-compatible keywords |
| Require query methods to have declared queries | `USE_DECLARED_QUERY` | Declaration sources, names, and query validation |
| Combine declarations with derived queries | `CREATE_IF_NOT_FOUND` | Behavior when adding or removing declarations |

Changing the strategy can prevent a repository from initializing or change which query path is chosen. It is a behavioral change to evaluate against actual query methods, not merely a performance tuning knob.

## 12. Diagnosing Errors by the Right Phase

Distinguishing **query resolution** errors, **query execution** errors, and **result processing** errors narrows down where to look.

| Symptom | Phase to Think Of | Next Check |
| --- | --- | --- |
| Declared query not found under `USE_DECLARED_QUERY` | Lookup/creation | Declaration, naming conventions, and strategy config |
| Property error while parsing method name | Derived query creation | Persistent properties, property paths, and keywords |
| Declared query has syntax errors or is invalid | Query creation/validation, sometimes runtime | Query language and store/provider diagnostics |
| Wrong bound parameter count or types | Preparation/execution | Method signature, placeholders, parameter annotations |
| Timeout or lost connection | Store execution | Chosen query, resources, and root cause exception |
| Failed to instantiate DTO or convert result type | Mapping/projection | Data, constructors, accessors, and converters |

### 12.1. Common Landmarks in Stack Traces

In versions containing the corresponding components, you may see:

- `QueryExecutorMethodInterceptor` in the query preparation or invocation path.
- `resolveQuery` inside a query lookup strategy implementation.
- `QueryCreationException` when infrastructure reports failure creating a query.
- `PropertyReferenceException` and `PartTree` when a property in a derived query fails to resolve.
- `RepositoryQuery.execute` or execution methods of the store implementation.

Internal class and method names can change across versions. Seeing a class name in a stack trace is not enough by itself to pinpoint the phase; read the method, cause, and neighboring frames.

For example, the query interceptor can participate in lookup during initialization and dispatch at runtime. Do not assume seeing the interceptor means a query already reached the database.

### 12.2. A Bootstrap Error Does Not Mean the Database Received a Query

A misspelled property name can be caught as soon as the repository is created, before any business call occurs.

Conversely, a repository initializing cleanly does not prove every query works against the current schema, data, and permissions. Initial validation has limits; many errors appear only at execution time.

### 12.3. Wrong Query Selected Differs from Non-Matching Data

If you suspect a declared query is not being used, verify the declaration source and the active strategy. If the right query ran but returned no data, inspect bound values and query conditions.

The two hypotheses require different evidence. Do not use an empty collection to conclude `CREATE_IF_NOT_FOUND` picked the wrong branch.

## 13. Should You Implement These SPIs Yourself in an Application?

Ordinarily, application developers use the repository interfaces, query annotations, and extension points provided by the store. They do not need to author `QueryMethod` or `RepositoryQuery` implementations just to add a business query.

| Need | Usually Appropriate Extension Path |
| --- | --- |
| Simple property-based conditions | Derived query supported by the store |
| Need an explicit query statement | Declared query via the store's mechanism |
| Need Java logic and coordinating multiple operations | Custom repository fragment |
| Need dynamic condition expressions | Store-appropriate API, e.g., Query by Example where supported |
| Building a repository module for a new store | Factory, query lookup, and repository query SPIs |

Having Query by Example or a dynamic query API on a repository does not mean those calls are re-resolved into derived queries from method names. Check the API's implementation in the specific module.

Replacing a factory's query lookup yourself can affect every query method managed by that factory. A faulty implementation can misclassify methods, drop projection metadata, or bind control parameters as business values.

If you are genuinely building new repository infrastructure, you must handle the query contract consistently with metadata, exceptions, return types, execution streams, and object lifecycles. That is a very different scope from writing a custom fragment for a concrete problem.

## 14. Reasoning Exercises

The scenarios below assume the store supports the lookup keys and query types discussed.

### Scenario A: Valid Derived Query, but Strategy Requires Declarations

A repository has `findByEmail`, no declared query, and is configured with `USE_DECLARED_QUERY`.

**Conclusion:** Having a derivable method name is not enough. If the method goes through the query branch, lookup finds no declaration and must fail. When the failure happens depends on when the repository/query is initialized.

### Scenario B: Broken Declared Query, yet Method Name Is Derivable

A repository has `findByEmail` with a syntactically invalid declared query, configured with `CREATE_IF_NOT_FOUND`.

**Conclusion:** Do not treat this as a missing declared query that falls back to derivation. Fix the declared query; the error may be detected during preparation or execution depending on the store.

### Scenario C: Two Callers Pass Two Emails

The same method is called twice with two different emails.

**Conclusion:** Typically reuses the already-resolved `RepositoryQuery` object while binding different values for each execution. Do not assume results are cached, nor assume lookup re-runs for each email.

### Scenario D: Changing Projection at Runtime

The same generic method is called with `CustomerSummary.class` and then `Customer.class`.

**Conclusion:** The method and query mechanism may already have been resolved beforehand; runtime metadata and result processing must account for dynamic projection if supported. Do not store a caller-chosen projection type in state shared across all calls.

### Scenario E: Custom Method Reports a Property Error

The team intends `calculateCustomerScore` in a fragment, but initialization fails with a method-name parsing error.

**Conclusion:** Check whether the fragment was actually wired into the repository. The method may have fallen into the query lookup branch unintentionally. Do not immediately conclude the domain type must have a property named after that method.

### Scenario F: Query Returns an Empty Result

A declared query is selected and runs successfully, returning an empty `List`.

**Conclusion:** Does not trigger the fallback derivation branch. Lookup selected the query representation; an empty result belongs to the semantics of the execution that occurred.

## 15. Self-Check Your Understanding

After this lesson, learners should be able to explain the following points using their own examples:

1. Why does `QueryMethod` describe a query method without holding values from individual invocations?
2. How do `resolveQuery` and `execute` differ in inputs, outputs, and timing?
3. Why is query lookup typically not repeated per request, yet actual query work can still be prepared at runtime?
4. When does `CREATE_IF_NOT_FOUND` fall back to deriving, and why are syntax errors or empty results not the same case?
5. Why does configuring `USE_DECLARED_QUERY` not require writing declared queries for every inherited CRUD method?
6. Which parts belong to Commons, and which parts must be checked against JPA, MongoDB, or another store?

**`QueryMethod` describes the method; `QueryLookupStrategy` resolves the method into an appropriate query mechanism; `RepositoryQuery` handles execution with the current arguments.** The specific capabilities of the data store, method routing paths, and result-processing steps determine how these three components cooperate in a real application.
