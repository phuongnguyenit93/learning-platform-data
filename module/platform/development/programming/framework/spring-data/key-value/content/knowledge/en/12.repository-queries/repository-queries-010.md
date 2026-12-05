# Role of PredicateQueryCreator and Differences from SpelQueryCreator

## Context

Spring Data KeyValue supports queries derived from repository method names. When you declare `findByEmail`, `findByAgeGreaterThan`, or `findByEmailAndActiveTrue`, Spring Data parses the method name into conditions and translates them into a `KeyValueQuery` for the query engine to execute against the keyspace.

Two components commonly referenced in this process are `PredicateQueryCreator` and `SpelQueryCreator`. Both create queries from `PartTree` and method parameters, but they represent conditions in two different ways:

- `PredicateQueryCreator` creates a `KeyValueQuery` containing a `java.util.function.Predicate`.
- `SpelQueryCreator` creates a `KeyValueQuery` containing a `SpelExpression`.

This difference brings distinct query engines, property access mechanisms, and configuration requirements. For current Map repositories, `PredicateQueryCreator` is the default. `SpelQueryCreator` remains a configurable option when an application needs to preserve or intentionally use SpEL-based execution.

The `SPRING_DATA_KEY_VALUE` module provides practice with entities, keyspaces, `KeyValueTemplate`, repositories, queries, and adapters. This lesson focuses on the role of the query creator, how it coordinates with the query engine, and what to check when choosing or switching between Predicate and SpEL.

## 1. How Is a Repository Method Converted into a Query?

Example `Customer` entity:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String email;
    private int age;
    private boolean active;

    protected Customer() {
    }

    public Customer(String id, String email, int age, boolean active) {
        this.id = id;
        this.email = email;
        this.age = age;
        this.active = active;
    }

    public String getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }

    public int getAge() {
        return age;
    }

    public boolean isActive() {
        return active;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public void setAge(int age) {
        this.age = age;
    }

    public void setActive(boolean active) {
        this.active = active;
    }
}
```

Repository declaring search methods:

```java
import java.util.List;
import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, String> {

    List<Customer> findByEmail(String email);

    List<Customer> findByAgeGreaterThan(int minimumAge);

    List<Customer> findByEmailAndActiveTrue(String email);
}
```

When Spring Data initializes the repository, the query derivation infrastructure parses the part of the method name after `By` into a `PartTree`. `PartTree` describes properties, operators, and how conditions are combined. `ParameterAccessor` supplies the argument values passed when the method is called. The query creator uses these two inputs to build a `KeyValueQuery`.

For example, `findByEmailAndActiveTrue` is parsed into a condition comparing the `email` property with the parameter, combined with the condition that the `active` property is `true`. The method name describes the search intent; the query creator decides how to represent that condition for the query engine.

## 2. Distinguishing QueryCreator and QueryEngine

These two components have distinct responsibilities:

| Component | Responsibility | Inputs and Outputs |
| --- | --- | --- |
| `PartTree` | Describes the condition structure parsed from the repository method name | Method name → `Part` items, `And`/`Or` groups, sort |
| `ParameterAccessor` | Supplies the argument values of the query method | Arguments at method call → iterator/parameter values |
| `QueryCreator` | Converts `PartTree` and parameters into typed criteria | `PartTree` + `ParameterAccessor` → `KeyValueQuery` |
| `QueryEngine` | Executes criteria and sorting against a keyspace via an adapter | Criteria + sort + keyspace → results or count |
| `KeyValueAdapter` | Provides operations against a concrete store | Reads values in the keyspace and supplies data to the engine |

The query creator does not directly read a Map or database. The query engine does not parse repository method names. Both sides must agree on the same criteria type: the engine must understand the criteria produced by the creator.

```mermaid
flowchart TD
    A[Repository method] --> B[PartTree]
    A --> C[ParameterAccessor]
    B --> D[QueryCreator]
    C --> D
    D --> E[KeyValueQuery]
    E --> F[QueryEngine]
    F --> G[KeyValueAdapter]
    G --> H[Keyspace and values]
    H --> I[Query results]
```

## 3. How Does PredicateQueryCreator Work?

`PredicateQueryCreator` extends `AbstractQueryCreator` and builds a `KeyValueQuery` based on `Predicate<?>`. Each condition in `PartTree` is turned into a predicate; `And` conditions are combined with `Predicate.and`, and `Or` branches are combined with `Predicate.or`.

Repository example:

```java
List<Customer> findByEmailAndActiveTrue(String email);
```

Conceptually, the creator produces an equivalent condition:

```java
Predicate<Customer> criteria = customer ->
        email.equals(customer.getEmail()) && customer.isActive();
