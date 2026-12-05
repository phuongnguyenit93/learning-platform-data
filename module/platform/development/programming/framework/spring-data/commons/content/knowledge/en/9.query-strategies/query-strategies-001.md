# Query Methods and How a Repository Decides Their Implementation

## Lesson Objectives

When you declare a method on a repository, you only write its Java signature; the implementation can come from the base repository class, a custom fragment, or a query prepared by Spring Data. Understanding this distinction helps you predict behavior, choose the right querying approach, and identify the exact cause when the application fails to initialize a repository.

After this lesson, you will be able to:

- Distinguish between CRUD methods, fragment-implemented methods, `default` methods, and query methods.
- Explain the three strategies: `CREATE`, `USE_DECLARED_QUERY`, and `CREATE_IF_NOT_FOUND`.
- Read a query method name into conditions, parameters, limits, and result ordering.
- Recognize which parts are Spring Data Commons abstractions and which parts must be supported by a specific store module.
- Choose between derived queries, declared queries, and custom implementations based on practical requirements.

## 1. Spring Data Commons Defines the Contract; the Store Module Executes the Query

Spring Data Commons provides shared abstractions such as `Repository`, `CrudRepository`, `Pageable`, `Sort`, repository metadata, and the query method lookup mechanism. It does not itself provide a single universal query engine that executes the same statement across every database.

For example, Spring Data JPA translates query information into operations tailored to JPA and the entity model. Spring Data MongoDB builds operations over collections and documents. Other modules have their own sets of capabilities for conditions, pagination, projections, declared queries, and write operations.

Therefore, you need to separate two questions:

1. **Where will the repository obtain the method's implementation?** This is a question about method classification and query lookup strategy.
2. **Can the target data store execute that query?** This is a question about the store module, mapping, operators, and backend capabilities.

A keyword appearing in general documentation does not mean every store supports that keyword. Likewise, an interface that depends only on Spring Data Commons is not enough to connect to and query a database.

## 2. Not Every Method on a Repository Is a Query Method

Consider a customer model with the following properties:

```text
Customer
├── id: Long
├── tenantId: String
├── email: String
├── lastName: String
├── active: boolean
└── createdAt: Instant
```

`tenantId` is used to separate data belonging to different organizations using the system. This is an illustrative model; annotations and mapping configuration should be chosen according to your actual store.

A repository can be declared as follows:

```java
import java.util.Optional;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.CrudRepository;

interface CustomerChecks {
    boolean isEmailAvailable(String tenantId, String email);
}

interface CustomerRepository
        extends CrudRepository<Customer, Long>, CustomerChecks {

    Optional<Customer> findByTenantIdAndEmailIgnoreCase(
            String tenantId, String email);

    Page<Customer> findByTenantIdAndActiveTrue(
            String tenantId, Pageable pageable);

    default boolean containsEmail(String tenantId, String email) {
        return findByTenantIdAndEmailIgnoreCase(tenantId, email)
                .isPresent();
    }
}
```

This example assumes the store supports the query methods used and that the `CustomerChecks` fragment has been paired with a valid implementation.

| Method | Typical Implementation Source | Does a Query Need to Be Derived from the Name? |
| --- | --- | --- |
| `save(customer)` inherited from `CrudRepository` | Store module's base repository | No |
| `findById(id)` inherited from `CrudRepository` | Base repository, by aggregate identifier | No |
| `isEmailAvailable(tenantId, email)` | Implementation of the `CustomerChecks` fragment | No, when the fragment is properly configured |
| `containsEmail(tenantId, email)` | `default` method body in the interface | No; the method body may call another query method |
| `findByTenantIdAndEmailIgnoreCase(...)` | Store's query method mechanism | Can use the name or a declared query, depending on strategy |
| `findByTenantIdAndActiveTrue(...)` | Store's query method mechanism | Can use the name or a declared query, depending on strategy |

When a `default` method calls a query method, a query is still executed for that inner call. The fact that the outer method has a Java body does not eliminate the underlying data read.

A fragment is part of the repository structure, not a query annotation. If you only declare `CustomerChecks` without providing an implementation that Spring Data can recognize, you have not created a custom implementation. A method missing an implementation may be treated as a query method candidate, leading to a name-parsing or initialization error.

