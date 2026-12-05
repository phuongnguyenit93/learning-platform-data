# Naming Conventions, Fragment Discovery, and Interface Composition

Spring Data Neo4j (SDN) lets you extend repositories with fragments: small interfaces describing a distinct group of behaviors and their corresponding implementation classes. Spring Data discovers implementations by naming convention and then composes the fragments into the repository proxy. As a result, a repository can combine built-in CRUD with specialized query or data-processing operations.

For this mechanism to work reliably, you need to understand three things: the implementation name is derived from the fragment interface name, the package must lie within the repository infrastructure's discovery scope, and the repository interface must extend the fragment it wants to use. A class with a similar name that does not follow the convention will not be automatically composed into the repository.

## 1. What Is a Repository Fragment?

A repository typically extends Spring Data Neo4j's base interface:

~~~java
public interface PersonRepository extends Neo4jRepository<Person, String> {
}
~~~

`Neo4jRepository` provides basic data operations. When you need to add a specific capability, such as prefix search or running a specialized graph query, you can declare a fragment interface:

~~~java
import java.util.Collection;

public interface PersonSearch {
    Collection<PersonSummary> searchByNamePrefix(String prefix);
}
~~~

The fragment interface only describes the contract. It does not need to extend `Neo4jRepository` or create a proxy itself. Spring Data composes the fragment implementation into the main repository when the proper structure is detected.

A repository can combine multiple fragments, with each fragment responsible for a clearly bounded group of behaviors: search, statistics, bulk updates, or a specialized integration.

## 2. Default Implementation Naming Convention

By default, Spring Data uses the `Impl` suffix to locate a fragment's implementation class. The class name is formed by appending this suffix to the fragment interface name:

| Fragment interface | Default implementation |
| --- | --- |
| `PersonSearch` | `PersonSearchImpl` |
| `PersonStatistics` | `PersonStatisticsImpl` |
| `AuditOperations` | `AuditOperationsImpl` |

Example implementation of `PersonSearch`:

~~~java
import java.util.Collection;

import org.springframework.data.neo4j.core.Neo4jClient;

public class PersonSearchImpl implements PersonSearch {

    private final Neo4jClient neo4jClient;

