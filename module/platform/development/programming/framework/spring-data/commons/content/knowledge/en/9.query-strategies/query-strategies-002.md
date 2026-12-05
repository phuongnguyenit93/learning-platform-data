# `CREATE`, `USE_DECLARED_QUERY`, and `CREATE_IF_NOT_FOUND`

A query method in a repository can be executed from the method name or from a declared query definition. When both options can apply, the framework needs a policy to decide which source to look up first and what to do if no matching definition is found. That policy is the **query lookup strategy**.

In the **Query Strategies** chapter of Spring Data Commons (`SPRING_DATA_COMMONS`), this lesson distinguishes the three values `CREATE`, `USE_DECLARED_QUERY`, and `CREATE_IF_NOT_FOUND`. The goal is to predict which query source gets selected, avoid misunderstandings around fallback, and know when a configuration change can alter repository behavior.

Concrete examples use Spring Data JPA with Jakarta Persistence. Commons provides the strategy abstraction; the store module determines which query sources and capabilities are supported. Do not infer that every module supports all three strategies or the same declared query format.

## 1. A Strategy Selects a Query Definition, Not Records

Consider the method:

```java
List<Book> findByStatusOrderByTitleAsc(BookStatus status);
```

There are two conceivable execution sources:

```text
Source A: parse the method name
          -> filter by status, sort by title ascending

Source B: a declared query definition
          -> e.g., JPQL, named query, or a module-supported source
```

The query lookup strategy determines how the definition source for a query method is resolved. It does not mean "run query A, and if it returns no records, run B."

Distinguish three situations:

| Situation | Meaning |
| --- | --- |
| No declared query definition found | There is no matching declared source to execute the method. |
| A valid query exists but returns an empty list | The query ran and no data matched. |
| A declaration was found, but the declaration or query operation has an error | There is a source whose error must be handled, not simply a missing definition. |

The word "lookup" in this lesson refers to finding how a query method should be executed. It is not a promise about the number of database round-trips per method call.

## 2. Scope: Which Methods Need Query Resolution

A repository has multiple execution paths:

```java
public interface BookRepository extends CrudRepository<Book, Long> {

    List<Book> findByStatusOrderByTitleAsc(BookStatus status);

    default Book requireById(Long id) {
        return findById(id).orElseThrow();
    }
}
```

- `save`, `findById`, `count`, and standard CRUD signatures have base implementations provided by the module.
- `requireById` has the Java body of a default method.
- `findByStatusOrderByTitleAsc` is a query method that requires the module to provide an appropriate query.

A strategy does not require developers to write `@Query` for every CRUD operation when choosing `USE_DECLARED_QUERY`. Nor does it parse the name of every default method or replace the Java body of a properly wired fragment.

A default method or fragment may still call a query method. In that case, the strategy still governs the inner query method, while the outer method's body remains the code you provided.

Executor operations such as Query by Example, if supported by the module, have their own way of receiving criteria via `Example` and matchers. Do not equate them with strategy-based method name parsing.

## 3. `CREATE`: Deriving the Query from the Method Name

### 3.1. How It Works

`CREATE` instructs the module to build a query from the query method name according to supported rules.

```text
Query method
    -> parse name and parameters
    -> resolve model properties
    -> create store-specific query
```

With the example:

```java
List<Book> findByStatusOrderByTitleAsc(BookStatus status);
```

the filter condition comes from `Status`, while `OrderByTitleAsc` describes the ordering. `Book` must have the corresponding properties and the module must support that expression.

`CREATE` does not mean creating a table, creating a collection, or creating a new entity. Nor is it synonymous with `save`: the strategy is resolving a query definition, not choosing insert or update operations.

### 3.2. Does Not Use a Declared Query as a Substitute

In the illustrative JPA setup, `CREATE` takes the name-derivation path rather than selecting a `@Query` string as the query source. If a method has both a valid derived name and a `@Query` with different conditions, choosing `CREATE` can produce results different from what someone reading only the annotation expects.

Example of a declared option:

```java
@Query("select b from Book b "
    + "where b.status = :status and b.archived = false "
    + "order by b.title asc")
List<Book> findByStatusOrderByTitleAsc(@Param("status") BookStatus status);
```

The method name only describes `status` and `title` ordering. The `archived = false` condition lives only in the JPQL declaration. When using `CREATE` in this JPA example, do not assume that extra condition automatically participates in the name-derived query.

That does not mean all other annotations or metadata are ignored. The point here is which source is used to resolve the query method definition.

### 3.3. When the Name Cannot Be Used to Derive a Query

A method with a name like the following can be valid thanks to a declared query:

```java
@Query("select b from Book b where b.status = :status and b.archived = false")
List<Book> loadVisibleBooks(@Param("status") BookStatus status);
```

However, the name `loadVisibleBooks` does not express conditions under the derived query rules used in this example. Switching the entire repository group to `CREATE` does not mean the annotation continues to rescue this method. The infrastructure may fail to build a query from the name and report an error.

Choosing `CREATE` fits when a group of query methods is designed around method names and the module's supported capabilities. Do not switch strategies merely hoping to "prefer a faster path" without checking every query method in the group.

## 4. `USE_DECLARED_QUERY`: Requires a Declared Query

### 4.1. How It Works

`USE_DECLARED_QUERY` looks for a matching declared query definition. If none is found, it does not fall back to deriving a query from the method name.