In repository composition, a custom fragment can be used to override the behavior of a base method. When multiple fragments share the same signature, their order and how fragments are composed matter. This is a matter of implementation organization, not a function of `queryLookupStrategy`.

## 3. A Query Method Is a Multi-Part Contract

A query method is not just its name. To prepare execution, Spring Data also considers:

- The repository's domain type and identifier type.
- The method signature, parameter types, and return type.
- Query annotations or related metadata understood by the store.
- Special parameters such as `Pageable` and `Sort`.
- Projections and the store's result-mapping capabilities.

For example:

```java
Page<Customer> findByTenantIdAndActiveTrue(
        String tenantId, Pageable pageable);
```

This contract expresses three distinct things:

1. Retrieve only customers matching `tenantId` and `active = true`.
2. Use `Pageable` to describe the desired page and sort order.
3. Return `Page<Customer>` so the caller receives page data along with total-count metadata.

Looking solely at the `find` prefix is not enough to understand the method's cost or meaning. The `Page` return type may require the store to execute an additional count query; counting can be optimized or skipped when sufficient information is available.

## 4. The Three Query Method Lookup Strategies

`QueryLookupStrategy` determines how Spring Data finds or creates the query part for a query method. The three configuration keys mean:

| Strategy | Handling | When There Is No Declared Query |
| --- | --- | --- |
| `CREATE` | Builds a query by parsing the method name | Attempts to derive from the name; fails if the name or store capabilities do not fit |
| `USE_DECLARED_QUERY` | Requires a query explicitly declared via the store's mechanism | Does not fall back to deriving from the name; repository/query preparation fails |
| `CREATE_IF_NOT_FOUND` | Looks for a declared query first; if absent, builds one from the name | Falls back to deriving the query from the name |

`CREATE_IF_NOT_FOUND` is the common default strategy for Spring Data repositories. Specific configuration and support details still need to be checked against the store module you use.

### 4.1. `CREATE`: The Method Name Is the Source of the Query Description

With the method:

```java
Optional<Customer> findByTenantIdAndEmailIgnoreCase(
        String tenantId, String email);
```

The store parses parts such as `TenantId`, `And`, `Email`, and `IgnoreCase`, and builds a query representation appropriate for the backend.

This strategy fits repositories that mostly use simple conditions easily expressed in method names. It does not turn an arbitrary Java name into a valid query. A nonexistent property or an operator unsupported by the store can still cause an error.

### 4.2. `USE_DECLARED_QUERY`: A Missing Declaration Is an Error

A declared query is a query provided explicitly through a mechanism supported by the store module, such as a query annotation or a named query.

Under this strategy, even a method with a derivable name fails if no declared query is found. For instance, `findByEmail(...)` may be a valid name for creating a derived query, but that does not satisfy `USE_DECLARED_QUERY`.

This strategy is useful when a team wants every query method to have an explicitly declared query. It does not force CRUD methods that already have implementations to declare queries again.

### 4.3. `CREATE_IF_NOT_FOUND`: Prefer a Declared Query, Then Derive

The conceptual sequence is:

```text
Is there a matching declared query?
├── Yes → use the declared query
└── No  → try to derive the query from the method name
```

The key phrase is **not found**. A declared query that was found but has invalid syntax or incorrect parameter binding should not be treated as a signal to silently fall back to deriving from the name. You must fix the broken query or configuration.

The strategy is chosen when configuring repositories and applied when preparing query methods. It does not try all three strategies on every invocation to pick the fastest one.

## 5. The Repository Decision Model

You can use the following diagram to visualize how an invocation's implementation source is resolved:

```mermaid
flowchart TD
    A[Method on repository] --> B{Has default body or matching implementation?}
    B -->|Yes| C[Execute default body, fragment, or base repository]
    B -->|No| D[Treat as query method candidate]
    D --> E{Configured strategy}
    E -->|CREATE| F[Parse method name to create query]
    E -->|USE_DECLARED_QUERY| G[Look up declared query or report error]
    E -->|CREATE_IF_NOT_FOUND| H[Look up declared query]
    H -->|Found| I[Use declared query]
    H -->|Not found| F
    F --> J[Store prepares and executes query]
    G --> J
    I --> J
```