    public PersonSearchImpl(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    @Override
    public Collection<PersonSummary> searchByNamePrefix(String prefix) {
        return neo4jClient.query("""
                MATCH (person:Person)
                WHERE person.name STARTS WITH $prefix
                RETURN person.id AS id, person.name AS name
                ORDER BY person.name, person.id
                """)
            .bind(prefix).to("prefix")
            .fetchAs(PersonSummary.class)
            .mappedBy((typeSystem, record) -> new PersonSummary(
                record.get("id").asString(),
                record.get("name").asString()
            ))
            .all();
    }
}
~~~

Here, `PersonSearchImpl` must match `PersonSearch` plus the `Impl` suffix exactly. Spring Data discovers the implementation and includes it in the repository composition. Constructor injection allows the implementation to use `Neo4jClient`, `Neo4jTemplate`, or other Spring beans.

Example using a DTO record:

~~~java
public record PersonSummary(String id, String name) {}
~~~

With custom fragments, the implementation does not have to use only repository abstractions. A fragment can use `Neo4jClient` for custom Cypher or `Neo4jTemplate` when SDN's entity mapping operations are needed.

## 3. Package and Discovery Scope

To avoid implementation discovery failures, place the fragment interface and implementation class in the repository's package or in a subpackage within the repository configuration's scope. Example:

~~~text
com.example.people.repository
    PersonRepository.java
    PersonSearch.java
    PersonSearchImpl.java
    PersonSummary.java
~~~

When the repository resides in `com.example.people.repository`, placing the fragment and implementation in the same package is the simplest and easiest layout to verify. If you split packages by module, make sure the implementation package is covered by the scan scope Spring Data uses.

Spring Boot usually discovers repositories starting from the main application configuration class's package. If repositories lie outside the default scope, you can configure `@EnableNeo4jRepositories` with appropriate `basePackages` or `basePackageClasses`. Avoid declaring an overly broad scan across the entire project unnecessarily, as it may accidentally pick up unintended repositories or implementations.

## 4. Composing Fragments into the Repository Interface

The main repository must extend the fragment interface. Simply having the `PersonSearchImpl` class in the package is not enough if `PersonRepository` does not extend `PersonSearch`.

~~~java
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository extends
        Neo4jRepository<Person, String>,
        PersonSearch {
}
~~~

Spring Data builds the repository proxy from the composed parts:

~~~mermaid
flowchart TD
    A["PersonRepository"] --> B["Neo4jRepository base implementation"]
    A --> C["PersonSearch fragment"]
    C --> D["PersonSearchImpl"]
    B --> E["Composed repository proxy"]
    D --> E
~~~

Callers only need to inject `PersonRepository`; they can invoke both CRUD methods and fragment methods:

~~~java
Person person = personRepository.findById(personId).orElseThrow();
Collection<PersonSummary> matches =
    personRepository.searchByNamePrefix("An");
~~~

If a repository combines multiple fragments, each interface adds a group of methods:

~~~java
public interface PersonStatistics {
    long countByStatus(String status);
}

public interface PersonRepository extends
        Neo4jRepository<Person, String>,
        PersonSearch,
        PersonStatistics {
}
~~~

The corresponding implementations are `PersonSearchImpl` and `PersonStatisticsImpl`. Spring Data discovers each fragment independently and composes both into the repository.

## 5. Customizing the Implementation Suffix

If the project requires a different suffix, you can configure `repositoryImplementationPostfix` on `@EnableNeo4jRepositories`. Example using the `Custom` suffix:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.repository.config.EnableNeo4jRepositories;

@Configuration
@EnableNeo4jRepositories(
    basePackages = "com.example.people.repository",
    repositoryImplementationPostfix = "Custom"
)
public class Neo4jRepositoryConfiguration {
}
~~~

With this configuration, the implementation of `PersonSearch` must be named `PersonSearchCustom`. The suffix must match how fragment implementations are named within that repository configuration scope.

Only change the suffix when there is a clear reason, such as an established codebase convention or avoiding a name collision with another class. If you change the configuration but forget to rename the implementation, the fragment will not be discovered and repository initialization may fail when the custom method is expected.

## 6. Distinguishing Fragment Implementations from the Legacy RepositoryImpl Name

An older convention was creating a class named `PersonRepositoryImpl` to provide custom implementation for `PersonRepository`. This ties the implementation directly to the repository interface name, making it less clear how to separate multiple custom behaviors and reuse them across repositories.

The modern fragment approach ties the implementation to the fragment interface name:

| Organization style | Implementation name | Characteristics |
| --- | --- | --- |
| Fragment-based | `PersonSearchImpl` | Each fragment has its own contract and implementation; composable into repositories |
| Legacy repository-named implementation | `PersonRepositoryImpl` | Ties custom implementation to one specific repository; harder to separate multiple behaviors |

Prefer the fragment-based approach when adding new functionality. Keep the repository-named implementation style only when maintaining legacy code and after verifying the discovery behavior of your Spring Data version. Avoid using both mechanisms simultaneously for the same method, as implementation resolution can become unpredictable.

## 7. Precedence Order and Method Conflicts

A custom fragment can provide a method with the same signature as one from the base repository or a repository aspect. In repository composition, fragment implementations take precedence over the base implementation and repository aspects; this allows the application to intentionally alter inherited method behavior.

However, avoid having multiple fragments define methods with the same signature unless there is a clear convention. When multiple fragments provide colliding methods, composition order can affect which implementation gets called. Avoid conflicts by:

- Naming methods after specific behaviors, such as `searchByNamePrefix` or `rebuildSearchIndex`.
- Not declaring the same signature across multiple independent fragments.
- If intentionally overriding a base method, documenting the reason clearly and testing the actual repository proxy.
- Keeping the fragment list in the repository interface short and meaningful.

Do not assume that having a fragment method with the same name as a CRUD method automatically replaces all default behavior. Parameter signatures, generic types, discoverability, and composition order all affect the outcome.

## 8. Reusing Fragments and Generic Base Repositories

A fragment can be used by multiple repositories if its behavior is genuinely shared. For example, a fragment providing search by a common criterion can be composed into multiple repositories, though the implementation needs to be designed generically or have dependencies suited to each domain.

For intermediate repository interfaces using generic types, annotate them with `@NoRepositoryBean` so Spring Data does not try to instantiate a bean for the base interface itself:

~~~java
import org.springframework.data.repository.NoRepositoryBean;
import org.springframework.data.neo4j.repository.Neo4jRepository;

@NoRepositoryBean
public interface BaseGraphRepository<T, ID> extends Neo4jRepository<T, ID> {
    // Declare only methods that are truly shared.
}
~~~

Concrete repositories extend the base interface along with specific fragments:

~~~java
public interface PersonRepository extends
        BaseGraphRepository<Person, String>,
        PersonSearch {
}
~~~

`@NoRepositoryBean` only prevents creating a repository bean for the intermediate interface; it is not an annotation for fragment implementation discovery. The two mechanisms serve different purposes.

If the goal is to change how a set of base methods is implemented across all repositories, consider a custom repository base class via `repositoryBaseClass`. Fragments are better suited when adding an independent capability without changing the entire base repository.

## 9. Common Errors When Fragments Are Not Discovered

| Symptom | Common cause | How to check |
| --- | --- | --- |
| Fragment method not found at compile time | Repository interface does not extend the fragment | Check the repository's `extends` list |
| Repository fails to initialize | Implementation not discovered or missing dependency | Check class name, package, and constructor dependencies |
| Spring reports missing implementation for custom method | Implementation name does not match configured suffix | Compare fragment interface name and implementation name |
| Fragment still does not work after changing postfix | Class still uses the old suffix | Check `repositoryImplementationPostfix` and file/class name |
| Unexpected duplicate implementation beans | Component scan and repository fragment discovery register the same class inconsistently | Check scan configuration and bean definitions |
| Method invokes the wrong implementation | Multiple fragments/base methods have colliding signatures | Remove duplicates or clarify composition order |
| Repository outside package is not created | Package is outside repository scan scope | Configure `basePackages` or `basePackageClasses` |

Fragment errors usually surface when Spring creates the repository proxy at startup. Inspect the `Caused by` section of the stack trace to distinguish between an undiscovered implementation and a dependency error in the implementation's constructor.

## 10. Testing Fragment Discovery and Composition

An integration test should verify all three parts: Spring creates the repository bean, the fragment method can be invoked, and the method executes the expected Neo4j query.

~~~java
@DataNeo4jTest
class PersonRepositoryFragmentTest {