```

This is a logical representation for understanding the query's meaning, not code the application must write itself or Spring Data's exact internal implementation. `PredicateQueryCreator` builds criteria from property metadata and actual parameter values.

`PredicateQueryEngine` is the matching engine. It accepts `Predicate<?>`, a comparator for sorting, offset, row count, and keyspace, then executes the query against `KeyValueAdapter`. `Predicate` represents conditions via a Java API rather than a SpEL expression string.

### Characteristics of Predicate

- Conditions are represented by `Predicate` objects, composable with `and` and `or` logic.
- Search values come from the repository method's `ParameterAccessor`.
- No SpEL string needs to be constructed to describe each derived condition.
- The query engine must support `Predicate`-typed criteria.
- Query capabilities still depend on the adapter. With the Map adapter, evaluating a predicate may have to scan values in the keyspace; a predicate does not automatically create an index.

`Predicate` is a Java interface, not an SQL query or a native command sent to a database. Using `Predicate` does not mean the query executes server-side or is optimized by an index.

## 4. How Does SpelQueryCreator Work?

`SpelQueryCreator` also takes `PartTree` and `ParameterAccessor`, but creates a `KeyValueQuery<SpelExpression>`. The creator translates property paths, operators, and parameters into a SpEL expression. That expression is parsed into a `SpelExpression` for the engine to execute.

Repository example:

```java
List<Customer> findByAgeGreaterThan(int minimumAge);
```

The generated expression has semantics equivalent to `age > parameter_value`. The creator uses parameter values from `ParameterAccessor` to construct the criteria. The application still invokes the repository method normally; it does not concatenate property names and inputs into a SpEL string manually.

`SpelQueryEngine` is the matching engine. The criteria are passed via `SpelCriteria`, an object holding a `SpelExpression` and an `EvaluationContext`, and the engine evaluates the expression against values in the keyspace. This approach uses Spring Framework's expression evaluation mechanism.

### Characteristics of SpEL

- Criteria is a `SpelExpression`, not a `Predicate<?>`.
- `SpelCriteria` carries the expression along with an `EvaluationContext` to the query processor.
- Property reading relies on SpEL's property access mechanism.
- When querying or sorting properties with SpEL, Spring Data KeyValue documentation requires entities to have appropriate getters and setters.
- SpEL supports flexible expression representation, but requires care with syntax, data types, and evaluation context.

Do not confuse `SpelQueryCreator` with accepting an arbitrary SpEL string from a client. This creator still starts from the repository method name and declared parameters. The risk of injecting raw input into an expression typically arises when manually constructing a `KeyValueQuery<String>` or an uncontrolled dynamic expression.

## 5. Comparing the Two Query Creators

| Criterion | `PredicateQueryCreator` | `SpelQueryCreator` |
| --- | --- | --- |
| Criteria type | `Predicate<?>` | `SpelExpression` |
| Matching query engine | `PredicateQueryEngine` | `SpelQueryEngine` |
| Combining conditions | Combines Predicates with `and`/`or` | Builds SpEL expressions from `PartTree` parts |
| Parameter values | Used when constructing predicates | Used when constructing expressions from `PartTree` |
| Property access | Via Predicate/query engine property path mechanism | Via SpEL property access mechanism |
| Sorting | Can use `SortAccessor` and `PropertyPathComparator` | Can use `SpelSortAccessor` and `SpelPropertyComparator` |
| Getters/setters | Depends on property path access and mapping | Documentation requires getters/setters when querying or sorting properties with SpEL |
| Things to note | Not a native query or automatic index | Requires proper management of SpEL expressions and evaluation context |

Both approaches share the same goal: converting a repository method name into criteria to retrieve data. They differ in how criteria are represented and which engine is responsible for evaluating them.

## 6. PredicateQueryCreator Is the Current Default for Map Repositories

In current Spring Data KeyValue versions, `@EnableMapRepositories` defaults to `PredicateQueryCreator`. The API documentation records this query creator starting from Spring Data KeyValue 3.3, and the `queryCreator` attribute of `@EnableMapRepositories` defaults to `PredicateQueryCreator` starting from 3.3.1.

A basic configuration can therefore stay simple:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories
class KeyValueRepositoryConfiguration {
}
```