This is a conceptual model, not the exact order of every interceptor in every module. Store-specific annotations, repository composition, and store configuration also influence how a method is recognized.

The store's repository factory creates a proxy and prepares the information needed for each method. When the application invokes a query method, the corresponding execution handler receives the arguments, runs the query, and converts the result into the declared return type.

This process typically catches many errors during repository initialization. If the application uses lazy initialization, some errors may only surface when the repository is initialized later or when the method is called. The database, actual data, and binding can also produce runtime errors.

## 6. Reading a Derived Query Part by Part

Consider the method:

```java
List<Customer> findTop5ByTenantIdAndActiveTrueOrderByCreatedAtDescIdDesc(
        String tenantId);
```

Its name can be broken down as:

| Component | Meaning |
| --- | --- |
| `find` | Data read request |
| `Top5` | Limit to at most five results, if supported by the store |
| `By` | Begins the criteria section |
| `TenantId` | Compares the `tenantId` property with the corresponding parameter |
| `AndActiveTrue` | Adds the condition `active = true`, with no boolean parameter required |
| `OrderByCreatedAtDescIdDesc` | Sorts descending by `createdAt`, then by `id` |

Adding `id` as a secondary sort key ensures a deterministic order when multiple customers share the same `createdAt`. This helps when rendering lists or paginating. It does not guarantee identical results across multiple reads if the underlying data changes between reads.

Property names are based on the domain model and mappings recognized by the store, rather than writing raw SQL column names directly into the method name. For example, a Java property `createdAt` may be mapped to a differently named column or field in storage.

### 6.1. Common Keyword Groups

| Group | Example Method Name | Intent |
| --- | --- | --- |
| Read data | `findByTenantId(...)` | Find objects matching criteria |
| Existence check | `existsByTenantIdAndEmail(...)` | Check whether any matching result exists |
| Count | `countByTenantIdAndActiveTrue(...)` | Count matching results |
| Combining conditions | `findByTenantIdAndLastName(...)` | Combine properties using `And` or `Or` |
| Comparison | `findByCreatedAtAfter(...)` | Compare against a point in time |
| String | `findByLastNameStartingWith(...)` | Search by prefix |
| Case-insensitive | `findByEmailIgnoreCase(...)` | Request case-insensitive comparison |
| Static ordering | `findByTenantIdOrderByLastNameAsc(...)` | Fix the sort order in the method name |
| Limiting | `findTop5ByTenantIdOrderByCreatedAtDesc(...)` | Retrieve only the first few results |

This table describes common semantics in Spring Data; always verify your store's capabilities before applying them. String matching behavior, `null` handling, collation, and performance cannot be inferred solely from the keyword name.

### 6.2. Parameters Follow the Condition Parts

```java
List<Customer> findByTenantIdAndCreatedAtBetween(
        String tenantId, Instant from, Instant to);
```

`TenantId` takes one parameter. `Between` requires two boundary values. You must supply the exact count and types of parameters matching the properties and operators.

Examples using `List` and `Instant` require the corresponding Java imports when placed in source code. Whether time bounds are inclusive and what storage precision is used must be confirmed per store; for business time ranges, clarify whether you need a closed or half-open interval before choosing the expression.

### 6.3. Nested Property Paths

If `Customer` has `address.zipCode`, a name like the following can express the nested path:

```java
List<Customer> findByAddress_ZipCode(String zipCode);
```

The `_` character delimits the traversal point across nested properties, helping resolve situations where a compound name could be parsed in multiple ways. For example, a domain having both `addressZip` and `address` can make a long name without a delimiter hard to read and hard to resolve as intended.

The delimiter only expresses the path. Whether the store supports querying along that path, requires a join, or accesses a nested document is a separate concern.

### 6.4. Be Careful When Mixing `And` and `Or`

The following example easily produces an unintended data scope:

```java
List<Customer> findByTenantIdAndEmailOrLastName(
        String tenantId, String email, String lastName);
```

The condition structure is interpreted as `Or` groups, where each group contains `And` parts, corresponding to:

```text
(tenantId = ? AND email = ?) OR lastName = ?
```

It does not mean:

```text
 tenantId = ? AND (email = ? OR lastName = ?)
```