    @Autowired
    PersonRepository personRepository;

    @Test
    void findsPeopleByNamePrefix() {
        // Prepare Person nodes in the test database.
        Collection<PersonSummary> result =
            personRepository.searchByNamePrefix("An");

        assertThat(result)
            .extracting(PersonSummary::name)
            .contains("An Nguyen");
    }
}
~~~

This example assumes the test fixture created a `Person` node named `An Nguyen`. Beyond the business result, verify that the application context starts cleanly with the expected implementation class. If a test only calls `new PersonSearchImpl(...)` directly, it does not test fragment discovery or repository composition.

## 11. Workflow for Adding a New Fragment

1. Identify a distinct group of behaviors not well suited to derived queries or standard `@Query`.
2. Create a fragment interface named after the capability it provides.
3. Create an implementation named after the fragment plus the configured suffix, defaulting to `Impl`.
4. Place both interface and implementation in a package discovered by the repository infrastructure.
5. Have the concrete repository extend the fragment interface.
6. Inject dependencies via constructor and implement operations using `Neo4jClient`, `Neo4jTemplate`, or other appropriate components.
7. Start the Spring context and test the method through the repository proxy.

Do not create a fragment merely to wrap a simple derived query. Methods like `findByStatus` or straightforward queries can be expressed directly on the repository. Fragments fit best when there is custom query or processing logic, multiple steps, reuse across repositories, or coordination with other APIs.

## 12. Self-Check Exercises

1. How does a fragment interface differ in role from a repository interface that extends `Neo4jRepository`?
2. For the `PersonSearch` fragment, what must the default implementation name be?
3. Why does creating `PersonSearchImpl` without having `PersonRepository` extend `PersonSearch` prevent the method from appearing on the repository?
4. How does `repositoryImplementationPostfix` affect class discovery?
5. How can a custom fragment affect a method with a matching signature from the base repository?
6. What problem does `@NoRepositoryBean` solve, and how does it differ from fragment discovery?
7. When should you use a fragment versus a derived query or `@Query`?
8. Why should methods be tested through the repository proxy rather than only instantiating the implementation class directly?

Upon completing this lesson, you should be able to organize fragment interfaces and implementations following the naming conventions, place them within the discovery scope, compose multiple behaviors into a repository interface, and handle method conflicts intentionally. This structure allows SDN repositories to scale per capability while remaining readable, reusable, and testable.

## References

- [Spring Data – Custom repository implementations](https://docs.spring.io/spring-data/commons/reference/repositories/custom-implementations.html)
- [Spring Data Neo4j – Repository configuration](https://docs.spring.io/spring-data/neo4j/reference/repositories/index.html)
