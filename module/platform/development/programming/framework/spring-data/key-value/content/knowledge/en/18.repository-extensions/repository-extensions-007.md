# QuerydslKeyValueRepository: Integration Requirements and Version Support

## Background

Spring Data KeyValue can integrate Querydsl to build query conditions using a statically typed Java API. Instead of concatenating condition strings or writing numerous query methods for every filter combination, the application constructs a `Predicate` from the entity's properties and passes that predicate to the repository.

The name `QuerydslKeyValueRepository` still appears in documentation and APIs, but this class has been deprecated since Spring Data KeyValue 2.6. The replacement is `QuerydslKeyValuePredicateExecutor`, a repository fragment that implements `QuerydslPredicateExecutor` using `CollQuery`. Therefore, when integrating, distinguish the historical class name from the extension recommended in current versions.

The `SPRING_DATA_KEY_VALUE` module focuses on entities, keyspaces, `KeyValueTemplate`, repositories, and key-value storage adapters. This lesson covers the prerequisites for enabling Querydsl, how the repository factory attaches the executor, how to generate Q-types and Predicates, in-memory execution limitations, and version differences to keep in mind.

## 1. What Does Querydsl Provide?

Querydsl is a library for describing query conditions with a statically typed Java API. An annotation processor generates Q-type classes from the domain model. For example, a `Customer` entity can produce `QCustomer`, in which properties such as `email`, `age`, and `active` are represented by corresponding path types.

Predicates are built from those paths:

```java
QCustomer customer = QCustomer.customer;

Predicate predicate = customer.active.isTrue()
        .and(customer.age.goe(18));
```

This expression describes the condition of a customer who is active and aged 18 or older. The compiler can check property names and value types at compile time. When a property is renamed on the entity, the Q-type is regenerated and places using the old path can be caught immediately during the build.

Querydsl creates an object representing the condition; it does not decide on its own whether the backend executes the condition via SQL, native queries, or collection iteration. Execution depends on the specific Spring Data module and query executor.

## 2. Two API Classes to Distinguish

In Spring Data KeyValue, distinguish between the interface used on the repository and the KeyValue-specific supporting implementation:

| Component | Role |
| --- | --- |
| `QuerydslPredicateExecutor<T>` | Spring Data interface extended by a repository to accept Querydsl `Predicate`s |
| `QuerydslKeyValuePredicateExecutor<T>` | KeyValue repository fragment that evaluates predicates using `CollQuery` |
| `QuerydslKeyValueRepository<T, ID>` | Legacy implementation, deprecated since version 2.6 |
| `KeyValueRepositoryFactory` | Factory that creates repositories and attaches the Querydsl fragment when the repository interface uses Querydsl |

Normally, an application only needs to declare a repository interface extending `QuerydslPredicateExecutor<T>`. KeyValue's repository factory recognizes this interface and attaches the appropriate `QuerydslKeyValuePredicateExecutor` fragment. You do not need to subclass `QuerydslKeyValueRepository` yourself.

## 3. Integration Prerequisites

To use Querydsl with Spring Data KeyValue, prepare the following components:

1. **Spring Data KeyValue repository infrastructure:** enable the corresponding repositories, such as `@EnableMapRepositories` when using the Map adapter.
2. **Querydsl API:** dependency containing types such as `Predicate`, `Path`, `BooleanBuilder`, and Q-types.
3. **Querydsl Collections:** module providing `CollQuery`, used by the KeyValue executor to evaluate predicates against collections.
4. **Q-type generation:** configure the `querydsl-apt` annotation processor matching the project's version and annotation model.
5. **Entity path:** entities must have valid Q-types generated in a package importable by repository/service code.
6. **Compatible versions:** Spring Data KeyValue, Spring Data Commons, and Querydsl artifacts must belong to a compatible version set.

Example entity:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;
import com.querydsl.core.annotations.QueryEntity;