With the default configuration, Spring Data uses a compatible pair of query creator and query engine for Map repositories. Whenever you replace one component manually, ensure the engine understands the criteria type produced by the creator.

Documentation from older Spring Data KeyValue branches previously described `SpelQueryCreator` as the default. Therefore, when reading older tutorials or upgrading versions, check the actual release train managed by Spring Boot instead of copying defaults from documentation for a different version.

## 7. Configuring SpelQueryCreator When Needed

If an application needs to retain SpEL-based query creation, configure both `SpelQueryCreator` and a `QueryEngineFactory` that creates the corresponding `SpelQueryEngine`.

Factory example:

```java
import org.springframework.data.keyvalue.core.QueryEngine;
import org.springframework.data.keyvalue.core.QueryEngineFactory;
import org.springframework.data.keyvalue.core.SpelQueryEngine;

public class SpelQueryEngineFactory implements QueryEngineFactory {

    @Override
    public QueryEngine<?, ?, ?> create() {
        return new SpelQueryEngine();
    }
}
```

Repository configuration declaration:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.repository.query.SpelQueryCreator;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(
        queryCreator = SpelQueryCreator.class,
        queryEngineFactory = SpelQueryEngineFactory.class
)
class SpelRepositoryConfiguration {
}
```

The factory in the example is a public class with a no-arg constructor so the configuration infrastructure can instantiate it. `QueryEngineFactory` also allows factories to accept a `SortAccessor` via constructor when sorting behavior needs customization.

Do not configure `SpelQueryCreator` alongside an engine that only handles `Predicate<?>`. Likewise, do not pass `Predicate<?>` into `SpelQueryEngine`. When changing the creator, change or confirm that the engine supports the exact `KeyValueQuery` type produced.

## 8. Repository QueryCreator vs. Direct Queries via KeyValueTemplate

`PredicateQueryCreator` and `SpelQueryCreator` are components that build derived queries from repository method names. Meanwhile, `KeyValueTemplate` lets the application construct a `KeyValueQuery` manually and pass it to `find`.

Example of querying directly with SpEL:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

public Iterable<Customer> findActiveCustomers(KeyValueOperations operations) {
    KeyValueQuery<String> query = new KeyValueQuery<>("active == true");
    return operations.find(query, Customer.class);
}
```

In this template flow, the criteria is an expression string, and the query engine configured on the adapter decides how to execute it. For the default template query engine configuration, KeyValue documentation describes `SpELQueryEngine` for direct SpEL queries.

Consequently, the fact that Map repositories now use `PredicateQueryCreator` does not mean every query executed through `KeyValueTemplate` automatically becomes a Predicate. Repository derivation and template queries are two different API paths, even though both go through `KeyValueOperations`, the adapter, and the query engine.

## 9. Differences in Sorting and Property Access

A query method can include a sort clause, for example:

```java
List<Customer> findByActiveTrueOrderByAgeDesc();
```

The query creator attaches sort information to `KeyValueQuery`. The query engine uses a `SortAccessor` to convert `Sort` into an appropriate comparator:

- The Predicate path can use `PropertyPathComparator`, which extracts values via `PropertyPath`.
- The SpEL path can use `SpelPropertyComparator`, which is based on `SpelExpression`.

When using SpEL, make sure entities have getters and setters as required by SpEL property access. With Predicate, make sure property paths are valid according to entity metadata and the query engine's access mechanism. Do not assume both engines behave identically with nested properties, null values, data types, or sorting.

Sorting on the Map adapter typically compares values in memory. It does not automatically create indexes or maintain insertion order on writes. Test with realistic data and confirm that the configured adapter supports the required property paths and sort directions.

## 10. Operators and Compatibility

Repository method names are parsed into `Part` objects according to Spring Data Commons rules. However, whether each kind of `Part` can be executed still depends on the configured query creator and query engine.

Common examples:

| Repository method | Condition meaning |
| --- | --- |
| `findByEmail(String email)` | Property `email` equals parameter |
| `findByAgeGreaterThan(int age)` | Property `age` greater than parameter |
| `findByEmailAndActiveTrue(String email)` | Email matches and active is true |

The table above illustrates query method syntax; it does not replace verifying operators on your specific version and engine. Certain operators, ignore-case handling, null handling, or property paths may behave differently between creators. When switching engines, test each critical method instead of only checking that the repository initializes successfully.

## 11. Performance and Execution Limitations