In multi-tenant data, the `lastName` branch in the first expression is not restricted by `tenantId`. When you need explicit parentheses or dynamic conditions, a declared query or custom implementation is usually easier to verify. Avoid stretching method names to the point where readers have to guess the logic.

## 7. Reserved Methods: The Case of `findById`

Base repository methods such as `findById`, `existsById`, and `deleteById` have dedicated semantics for the aggregate identifier. You should not mechanically apply derived-query name-parsing rules to those signatures.

Suppose an entity has two properties:

```text
pk: Long     ← property mapped as the identifier
id: String   ← regular business code
```

The repository can declare:

```java
interface AccountRepository extends CrudRepository<Account, Long> {

    Optional<Account> findAccountById(String id);
}
```

In this case:

- `findById(Long value)` inherited from `CrudRepository` looks up by the `pk` identifier.
- `findAccountById(String value)` is a query method name with the descriptive subject `Account` before `By`; its condition targets the regular property `id`.

This example assumes the store supports the corresponding derived query. The mapping marking `pk` as the identifier must be configured properly for the store.

In this example, `Account` in the method name is a descriptive part of the name; the domain type is still determined by the repository declaration. Adding a word to the method name does not switch the repository to querying a different aggregate.

## 8. Declared Queries Depend on the Store Module

Spring Data Commons does not provide a single `@Query` annotation with the same syntax across all stores. You need to look at both the package import and the query language.

### 8.1. Spring Data JPA-Specific Example

```java
import java.util.Optional;

import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.query.Param;

interface JpaCustomerRepository
        extends CrudRepository<Customer, Long> {

    @Query("""
        select c from Customer c
        where c.tenantId = :tenantId
          and lower(c.email) = lower(:email)
        """)
    Optional<Customer> lookupCustomer(
            @Param("tenantId") String tenantId,
            @Param("email") String email);
}
```

This is JPA JPQL. `Customer` in the query is the entity name, while `tenantId` and `email` are entity properties. The example assumes an entity named `Customer` and its corresponding mappings already exist.

The name `lookupCustomer` does not need to express all the conditions because the query is already declared. The method requires a strategy that uses declared queries, such as `USE_DECLARED_QUERY` or `CREATE_IF_NOT_FOUND`. Do not configure `CREATE` and expect this `@Query` to be used as the execution source.

Here, `@Param` explicitly links the names in the query to the Java parameters. It keeps the example independent of whether the compiler preserves parameter names.

### 8.2. Spring Data MongoDB-Specific Example

```java
import java.util.List;

import org.springframework.data.mongodb.repository.Query;
import org.springframework.data.repository.CrudRepository;

interface MongoCustomerRepository
        extends CrudRepository<Customer, Long> {

    @Query("{ 'tenantId': ?0, 'active': true }")
    List<Customer> loadActiveCustomers(String tenantId);
}
```

This is a query using the MongoDB repository mechanism; `?0` references the first method parameter. It is not JPQL and must not be copied as-is into a JPA repository.

The two repositories above are two independent illustrative options, not a configuration requiring simultaneous registration for the same domain type. If an application uses multiple Spring Data modules, repository and mapping partitioning must be configured explicitly.

### 8.3. Named Queries and Precedence

Some modules support named queries and conventions for locating them based on the domain type, method name, or configuration. Some modules also define specific precedence rules when both a named query and a method annotation are present.

`QueryLookupStrategy` answers whether to look up a declared query and whether to fall back to the method name. The exact lookup order among declared query sources is decided by the store module; do not infer a universal order from Commons alone.

## 9. Configuring the Strategy Where Repositories Are Enabled

JPA-specific example:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;
import org.springframework.data.repository.query.QueryLookupStrategy;