@QueryEntity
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
}
```

`@QueryEntity` marks the domain type so the Querydsl annotation processor generates a Q-type. Actual processor configuration depends on Maven/Gradle, the Querydsl version, and the annotation style the project uses. After running compilation/annotation processing, verify that the Q-type is generated in generated sources and included in the IDE/build tool's source set.

## 4. Declaring the Repository

The repository extends both the CRUD repository and the Querydsl executor:

```java
import org.springframework.data.querydsl.QuerydslPredicateExecutor;
import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, String>,
                QuerydslPredicateExecutor<Customer> {
}
```

For Map repositories, enable configuration:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackages = "com.example.customer.repository")
class KeyValueRepositoryConfiguration {
}
```

`basePackages` must point to the package containing the repository interface. When the repository factory processes `CustomerRepository`, it detects `QuerydslPredicateExecutor<Customer>` and adds the corresponding KeyValue fragment if the required Querydsl dependencies are present.

This integration happens at the repository factory layer. You do not need to declare `QuerydslKeyValuePredicateExecutor` directly in the repository interface's `extends` clause, nor should you register a duplicate executor bean manually unless you have special extension requirements.

## 5. Using Predicates with Q-types

Once Q-types are generated, you can construct conditions and pass them to the repository:

```java
import java.util.List;
import com.querydsl.core.types.Predicate;

public Iterable<Customer> findActiveAdults(CustomerRepository repository) {
    QCustomer customer = QCustomer.customer;

    Predicate predicate = customer.active.isTrue()
            .and(customer.age.goe(18));

    return repository.findAll(predicate);
}
```

`QuerydslPredicateExecutor.findAll(Predicate)` declares return type `Iterable<T>`, so the example keeps that type for compatibility with the interface the repository extends. In newer APIs, the KeyValue executor also implements `ListQuerydslPredicateExecutor`; if you want to call list-specific overloads, expose the corresponding list interface on the repository type and verify it exists in your version.

You can use the other methods of `QuerydslPredicateExecutor`:

| Method | Purpose |
| --- | --- |
| `findOne(predicate)` | Finds one matching entity, returning `Optional<T>` |
| `findAll(predicate)` | Retrieves entities matching the predicate |
| `findAll(predicate, sort)` | Retrieves results ordered with `Sort` |
| `findAll(predicate, orderSpecifiers...)` | Sorts with Querydsl `OrderSpecifier` when the repository exposes `ListQuerydslPredicateExecutor` |
| `findAll(predicate, pageable)` | Retrieves a page of results |
| `count(predicate)` | Counts entities matching the predicate |
| `exists(predicate)` | Checks whether any matching entity exists |

Not every version shares the same return types or the same set of overloads. Cross-check the Javadoc of `QuerydslPredicateExecutor`, `ListQuerydslPredicateExecutor`, and `QuerydslKeyValuePredicateExecutor` for your dependencies.

## 6. Combining Dynamic Filters with BooleanBuilder

A common scenario is a search screen allowing users to pick several optional filters. `BooleanBuilder` helps combine predicates conditionally:

```java
import com.querydsl.core.BooleanBuilder;

public Iterable<Customer> search(
        CustomerRepository repository,
        String email,
        Integer minimumAge,
        Boolean active) {

    QCustomer customer = QCustomer.customer;
    BooleanBuilder predicate = new BooleanBuilder();

    if (email != null && !email.isBlank()) {
        predicate.and(customer.email.equalsIgnoreCase(email));
    }

    if (minimumAge != null) {
        predicate.and(customer.age.goe(minimumAge));
    }

    if (active != null) {
        predicate.and(customer.active.eq(active));
    }

    return repository.findAll(predicate);
}
```

The example adds conditions only when parameters are supplied. If no conditions are present, `BooleanBuilder` holds no predicate yet; define your application's policy clearly for that case. You may reject empty queries, cap result counts, or allow finding all depending on the use case. Do not let an unfiltered request accidentally scan an entire large keyspace.

## 7. QuerydslKeyValuePredicateExecutor Executes via CollQuery

