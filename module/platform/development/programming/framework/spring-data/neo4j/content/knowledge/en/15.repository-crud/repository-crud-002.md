# Designing a Base Interface with @NoRepositoryBean

## Lesson Objectives

In an application using Spring Data Neo4j (SDN), many repositories often share the same types of operations such as finding by ID, saving, deleting, and counting nodes. If each repository redeclares the same set of methods, the codebase becomes repetitive and harder to maintain. You can create a base repository interface containing the shared contract and have concrete repositories extend it.

However, Spring Data scans repository interfaces to create proxy beans. A base interface with generic parameters such as `T` and `ID` does not yet represent a concrete entity. If Spring Data were allowed to instantiate it as a standalone repository, the framework would have no concrete domain type to map. The `@NoRepositoryBean` annotation solves this situation: it tells Spring Data that the interface serves only as an inheritance base and not to create a repository bean directly from that interface itself.

This lesson guides you through designing a generic base repository, extending it for each node entity, choosing where to place shared methods, and verifying repository proxies in the application context.

## 1. Why Do We Need a Base Repository Interface?

Suppose an application manages `Customer`, `Product`, and `Order`. The concrete repositories all need basic CRUD operations:

```mermaid
classDiagram
    class Neo4jRepository~T, ID~ {
      +save(entity)
      +findById(id)
      +findAll()
      +deleteById(id)
      +count()
    }
    class BaseGraphRepository~T, ID~
    class CustomerRepository
    class ProductRepository
    class OrderRepository

    Neo4jRepository <|-- BaseGraphRepository
    BaseGraphRepository <|-- CustomerRepository
    BaseGraphRepository <|-- ProductRepository
    BaseGraphRepository <|-- OrderRepository
```

If each interface directly extends `Neo4jRepository`, CRUD operations are already reused through inheritance. However, an application may want to group other shared declarations, API conventions, or default methods into an internal interface.

For example, a module might standardize the entity ID type as `String`, or want business repositories to share a common contract. In that case, a base interface expresses the shared convention in one place.

Keep in mind: a base interface does not represent a specific node label. Only child interfaces such as `CustomerRepository` or `ProductRepository` specify concrete domain types for SDN to create repository proxies.

## 2. What Does @NoRepositoryBean Do?

`@NoRepositoryBean` belongs to the `org.springframework.data.repository` package. Place this annotation on a base repository interface so Spring Data does not create a repository bean for that interface itself during repository scanning.

```java
import org.springframework.data.repository.NoRepositoryBean;
import org.springframework.data.neo4j.repository.Neo4jRepository;

@NoRepositoryBean
public interface BaseGraphRepository<T, ID>
        extends Neo4jRepository<T, ID> {
}
```

The interface above declares two generic types:

- `T`: the node entity type managed by a concrete repository, such as `Customer`.
- `ID`: the entity identifier type, such as `String` or `Long`.

When Spring Data encounters `BaseGraphRepository`, the annotation indicates that this is an intermediate interface. The framework does not attempt to create a bean with unbound `T` and `ID` types. When a concrete repository extends this interface and supplies concrete types, Spring Data can create a proxy for the child repository.

`@NoRepositoryBean` does not remove the interface from the classpath, does not prevent other interfaces from extending it, and does not make CRUD methods disappear. The annotation only controls creating a repository instance directly from the annotated interface.

## 3. Creating Base and Concrete Repositories

For example, declare a base interface for node entities that use string IDs:

```java
@NoRepositoryBean
public interface StringIdGraphRepository<T>
        extends Neo4jRepository<T, String> {
}
```

Then, concrete repositories extend this interface:

```java
public interface CustomerRepository
        extends StringIdGraphRepository<Customer> {
}
```

Another repository can also use the same contract:

```java
public interface ProductRepository
        extends StringIdGraphRepository<Product> {
}
```

Spring Data creates repository proxies for `CustomerRepository` and `ProductRepository` with their corresponding domain types. It does not create a separate proxy for `StringIdGraphRepository`.

If the application needs multiple ID types, keeping both generic parameters in the base interface is more flexible:

```java
@NoRepositoryBean
public interface BaseGraphRepository<T, ID>
        extends Neo4jRepository<T, ID> {
}

public interface CustomerRepository
        extends BaseGraphRepository<Customer, String> {
}

public interface LegacyRecordRepository
        extends BaseGraphRepository<LegacyRecord, Long> {
}
```

These examples assume `Customer` and `LegacyRecord` are valid node entities already mapped with SDN. Each concrete repository must specify the exact domain type and ID type corresponding to its entity.

## 4. Placing Shared Methods at the Right Layer

A base repository can hold methods that every child repository needs. However, not every query belongs in a generic interface.

### Built-in CRUD Methods

`Neo4jRepository<T, ID>` already inherits operations from Spring Data's repository hierarchy, including:

| Method | Purpose |
|---|---|
| `save(entity)` | Save an entity |
| `saveAll(entities)` | Save multiple entities |
| `findById(id)` | Find an entity by ID |
| `findAll()` | Retrieve all entities |
| `existsById(id)` | Check whether an ID exists |
| `deleteById(id)` | Delete by ID |
| `count()` | Count entities |

You do not need to redeclare these methods in the base interface just to reuse them. They are already available by extending `Neo4jRepository`.

### Shared Contract

If the application wants to add a consistent method name or default behavior based solely on the existing repository API, it can be declared in the base interface:

```java
@NoRepositoryBean
public interface BaseGraphRepository<T, ID>
        extends Neo4jRepository<T, ID> {

    default boolean contains(ID id) {
        return existsById(id);
    }
}
```

Concrete repositories inherit the `contains` method. Because it is a Java interface default method, it does not require a separate Cypher query.

For methods that need graph queries, verify whether the query genuinely works for every domain type. A Cypher query tied to the `Customer` label or `email` property is not a shared contract for the `Product` repository. Placing entity-specific queries in the concrete repository is clearer and safer.

## 5. Concrete Repository Examples with Custom Queries

A concrete repository can extend the base repository and declare entity-specific methods:

```java
public interface CustomerRepository
        extends BaseGraphRepository<Customer, String> {

    Optional<Customer> findByEmail(String email);

    @Query("MATCH (c:Customer) " +
           "WHERE c.status = $status " +
           "RETURN c")
    List<Customer> findByStatus(@Param("status") String status);
}
```

`CustomerRepository` receives all CRUD operations from `Neo4jRepository`, the default `contains` method from `BaseGraphRepository`, and two methods specific to customer business logic.

The product repository can have different queries:

```java
public interface ProductRepository
        extends BaseGraphRepository<Product, String> {

    Optional<Product> findBySku(String sku);

    @Query("MATCH (p:Product) " +
           "WHERE p.available = true " +
           "RETURN p")
    List<Product> findAvailableProducts();
}
```

There is no need to push the queries above into the base interface just to avoid repeating a few lines. When each query has different labels, properties, or rules, keeping them in the concrete repository helps readers clearly see which domain the query serves.

## 6. @NoRepositoryBean Is Not a Custom Repository Implementation

Three concepts should be distinguished:

| Mechanism | Role |
|---|---|
| Base interface with `@NoRepositoryBean` | Creates a generic contract for concrete repositories to extend; does not create a bean for the base interface |
| Concrete repository interface | Specifies the domain type and receives a proxy created by Spring Data |
| Custom repository fragment or base implementation | Provides custom data access logic that requires implementation code |

`@NoRepositoryBean` does not automatically provide an implementation for an arbitrary abstract method. If you add an abstract method to the base interface that Spring Data cannot parse as a derived query, and there is no corresponding fragment or implementation, repository creation may fail.

When you need shared custom graph access behavior, consider a repository fragment or a custom base class. For instance, a fragment for a shared search operation can declare its own contract and have an implementation using `Neo4jClient`. Each repository needing that capability extends the fragment.

Do not confuse the annotation marking an intermediate interface with custom base class configuration. A custom base class also requires configuration so Spring Data uses that implementation; merely adding `@NoRepositoryBean` does not do this automatically.

## 7. Package Organization and Repository Scanning

In a Spring Boot application, repository interfaces are typically placed in a package under the application's root package so auto-configuration can find them. A simple structure looks like this:

```text
com.example.graph
├── GraphApplication.java
├── domain
│   ├── Customer.java
│   ├── Product.java
│   └── Order.java
└── repository
    ├── BaseGraphRepository.java
    ├── CustomerRepository.java
    ├── ProductRepository.java
    └── OrderRepository.java
```