```text
Query method
    -> look up declared definition per module
        -> present: use that definition
        -> absent: report query resolution error
```

Even a name like `findByStatusOrderByTitleAsc`, which looks completely valid for a derived query, is not enough if the strategy requires a declared query and no declaration source is found.

### 4.2. Declared Means More Than Just `@Query`

In JPA, sources such as query annotations and named queries can participate according to the module's mechanism. Therefore:

```text
No @Query on the method
    does not mean
No declared query exists for that method
```

When a project uses named queries, you must check the corresponding named query sources before concluding that a method is running by name.

Also, do not treat `@Query` as a single universal Commons annotation across all stores. JPA and MongoDB have annotations with the same short name, but different packages and query languages.

### 4.3. What Does This Policy Guarantee?

It helps enforce that query methods within scope must have a declaration source found by the module. It does not by itself prove that:

- The declared query reflects the intended business logic.
- Every required filter constraint has been written.
- The query performs well or uses the right indexes.
- The SQL or store language has been fully verified against the target environment.

It is a policy for selecting the query source and handling missing definitions, not a replacement for query testing.

## 5. `CREATE_IF_NOT_FOUND`: Look Up Declared First, Derive When Missing

### 5.1. How It Works

`CREATE_IF_NOT_FOUND` combines both paths:

```mermaid
flowchart TD
    METHOD[Query method] --> LOOKUP[Look up declared query]
    LOOKUP --> FOUND[Matching definition found]
    LOOKUP --> MISSING[No matching definition]
    FOUND --> USE[Use declared path]
    MISSING --> DERIVE[Derive query from name]
    DERIVE --> VALID[Valid for model and module]
    DERIVE --> ERROR[Cannot derive query]
```

This is the default in the illustrative JPA configuration when no other strategy is set. It allows a repository to contain both name-based query methods and explicitly declared query methods.

### 5.2. Not Found Is Different from Found but Invalid

If a JPQL declaration was found but is invalid, `CREATE_IF_NOT_FOUND` does not mean the framework ignores the error and automatically runs a derived query instead.

```text
No declared query            -> can fall back to deriving from name.
Declared query has errors    -> handle error in declared path.
Declared query returns empty -> empty result, do not try another query.
```

This is crucial during diagnostics. Deleting a broken annotation can make the method switch to a derived query if the name happens to be valid. After the change, the application may start up, yet the executed query may differ from what the deleted annotation intended.

Do not treat the disappearance of startup errors as sufficient; verify the actual query and filtering conditions.

### 5.3. Adding a Declaration Can Also Change Behavior

If a method previously had no declared query, it may have been derived from its name. After adding `@Query` or a recognized named query, that same method under `CREATE_IF_NOT_FOUND` can switch to using the declared source.

This change happens without renaming the method. Therefore, when adding a query definition, check its impact on any methods it may match.

## 6. Comparing the Three Strategies Across Scenarios

The table below describes **independent** scenarios within the JPA scope of this lesson. Do not put all options into a single context and expect every strategy to initialize cleanly.

| Query Method Scenario | `CREATE` | `USE_DECLARED_QUERY` | `CREATE_IF_NOT_FOUND` |
| --- | --- | --- | --- |
| Valid derived name, no declared query | Derives from name. | Error due to missing declaration. | Derives from name after no declaration is found. |
| Valid derived name, valid `@Query` | Derives from name. | Uses declared query. | Uses declared query. |
| Name cannot express derived query, valid `@Query` | May fail to derive from name. | Uses declared query. | Uses declared query. |
| No declaration, name also cannot derive a query | Query creation error. | Error due to missing declaration. | Error after falling back to deriving from name. |

When named queries or other declared sources exist, evaluating the "has declared" column must account for those sources per module. Do not inspect only annotations on the interface before drawing a conclusion.

Each "error" entry in the table indicates failure to resolve or execute under the corresponding contract. The exact timing and exception type depend on the module, bootstrap, provider, and query type.

## 7. Configuring the Strategy for a Repository Group

With Spring Data JPA, you can configure it on the enabling annotation:

```java
package com.example.catalog.configuration;

import com.example.catalog.repository.CatalogRepositoryPackage;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;
import org.springframework.data.repository.query.QueryLookupStrategy;

@Configuration(proxyBeanMethods = false)
@EnableJpaRepositories(
    basePackageClasses = CatalogRepositoryPackage.class,
    queryLookupStrategy = QueryLookupStrategy.Key.CREATE_IF_NOT_FOUND
)
public class CatalogRepositoryConfiguration {
}
```

Marker:

```java
package com.example.catalog.repository;

public final class CatalogRepositoryPackage {
    private CatalogRepositoryPackage() {
    }
}
```

Change the key value to pick one of the other two policies:

```java
QueryLookupStrategy.Key.CREATE
QueryLookupStrategy.Key.USE_DECLARED_QUERY
```

Choose one effective configuration for the group in question. Do not create three classes scanning the same package just to "enable all three strategies"; that can cause overlapping registrations rather than a per-call selection mechanism.

The configuration must actually be loaded, the JPA module must be on the classpath, and persistence must be properly set up. The strategy does not scan entities, create a datasource, or provide a driver on its own.

If an application has repository groups with different policies, separate their configuration scopes cleanly. Do not let the same interface be scanned by multiple overlapping configurations with different strategies and rely on load order.