KeyValue's key difference lies in how predicates are executed. `QuerydslKeyValuePredicateExecutor` is documented as an executor applying `Predicate`s via `CollQuery`.

`CollQuery` is Querydsl Collections' query engine, operating over Java collections. Therefore, Querydsl KeyValue does not translate predicates into SQL for a database to execute. With the Map adapter, the executor evaluates the predicate against entities fetched from the KeyValue store in memory.

Consequences:

- Predicates have a type-safe API, but do not automatically create indexes on the Map.
- Filtering cost grows with the number of values evaluated in the keyspace.
- Sorting and pagination may require processing the result set in memory.
- `count` and `exists` remain predicate evaluations over the dataset, not guaranteed index lookups.
- Do not expect query pushdown or native optimizations like those of Querydsl JPA/SQL with their backends.

Querydsl KeyValue fits moderate datasets where statically typed dynamic conditions are desired or collection-style querying is needed. For large data volumes, queries needing indexes, complex joins, or strict latency, consider a backend with an appropriate query engine and indexing.

## 8. Comparing KeyValue Querydsl with Querydsl JPA/SQL

The predicate-building API may look similar, but the executor and execution site differ:

| Criterion | Querydsl KeyValue | Querydsl JPA/SQL |
| --- | --- | --- |
| Executor | `QuerydslKeyValuePredicateExecutor` | Executor provided by the JPA/SQL module |
| Evaluation mechanism | `CollQuery` over Java collections | Translates predicates into queries for the persistence provider/database |
| Database indexes | Does not automatically use database indexes | Can leverage indexes when query and schema align |
| Paging/sorting | Processed over the dataset managed by the executor | Can be pushed down to the database |
| Join scope | Does not automatically join across independent keyspaces | Supports joins per model and backend support |
| Use case | Map/in-memory stores or KeyValue operations on small datasets | Relational data or backends with corresponding query integration |

You cannot migrate a repository from JPA to KeyValue and assume Querydsl performance and semantics remain identical. Re-evaluate dataset size, sorting, paging, entity relationships, and adapter query capabilities.

## 9. Dependency and Q-type Generation Requirements

A build configuration needs the proper components:

| Component | Purpose | Notes |
| --- | --- | --- |
| `querydsl-core` | `Predicate`, path, and expression APIs | Usually pulled transitively by other Querydsl modules |
| `querydsl-collections` | `CollQuery` for running predicates on collections | Required for the CollQuery-based KeyValue executor |
| `querydsl-apt` | Annotation processor generating Q-types | Configured on compile-time/annotation processor path |
| Spring Data KeyValue | Repository factory and KeyValue executor | Use a version compatible with Spring Data Commons |

Example runtime dependency for Querydsl Collections when using the OpenFeign fork:

```xml
<dependency>
    <groupId>io.github.openfeign.querydsl</groupId>
    <artifactId>querydsl-collections</artifactId>
    <version>${querydsl.version}</version>
</dependency>
```

The `querydsl-apt` annotation processor must be configured in the Maven Compiler Plugin or Gradle's `annotationProcessor` configuration. The processor classifier depends on the annotation type and Querydsl version; choose the configuration matching your project's entity model. Do not declare the annotation processor as a regular runtime dependency.

Spring Data Commons notes that upstream Querydsl maintenance has slowed and the community maintains the OpenFeign fork under group ID `io.github.openfeign.querydsl`; Spring Data supports this fork on a best-effort basis. The fork preserves `com.querydsl.*` Java packages and artifact IDs while changing the group ID. Do not mix upstream `com.querydsl` and fork `io.github.openfeign.querydsl` artifacts in the same dependency graph without deliberate intent and compatibility testing.

## 10. Version Support

The name `QuerydslKeyValueRepository` can be confusing when reading older tutorials. Key API milestones to remember:

| Spring Data KeyValue Version | Status |
| --- | --- |
| Before 2.6 | `QuerydslKeyValueRepository` was the historical implementation used for Querydsl KeyValue integration; check the exact version's Javadoc for available APIs |
| Since 2.6 | `QuerydslKeyValuePredicateExecutor` was introduced; `QuerydslKeyValueRepository` was deprecated in favor of the new executor |
| Current 3.x and 4.x | The new executor continues in the API; the legacy repository class may still appear in Javadoc as deprecated |

Current Javadoc states that `QuerydslKeyValuePredicateExecutor` has been available since 2.6 and `QuerydslKeyValueRepository` has been deprecated since 2.6 in favor of this executor. Therefore, new code should rely on `QuerydslPredicateExecutor<T>` and let `KeyValueRepositoryFactory` attach the appropriate fragment.

Besides Spring Data milestones, verify Querydsl versions. That the OpenFeign fork changes the group ID and keeps the package API does not mean every Querydsl version works with every Spring Data release train. Use Spring Boot/Spring Data dependency management when available, review release notes, and compile/test with your project's JDK.

## 11. Conditions for the Repository Factory to Attach the Executor

`KeyValueRepositoryFactory` creates repository fragments based on repository metadata. Its Javadoc documents that the factory attaches `QuerydslKeyValuePredicateExecutor` when the repository interface uses Querydsl.

For this to happen, ensure:

- The repository is created by KeyValue repository infrastructure, not another factory.
- The repository interface extends `QuerydslPredicateExecutor<DomainType>`.
- The required Querydsl types are on the classpath.
- The entity path resolver can determine the Q-type for the domain type.
- The Q-type has been generated by the annotation processor and is on the source/classpath.
- Spring Data KeyValue and Querydsl versions are compatible.

If the repository only extends `CrudRepository`, the factory has no reason to attach the Querydsl fragment. If dependencies or Q-types are missing, errors may occur at compile time or during repository initialization, depending on what configuration is absent.

## 12. Sort and Pageable

The Querydsl executor supports `OrderSpecifier` and `Pageable` in versions providing those overloads:

```java
QCustomer customer = QCustomer.customer;

Iterable<Customer> newestAdults = repository.findAll(
        customer.age.goe(18),
        customer.email.asc());
```

This example assumes the repository exposes `ListQuerydslPredicateExecutor` to provide the overload taking `OrderSpecifier`. If the repository only declares `QuerydslPredicateExecutor`, use the `Sort` overload or expose the list interface appropriate for your version.

With `Pageable`:

```java
Page<Customer> page = repository.findAll(
        customer.active.isTrue(),
        PageRequest.of(0, 20));
```

With the KeyValue executor, sorting/paging is applied to the collection processed by `CollQuery`. Do not interpret `PageRequest` as the database server returning only 20 records or the query leveraging an index. The dataset may need to be read and processed in memory before producing the page.

If clients are allowed to choose sort fields, map the request field to a predefined set of `OrderSpecifier`s in code. Do not construct Q paths from arbitrary property strings sent by clients. Cap page sizes and validate page numbers to prevent a single request from requesting excessive data.

## 13. Integration Testing

Tests should verify both the repository fragment and predicate results. Example:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import com.querydsl.core.types.Predicate;

@SpringBootTest
class CustomerQuerydslRepositoryTest {

    @Autowired
    private CustomerRepository customers;