Place `@NoRepositoryBean` on `BaseGraphRepository`; do not place that annotation on `CustomerRepository`, `ProductRepository`, or `OrderRepository`. If you mistakenly annotate a concrete repository, Spring Data will skip creating a bean for that interface and components injecting the repository will fail to find the bean.

If the application configures the scan scope with `@EnableNeo4jRepositories`, ensure the package containing the concrete repositories is within the scan scope. The base interface can be in the same package or another package visible to the compiler; what matters is that the child repositories are discovered and have a concrete domain type.

## 8. Testing Repository Beans

You can inspect the application context to verify that concrete repositories are created and the base interface is not registered as a standalone bean.

Example check at the Spring context level:

```java
@DataNeo4jTest
class RepositoryConfigurationTest {

    @Autowired
    private ApplicationContext context;

    @Test
    void shouldCreateConcreteRepositoryButNotBaseRepository() {
        assertTrue(context.containsBean("customerRepository"));
        assertFalse(context.containsBean("baseGraphRepository"));
    }
}
```

The default bean name is typically derived from the interface name with a lowercase first letter, though tests can check bean types directly instead of relying on names if the application customizes configuration.

Example checking by type:

```java
assertTrue(context.getBeansOfType(CustomerRepository.class).size() == 1);
assertTrue(context.getBeansOfType(ProductRepository.class).size() == 1);
```

Do not use `getBeansOfType(BaseGraphRepository.class).isEmpty()` to prove the base interface has no bean: proxies of `CustomerRepository` and `ProductRepository` are also instances of the parent type `BaseGraphRepository`. Check that a standalone bean name for the base interface does not exist, while verifying that the concrete repositories can be injected and invoked.

After confirming that proxies exist, test repository operations further against a real Neo4j instance or Testcontainers to ensure mapping and queries behave as expected. A context check alone does not prove Cypher queries or entity data are correct.

## 9. Common Mistakes

| Error | Cause | Resolution |
|---|---|---|
| Spring tries to create a bean from the generic base repository | Missing `@NoRepositoryBean` | Annotate the base interface |
| Cannot inject a concrete repository | Concrete repository mistakenly annotated with `@NoRepositoryBean`, or package outside scan scope | Remove the annotation from the concrete interface and check scan configuration |
| Cannot determine domain type | Child repository has not bound `T` and `ID` | Extend with concrete entity and ID types |
| Abstract method has no query or implementation | Spring Data cannot derive how to execute it | Use a derived query, `@Query`, a default method, or a repository fragment |
| Putting a single entity's query into the base interface | Label or property does not apply to other child repositories | Place entity-specific queries in the corresponding repository |
| Assuming `@NoRepositoryBean` supplies shared logic automatically | The annotation only prevents bean creation for the base interface | Use a default method, fragment, or custom base implementation |
| Tests only check the context and skip data operations | Proxies may exist even when queries are wrong | Add integration tests with Neo4j |

## 10. Self-Check

1. Why does a generic interface extending `Neo4jRepository<T, ID>` usually require `@NoRepositoryBean`?
2. Does this annotation affect only the base interface or every interface that extends it?
3. When should you use `BaseGraphRepository<T, ID>` and when can you fix the ID type?
4. Why should a query with the `Customer` label not be placed in a base repository shared with `Product`?
5. Does `@NoRepositoryBean` automatically provide implementations for new abstract methods?
6. What is the difference between a base repository interface, a repository fragment, and a custom base class?
7. How do you verify that concrete repositories are created in the Spring application context?

Create `BaseGraphRepository<T, ID>` extending `Neo4jRepository<T, ID>` and annotate it with `@NoRepositoryBean`. Have `CustomerRepository` and `ProductRepository` extend it with concrete entity and ID types. Initialize the Spring context, verify that the two concrete repositories are successfully injected, and invoke one CRUD operation on each repository to verify the SDN configuration.

## References

- [Spring Data Commons — NoRepositoryBean](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/NoRepositoryBean.html)
- [Spring Data Neo4j — Repository support](https://docs.spring.io/spring-data/neo4j/reference/repositories.html)