Both Predicate and SpEL are criteria evaluated by the query engine over data in the keyspace. With the Map adapter, property-based queries typically have to iterate through values and evaluate conditions in memory. Therefore:

- Predicate is not automatically faster than SpEL across all workloads.
- SpEL incurs expression parsing/evaluation overhead; Spring Data KeyValue documentation recommends considering compiled SpEL expressions when using SpEL.
- Sorting may require scanning and sorting results in memory.
- Neither `PredicateQueryEngine` nor `SpelQueryEngine` automatically adds indexes to a Map store.
- Other adapters may provide their own query engines to translate criteria into native queries or backend query capabilities.

Measure performance against the actual adapter, with entity counts, property path depths, filter conditions, and sorts close to your application's workload. Do not pick a creator based solely on its name or assume Predicate is always backend-optimized.

## 12. Parameter Handling Safety

With repository-derived queries, method parameters are supplied through `ParameterAccessor`; the query creator uses those values to construct criteria. This is a much safer flow than accepting an arbitrary expression string from an HTTP request.

If using direct SpEL queries via `KeyValueTemplate`, do not concatenate untrusted input into query text:

```java
// Avoid: input is injected directly into the expression.
String expression = "email == '" + emailFromRequest + "'";
KeyValueQuery<String> query = new KeyValueQuery<>(expression);
```

Prefer parameterized repository methods or a query API with a value-binding mechanism supported by the version in use. Do not assume `KeyValueQuery` has SQL-style placeholders unless the API provides that contract. In addition, restrict which properties, operators, and sorts clients are allowed to select.

A distinction to keep in mind: `SpelQueryCreator` builds SpEL from `PartTree` and method parameters; this is not the same as manually concatenating SpEL strings from arbitrary input. Even so, still test boundary values and entity property access.

## 13. Process for Selecting and Testing QueryCreator

When building repositories, you can follow this process:

1. Identify the Spring Data KeyValue version used by your project's dependency management.
2. Check the default query creator of `@EnableMapRepositories` in that version.
3. List the repository methods and `Part` types in use.
4. Select a compatible query creator / query engine pair.
5. Verify required property access, getters/setters, and nested paths.
6. Write tests for each operator, null values, data types, `And`/`Or`, and sorting.
7. Measure performance with realistic value counts if queries run on the Map adapter.
8. When upgrading or changing creators, re-run the query test suite to catch semantic differences.

Repository testing example:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class CustomerRepositoryQueryTest {

    @Autowired
    private CustomerRepository customers;

    @Test
    void derivesPredicateFromEmailAndActiveParts() {
        customers.save(new Customer(
                "customer-1", "an@example.com", 25, true));
        customers.save(new Customer(
                "customer-2", "an@example.com", 30, false));
        customers.save(new Customer(
                "customer-3", "binh@example.com", 28, true));

        List<Customer> result =
                customers.findByEmailAndActiveTrue("an@example.com");

        assertThat(result).extracting(Customer::getId)
                .containsExactly("customer-1");
    }
}
```

The example assumes the test context has Map repositories enabled and uses the `Customer` entity and repository from earlier sections. In real projects, isolate stores across tests or use distinct IDs so tests do not depend on execution order.

## Conclusion

`PredicateQueryCreator` and `SpelQueryCreator` both convert `PartTree` and repository parameters into `KeyValueQuery`, but they produce different criteria. The Predicate creator produces `Predicate<?>` for `PredicateQueryEngine` to execute; the SpEL creator produces `SpelExpression` for `SpelQueryEngine` to evaluate via `SpelCriteria` and `EvaluationContext`.

For current Map repositories, `PredicateQueryCreator` is the default starting from Spring Data KeyValue 3.3.1. `SpelQueryCreator` can still be configured, but must be paired with a query engine that understands SpEL criteria. Distinguish repository query derivation from direct SpEL queries via `KeyValueTemplate`, and verify operators, property access, sorting, and performance on the actual adapter.

## References

- [Spring Data KeyValue — Map Repositories](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/repository/map-repositories.html)
- [PredicateQueryCreator API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/repository/query/PredicateQueryCreator.html)
- [SpelQueryCreator API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/repository/query/SpelQueryCreator.html)
- [PredicateQueryEngine API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/PredicateQueryEngine.html)
- [SpelQueryEngine API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/SpelQueryEngine.html)
- [EnableMapRepositories API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/map/repository/config/EnableMapRepositories.html)