@Configuration
@EnableJpaRepositories(
        basePackages = "example.customer",
        queryLookupStrategy =
                QueryLookupStrategy.Key.CREATE_IF_NOT_FOUND
)
class CustomerRepositoryConfiguration {
}
```

`queryLookupStrategy` applies to the group of repositories configured here. Other modules use their corresponding annotations or configuration mechanisms; do not use `@EnableJpaRepositories` to enable MongoDB repositories.

This example only shows selecting the strategy. The application still needs JPA dependencies, entity mappings, persistence configuration, and an appropriate connection. In an application with repository auto-configuration already active, integrate explicit configuration intentionally to avoid duplicate registration.

An important consequence of `CREATE_IF_NOT_FOUND`: if you remove a declared query while the method name remains a valid derived query, the repository may still initialize using the derived query. Semantics can change without any missing-query error. When switching between the two declaration styles, verify the intended behavior with data capable of distinguishing them.

## 10. Return Types and Special Parameters Affect Execution

### 10.1. Choosing a Return Type by Data Contract

| Declaration | Caller Contract to Understand |
| --- | --- |
| `Optional<Customer>` | Expects at most one result; absence of a result is represented by `Optional.empty()` |
| `List<Customer>` | A collection of results; does not inherently include total page metadata |
| `Page<Customer>` | One page of data plus total element/page counts; usually incurs a count calculation cost |
| `Slice<Customer>` | A slice of data with information on whether a next slice exists; does not require a total count like `Page` |
| `boolean` with `existsBy...` | Existence check |
| `long` with `countBy...` | Result count |

The set of supported return types also depends on the store and whether the access model is synchronous or reactive. Do not assume every repository supports every type in the table.

`Optional` does not automatically add a single-result limit and does not fix duplicate data. For a query expecting a single result where multiple results actually exist, the repository may throw an incorrect result size error rather than arbitrarily picking one record.

If business rules require email uniqueness within a tenant, add an appropriate constraint in the data store, taking into account email normalization and comparison rules. Running an `existsBy...` check before `save` does not by itself prevent two concurrent requests from writing duplicate data.

### 10.2. `Pageable` and `Sort` Are Not Regular Conditions

```java
Page<Customer> findByTenantId(
        String tenantId, Pageable pageable);

List<Customer> findByTenantIdAndActiveTrue(
        String tenantId, Sort sort);
```

`tenantId` is bound to the condition. `Pageable` and `Sort` are special parameters used to control paging and ordering; the method name does not need artificial properties such as `Pageable` or `Sort` after `By`.

Example of creating a page request:

```java
Pageable pageable = PageRequest.of(
        0,
        20,
        Sort.by(
                Sort.Order.desc("createdAt"),
                Sort.Order.desc("id")
        )
);

Page<Customer> page = repository.findByTenantId("tenant-a", pageable);
```

This example requires importing `PageRequest`, `Pageable`, `Page`, and `Sort` from `org.springframework.data.domain`. The page index here starts at `0`; the value `20` is the page size.

Property names in `Sort` must match the domain and the store's querying capabilities. You do not need to add a separate `Sort` parameter when ordering is already passed via `Pageable`.

Pagination does not replace authorization or tenant filtering conditions. In the example, the data scope comes from the `tenantId` condition; `Pageable` only describes how to take a portion of results within that scope.

### 10.3. Projections Change the Result Shape

```java
interface CustomerSummary {
    String getEmail();
    String getLastName();
}

interface CustomerReadRepository extends Repository<Customer, Long> {