    @Test
    void findsActiveAdultsWithPredicate() {
        customers.saveAll(List.of(
                new Customer("customer-1", "an@example.com", 25, true),
                new Customer("customer-2", "binh@example.com", 17, true),
                new Customer("customer-3", "chi@example.com", 30, false)
        ));

        QCustomer customer = QCustomer.customer;
        Predicate predicate = customer.active.isTrue()
                .and(customer.age.goe(18));

        List<Customer> result = new java.util.ArrayList<>();
        customers.findAll(predicate).forEach(result::add);

        assertThat(result)
                .extracting(Customer::getId)
                .containsExactly("customer-1");
    }
}
```

The example assumes the annotation processor generated `QCustomer`, the test context enables Map repositories, and the repository factory recognizes the Querydsl fragment. Use distinct IDs per test or clean the store after tests so results do not depend on execution order.

Consider adding tests for:

- Single-condition predicates and combined `and`/`or` predicates.
- Null values, empty strings, and boundary data values.
- `findOne`, `count`, and `exists`.
- Sorting and pageable with datasets large enough to verify semantics.
- A repository missing Q-types or Querydsl dependencies to observe configuration errors.
- Behavior after upgrading Spring Data or switching Querydsl distributions.

## 14. Common Pitfalls

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Cannot import `QCustomer` | Annotation processor did not run or generated sources not added to source set | Check `querydsl-apt`, build output, and Q-type package |
| Repository lacks `findAll(Predicate)` | Missing `QuerydslPredicateExecutor<T>` or factory is not KeyValue factory | Check repository interface and `@EnableMapRepositories`/repository configuration |
| `NoClassDefFoundError` related to `CollQuery` | Missing `querydsl-collections` at runtime or version conflict | Inspect dependency tree and runtime classpath |
| Error creating fragment | Missing Querydsl API, Q-type, or incompatible versions | Check classpath, annotation processor, and release train |
| Deprecation warnings | Code uses `QuerydslKeyValueRepository` | Migrate to `QuerydslPredicateExecutor<T>` and the new fragment |
| Queries slow down as data grows | `CollQuery` evaluates in-memory collections without index pushdown | Bound dataset size or choose a backend/query engine with indexes |
| Sorting/paging consumes high memory | Results are sorted/paged while processing the collection | Limit page size, measure heap, and evaluate another backend |
| Incompatible API imports | Mixing upstream Querydsl and OpenFeign fork or wrong release | Pick one distribution, align group/version, and check BOM |

## 15. Checklist Before Choosing Querydsl KeyValue

- [ ] Repository is enabled with the appropriate KeyValue repository infrastructure.
- [ ] Interface extends `QuerydslPredicateExecutor<DomainType>`.
- [ ] Deprecated `QuerydslKeyValueRepository` is not used in new code.
- [ ] `querydsl-core` and `querydsl-collections` are on the classpath.
- [ ] `querydsl-apt` is configured properly at compile time.
- [ ] Entity Q-type is generated successfully.
- [ ] Spring Data KeyValue, Spring Data Commons, and Querydsl versions are aligned.
- [ ] Upstream and OpenFeign fork artifacts are not accidentally mixed.
- [ ] Understood that `CollQuery` evaluates predicates over in-memory collections.
- [ ] Evaluated dataset size, sorting, paging, and heap cost.
- [ ] Tested the fragment, predicates, and count/exists/page APIs.

## Conclusion

`QuerydslKeyValueRepository` is a historical implementation deprecated since Spring Data KeyValue 2.6. For new code, extend `QuerydslPredicateExecutor<T>` on the repository interface; `KeyValueRepositoryFactory` attaches the appropriate `QuerydslKeyValuePredicateExecutor` when it detects Querydsl. This executor uses `CollQuery` to evaluate predicates on Java collections.

Integration requires the Querydsl API, `querydsl-collections`, an annotation processor generating Q-types, repository infrastructure, and compatible versions. Querydsl KeyValue provides statically typed predicate construction, but it does not turn the Map adapter into an indexed database with query pushdown. When datasets are large or native queries are required, choose a backend and executor with suitable execution capabilities.

## References

- [QuerydslKeyValuePredicateExecutor API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/repository/support/QuerydslKeyValuePredicateExecutor.html)
- [QuerydslKeyValueRepository API — deprecated status](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/repository/support/QuerydslKeyValueRepository.html)
- [KeyValueRepositoryFactory API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/repository/support/KeyValueRepositoryFactory.html)
- [Spring Data Extensions — Querydsl](https://docs.spring.io/spring-data/keyvalue/reference/data-commons/repositories/core-extensions.html)
- [OpenFeign Querydsl — Migration Guide](https://github.com/OpenFeign/querydsl/blob/master/docs/migration.md)