    List<CustomerSummary> findByTenantIdAndActiveTrue(
            String tenantId, Sort sort);
}
```

This example requires importing `Repository`, `Sort`, and `List`. When the store supports this interface projection style, the return type describes the properties the caller needs to receive.

Projections do not change the meaning of conditions in the method name. Nor should you assume that returning a projection guarantees the backend reads only those exact two fields; query optimization capabilities depend on the projection type and the store.

## 11. Choosing an Approach for Real-World Scenarios

| Scenario | Recommended Approach | Reason |
| --- | --- | --- |
| Find by tenant and email | Derived query | Short conditions, easy to read directly in the name |
| Get a tenant's five newest customers | Derived query with limit and ordering, if supported by the store | Clear intent and few conditions |
| Conditions needing parentheses, multiple `Or` branches, joins, or aggregations | Declared query or store query API | Needs clearer logic expression than a method name provides |
| Many optional filters | Custom fragment or dynamic query abstraction supported by the store | Avoids method name explosion |
| Integration with backend-specific APIs | Custom fragment | Needs full programmatic control over data access |
| Only need to check existence | `existsBy...` if supported by the store | Contract directly expresses the caller's need |
| Only need to know if more data follows | `Slice` if suitable and supported | Avoids requesting an unnecessary total element count |

Query by Example is also an option in stores supporting `QueryByExampleExecutor`, especially when an example object and matching rules fit the problem. It has its own contract; it is not a fourth value of `QueryLookupStrategy`.

Similarly, auditing records metadata such as creator or creation time. It does not determine whether a repository uses derived or declared queries. If a query relies on an audit field such as `createdAt`, that field must be properly mapped and populated before you can expect accurate results.

## 12. Identifying Errors by the Right Layer

| Symptom | Layer to Check First | Diagnostic Questions |
| --- | --- | --- |
| Property not found during repository initialization | Derived query parsing | Does the property name exist on the domain? Was a column name confused with a Java name? |
| Missing declared query | Lookup strategy | Is `USE_DECLARED_QUERY` enabled? Is the declaration source recognized by the store? |
| Query has syntax error | Declared query and store language | Is this JPQL, SQL, or a MongoDB query? Is `@Query` imported from the right module? |
| Wrong parameter count or types | Signature and binding | How many values does the operator need? Were special parameters handled correctly? |
| Fragment method parsed as a query name | Repository composition | Was the custom implementation discovered and wired into the repository? |
| Multiple results in a method returning `Optional` | Result contract and data | Is the condition truly unique? Does the data store enforce a corresponding constraint? |
| Results leaked across tenants | Condition logic | Is any `Or` branch outside the tenant condition? |
| Query is correct but slow | Backend, indexes, and execution plan | Are the conditions, sorting, and count supported by appropriate indexes? |

A valid query method name does not guarantee a fast query. For example, case-insensitive email lookup can interact differently with collations, normalization expressions, and indexes across backends. Always evaluate with the actual store's tools and data.

When verifying a query method, pick data cases capable of exposing semantic bugs: two tenants sharing the same customer last name, emails differing in case, multiple records with the same creation timestamp, empty results, and multiple results. These cases are more valuable than merely checking that the repository initializes.

## 13. Self-Check Exercises

### Exercise 1: Predicting the Implementation Source

A repository extends `CrudRepository<Customer, Long>` and has a method `findByTenantId(String tenantId)` with no annotations.

- Where does `save(...)` get its implementation from?
- How will `findByTenantId(...)` behave under each strategy?

**Answer Hint:** `save(...)` uses the base repository. With a supporting store, `CREATE` derives the query from the name; `CREATE_IF_NOT_FOUND` looks for a declaration first and derives from the name if none is found; `USE_DECLARED_QUERY` fails when no matching declared query exists.

### Exercise 2: Distinguishing a Missing Declaration from a Malformed One

A repository uses `CREATE_IF_NOT_FOUND`. A query method has a query annotation, but the query has a syntax error. Should you expect the repository to ignore the annotation and fall back to parsing the method name?

**Answer Hint:** No. Fallback applies when no declared query is found, not as a mechanism to mask errors in an already-declared query. Fix the syntax, binding, or deliberately choose another implementation approach.

### Exercise 3: Checking Tenant Scope

The requirement is to find customers belonging to a tenant where either their email or last name matches the input. Does the name `findByTenantIdAndEmailOrLastName(...)` satisfy this correctly?

**Answer Hint:** No. The name expresses `(tenantId AND email) OR lastName`, so the last-name branch can return data from outside the tenant. You need to express `tenantId AND (email OR lastName)` clearly in a way supported by the store.

### Exercise 4: Choosing a Result Contract

A screen displays at most twenty customers and a "Next" button, without showing the total number of pages. Are you forced to return `Page<Customer>`?

**Answer Hint:** No. You can consider `Slice<Customer>` with `Pageable` if the store supports it and this contract meets the requirement. Changing the return type should be accompanied by checking the actual query and next-page handling.

## Conclusion

To understand a repository method, first determine whether it already has an implementation from the base repository, a fragment, or a `default` body. For a query method, proceed to identify the lookup strategy, query source, parameter binding, and result contract. Then cross-check all of these against the capabilities of your specific store module.

This reading approach helps you explain why a method works without writing an implementation, why a valid name still fails under `USE_DECLARED_QUERY`, and why the same Commons abstractions still call for different choices across JPA, MongoDB, or another type of data store.
