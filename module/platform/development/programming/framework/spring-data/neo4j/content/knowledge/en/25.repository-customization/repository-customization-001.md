# Designing a Repository Fragment and Implementation Class

This lesson belongs to the **Repository Customization** chapter of the **SPRING_DATA_NEO4J** module. Spring Data Neo4j repositories provide built-in CRUD, derived queries, and common query utilities. When a use case requires custom logic such as specialized graph search, multi-step queries, business validation before saving, or integrating another service, you can extend a repository using a repository fragment.

A repository fragment is an independent functional unit consisting of an interface and an implementation class. The main repository combines the fragment with `Neo4jRepository`, allowing repository consumers to call both CRUD APIs and custom methods. This is the recommended Spring Data model for extending individual repositories and reusing functionality across multiple repositories.

## 1. Repositories Are Composed of Multiple Fragments

Spring Data does not treat a repository as just an interface requiring a single `Impl` class. A repository proxy is assembled from multiple components:

- **Base repository:** the default store implementation, such as `SimpleNeo4jRepository`, which provides CRUD and foundational operations.
- **Repository aspects:** functional parts integrated by Spring Data, such as Query by Example or Querydsl when enabled.
- **Custom fragments:** interfaces and implementations defined by the application.

Each interface added to the repository declaration can contribute a fragment to the composition. As a result, a repository can bring together multiple independent capabilities instead of packing every custom method into one large implementation class.

Example:

```java
import com.example.graph.domain.Person;
import com.example.graph.repository.PersonSearchFragment;
import com.example.graph.repository.PersonStatisticsFragment;
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository extends
        Neo4jRepository<Person, String>,
        PersonSearchFragment,
        PersonStatisticsFragment {
}
```

The repository above combines `Neo4jRepository` CRUD with graph search and statistics provided by the two fragments.

## 2. Start with the Fragment Interface

Name the fragment after the capability it provides, not after implementation details. For example, `PersonSearchFragment` expresses an additional search capability for the repository:

Domain entity used in the examples:

```java
package com.example.graph.domain;

import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    private String id;

    private String name;

    // constructors, getters and setters
}
```

```java
package com.example.graph.repository;

import java.util.List;

import com.example.graph.domain.Person;

public interface PersonSearchFragment {

    List<Person> findPeopleBySkill(String skill);
}
```

The interface only describes the contract that clients need to use. It does not need to extend `Neo4jRepository` or depend directly on `Neo4jTemplate`, `Neo4jClient`, or the Driver. Keeping the interface small makes it easier to reuse and test.

## 3. Create the Corresponding Implementation

By default convention, Spring Data locates the implementation class by appending the `Impl` suffix to the fragment interface name. For `PersonSearchFragment`, the class name is `PersonSearchFragmentImpl`:

```java
package com.example.graph.repository;

import java.util.List;
import java.util.Map;

import com.example.graph.domain.Person;
import org.springframework.data.neo4j.core.Neo4jOperations;

public class PersonSearchFragmentImpl implements PersonSearchFragment {

    private final Neo4jOperations neo4jOperations;

    public PersonSearchFragmentImpl(Neo4jOperations neo4jOperations) {
        this.neo4jOperations = neo4jOperations;
    }

    @Override
    public List<Person> findPeopleBySkill(String skill) {
        if (skill == null || skill.isBlank()) {
            throw new IllegalArgumentException("skill must not be blank");
        }

        return neo4jOperations.findAll("""
                MATCH (p:Person)-[:HAS_SKILL]->(:Skill {name: $skill})
                RETURN DISTINCT p
                ORDER BY p.name
                """,
            Map.of("skill", skill),
            Person.class
        );
    }
}
```

The implementation receives `Neo4jOperations` via constructor injection. This is Spring Data Neo4j's abstraction for persistence operations; the default implementation is `Neo4jTemplate`. The `findAll(query, parameters, Person.class)` method executes parameterized Cypher and maps returned nodes to `Person`.

Input values are bound via a parameter map. Never concatenate `skill` directly into the Cypher string. `DISTINCT` avoids returning the same person multiple times if the graph has multiple matching relationships; `ORDER BY` establishes result ordering.

## 4. Compose the Fragment into the Main Repository

The main repository simply extends the fragment interface:

```java
package com.example.graph.repository;

import com.example.graph.domain.Person;
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository extends
        Neo4jRepository<Person, String>,
        PersonSearchFragment {
}
```

Clients can call both CRUD methods and search functionality:

```java
import java.util.List;

import com.example.graph.domain.Person;
import com.example.graph.repository.PersonRepository;

Person person = personRepository.findById("person-42")
    .orElseThrow();

List<Person> developers = personRepository.findPeopleBySkill("Java");
```

There is no need to manually create a `PersonRepositoryImpl` class to implement the entire interface. Spring Data assembles the base repository and fragment implementations when creating the repository proxy.

## 5. Package Placement and Implementation Naming Rules

The repository infrastructure scans for fragment implementations in the repository package and its subpackages. A simple, easily discoverable layout is to place the fragment interface and implementation in the same package as the repository:

```text
com.example.graph
├── domain
│   └── Person.java
└── repository
    ├── PersonRepository.java
    ├── PersonSearchFragment.java
    └── PersonSearchFragmentImpl.java
```

With this structure, the fragment interface name and implementation name match the `FragmentName` + `Impl` convention. The implementation class can be a regular Spring bean; constructor injection works just like with any other bean.

If you want to change the default suffix, configure `repositoryImplementationPostfix` in `@EnableNeo4jRepositories`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.repository.config.EnableNeo4jRepositories;

@Configuration
@EnableNeo4jRepositories(
    basePackages = "com.example.graph.repository",
    repositoryImplementationPostfix = "Custom"
)
public class Neo4jRepositoryConfiguration {
}
```

With the configuration above, the implementation of `PersonSearchFragment` needs to be named `PersonSearchFragmentCustom` instead of `PersonSearchFragmentImpl`. Keep a consistent convention across the module so discovery does not cause confusion.

## 6. A Repository Can Use Multiple Fragments

Splitting fragments by responsibility groups helps avoid an overly large implementation. Example:

```java
public interface PersonStatisticsFragment {

    long countPeopleBySkill(String skill);
}
```

```java
import java.util.Map;

import org.springframework.data.neo4j.core.Neo4jOperations;

public class PersonStatisticsFragmentImpl
        implements PersonStatisticsFragment {

    private final Neo4jOperations neo4jOperations;

    public PersonStatisticsFragmentImpl(Neo4jOperations neo4jOperations) {
        this.neo4jOperations = neo4jOperations;
    }

    @Override
    public long countPeopleBySkill(String skill) {
        return neo4jOperations.count("""
                MATCH (p:Person)-[:HAS_SKILL]->(:Skill {name: $skill})
                RETURN count(DISTINCT p)
                """,
            Map.of("skill", skill)
        );
    }
}
```

Repository combining two fragments:

```java
import com.example.graph.domain.Person;
import com.example.graph.repository.PersonSearchFragment;
import com.example.graph.repository.PersonStatisticsFragment;
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository extends
        Neo4jRepository<Person, String>,
        PersonSearchFragment,
        PersonStatisticsFragment {
}
```

Each fragment has its own implementation. Fragments can be reused across multiple repositories if the contract and domain types fit.

Fragment declaration order matters when multiple fragments provide the same method signature. Custom fragments take precedence over the base repository and repository aspects; composition order is used to resolve conflicts between custom fragments. Ideally, avoid declaring duplicate method signatures unless an explicit override is intended.

## 7. Reusing Generic Fragments

A fragment does not have to serve only a single entity. You can declare a generic interface so multiple repositories share common functionality. For example, a fragment standardizing the save operation:

```java
public interface CustomizedSave<T> {

    <S extends T> S save(S entity);
}
```

Generic implementation:

```java
import org.springframework.data.neo4j.core.Neo4jOperations;

public class CustomizedSaveImpl<T> implements CustomizedSave<T> {

    private final Neo4jOperations neo4jOperations;

    public CustomizedSaveImpl(Neo4jOperations neo4jOperations) {
        this.neo4jOperations = neo4jOperations;
    }

    @Override
    public <S extends T> S save(S entity) {
        // Perform common validation or processing before writing.
        return neo4jOperations.save(entity);
    }
}
```

Repositories that can use this fragment:

```java
import com.example.graph.domain.Movie;
import com.example.graph.domain.Person;
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository extends
        Neo4jRepository<Person, String>,
        CustomizedSave<Person> {
}

public interface MovieRepository extends
        Neo4jRepository<Movie, String>,
        CustomizedSave<Movie> {
}
```

In the example, the custom fragment redefines the `save` method with the same signature as the base repository. Custom fragments can override base behavior when the repository composition is created. The implementation calls `Neo4jOperations.save(entity)` to perform the default persistence operation after the custom processing; do not call `repository.save(entity)` back from the fragment itself, as that call may route back to the overridden method and cause recursion.

Only override CRUD methods when a common rule truly needs to apply to all repositories using the fragment. If the logic belongs to only one use case, create a distinctly named method such as `saveWithPolicy` to avoid changing the CRUD semantics that clients expect.

## 8. Injecting Neo4jOperations, Neo4jClient, or Driver

A fragment implementation is a Spring bean, so required dependencies can be injected via its constructor:

| Dependency | When to use | Characteristics |
|---|---|---|
| `Neo4jOperations` / `Neo4jTemplate` | Need to save, find, and map domain entities | Leverages SDN's mapping context |
| `Neo4jClient` | Need to run custom Cypher and control record reading | Integrates with Spring transactions, but entity mapping must be requested explicitly |
| Neo4j `Driver` | Need low-level Java Driver capabilities | The application is responsible for session/result lifecycle and mapping |
| Other services | Need to call domain services or integration components | Uses standard Spring dependency injection and rules |

For most custom repository queries, `Neo4jOperations` or `Neo4jClient` is the right choice. Avoid creating a new `Driver` per fragment; use the shared bean configured in the application context to keep the connection pool and transaction manager consistent.

## 9. Transactions in Custom Fragments

Custom fragments can participate in Spring transactions like other persistence components. Transaction boundaries are typically placed at the service layer so a business operation can coordinate multiple repository calls:

```java
import java.util.List;

import com.example.graph.domain.Person;
import com.example.graph.repository.PersonRepository;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PersonSearchService {

    private final PersonRepository personRepository;

    public PersonSearchService(PersonRepository personRepository) {
        this.personRepository = personRepository;
    }

    @Transactional(readOnly = true)
    public List<Person> findDevelopers(String skill) {
        return personRepository.findPeopleBySkill(skill);
    }
}
```

For a read-only fragment, `@Transactional(readOnly = true)` clearly expresses intent. For write operations or multi-step coordination, use an appropriate write transaction. Custom implementations using `Neo4jOperations` or `Neo4jClient` configured with the SDN infrastructure can participate in the active transaction.

`@Transactional` relies on Spring proxies. Calls must pass through the proxy for the transaction to apply; self-invocation within the same object does not start a new transaction merely because a method is annotated. Placing transaction boundaries on public service methods usually yields more predictable behavior.

## 10. When the Fragment Implementation Lives Outside the Repository Package

By default, Spring Data scans for fragment implementations in the repository package and its subpackages. If a fragment resides in a library or an unscanned package, you can register the fragment via `META-INF/spring.factories`.

Example `META-INF/spring.factories` file:

```properties
com.example.search.SearchExtension=com.example.search.DefaultSearchExtension
```

A fragment contract packaged in a library might look like:

```java
package com.example.search;

import java.util.List;

public interface SearchExtension<T> {

    List<T> search(String text, int limit);
}
```

The repository simply adds the fragment interface:

```java
import com.example.graph.domain.Movie;
import com.example.search.SearchExtension;
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface MovieRepository extends
        Neo4jRepository<Movie, String>,
        SearchExtension<Movie> {
}
```

This registration approach is useful when packaging shared functionality in a standalone library. For application-internal fragments, placing implementations within the repository package scope is usually simpler.

## 11. When RepositoryMethodContext Is Needed

A generic fragment sometimes needs to know which repository is invoking it, for example to choose a search index by domain type. Spring Data provides `RepositoryMethodContext` for invocation metadata, though exposing metadata is disabled by default due to overhead.

A fragment implementation can implement the `RepositoryMetadataAccess` marker interface to request metadata for repositories using that fragment:

```java
import org.springframework.data.repository.core.support.RepositoryMetadataAccess;

public class DefaultSearchExtension<T>
        implements SearchExtension<T>, RepositoryMetadataAccess {

    // Implementation uses RepositoryMethodContext when needed.
}
```

Only enable this mechanism when the implementation genuinely needs metadata such as the domain type or repository details. Do not enable metadata exposure globally if only one fragment needs it, because every invocation may incur additional overhead.

## 12. Distinguishing Fragments from a Custom Base Repository

Repository fragments and a custom base repository address different scopes:

| Need | Extension approach |
|---|---|
| Add a group of features to a few repositories | Repository fragment |
| Split functionality into multiple reusable implementations | Multiple repository fragments |
| Change foundational behavior for all repositories in a configuration | Custom base repository |
| Customize how Spring creates repository proxies or composition | Repository factory customization |

If you want to change the default behavior of all repositories, SDN allows extending `SimpleNeo4jRepository` and configuring `repositoryBaseClass`:

```java
import org.springframework.data.neo4j.core.Neo4jEntityInformation;
import org.springframework.data.neo4j.core.Neo4jOperations;
import org.springframework.data.neo4j.repository.support.SimpleNeo4jRepository;

public class CustomNeo4jRepository<T, ID>
        extends SimpleNeo4jRepository<T, ID> {

    public CustomNeo4jRepository(
            Neo4jOperations neo4jOperations,
            Neo4jEntityInformation<T, ID> entityInformation) {
        super(neo4jOperations, entityInformation);
    }
}
```

Registering the base class:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.repository.config.EnableNeo4jRepositories;

@Configuration
@EnableNeo4jRepositories(
    basePackages = "com.example.graph.repository",
    repositoryBaseClass = CustomNeo4jRepository.class
)
public class Neo4jRepositoryConfiguration {
}
```

The constructor accepts `Neo4jOperations` and `Neo4jEntityInformation` as required by the SDN base class. Only use this approach when the change must apply broadly across the configured repositories. For features belonging to a subset of repositories, fragments are usually clearer and have less impact.

Customizing the repository factory or factory bean is a deeper extension level that lets you alter proxy creation and fragment registration. This is meant for framework extensions or specialized infrastructure needs, not the default way to add a search method.

## 13. Avoiding the Legacy Single-Implementation Pattern

Previously, Spring Data commonly looked for a class named after the repository plus `Impl`, such as `PersonRepositoryImpl`. That approach could cause Spring to treat the class as the custom implementation for the entire repository and lead to unpredictable behavior when a package contained multiple repositories or implementations.

Spring Data documentation now recommends the fragment-based model over the legacy single-custom-implementation convention. Name implementations after the fragment interface:

```text
PersonSearchFragment       -> PersonSearchFragmentImpl
PersonStatisticsFragment   -> PersonStatisticsFragmentImpl
CustomizedSave             -> CustomizedSaveImpl
```

Avoid using `PersonRepositoryImpl` as a catch-all class containing every custom method. When extending a repository, declare well-scoped fragments and compose them into the repository interface.

## 14. Handling Implementation Name Collisions and Manual Wiring

If multiple implementation classes match the same fragment name across different packages, Spring Data uses the bean name to resolve them. The default bean name is formed from the fragment interface name with a lowercase initial letter plus the implementation suffix.

If an implementation requires special configuration or manual wiring, you can declare a bean with the matching name so the repository infrastructure uses that bean instead of instantiating the implementation itself. When doing so, ensure the bean name matches the configured fragment and postfix. Avoid registering multiple beans representing the same fragment simultaneously without clear resolution rules.

## 15. Testing Repository Fragments

Fragments should be tested at two levels:

1. **Implementation unit tests:** mock `Neo4jOperations` or external dependencies to verify input validation, Cypher parameters, and result handling.
2. **Repository integration tests:** use Neo4j Test Harness or Testcontainers to confirm Spring discovers the fragment, wires the implementation into the repository proxy, and queries work against a real graph.

Cases to verify:

- The repository starts successfully and fragment methods can be invoked.
- `Neo4jOperations` receives the expected Cypher, parameter map, and domain type.
- Results are deduplicated when the graph has multiple matching relationships.
- Service-level transactions encompass coordinated fragment and repository operations.
- Multiple fragments are discovered together in a single repository.
- Generic fragments are reused across different domain repositories.
- If a fragment overrides `save`, the new behavior is invoked and delegation does not cause recursion.
- When using a custom postfix or `spring.factories`, implementations are still discovered according to configuration.

## 16. Design Principles

- Create fragment interfaces with a single clear responsibility and keep contracts small.
- Name implementations after the fragment plus the default `Impl`, inside the repository package or a scanned subpackage.
- Compose fragments by having the main repository extend the fragment interfaces.
- Use constructor injection and SDN abstractions such as `Neo4jOperations` or `Neo4jClient`.
- Split feature groups into multiple fragments rather than lumping them into one large implementation class.
- Override CRUD methods only when intentionally changing semantics; avoid calling back into the repository and causing recursion.
- Place transaction boundaries at the service layer when an operation coordinates multiple repositories or fragments.
- Use a custom base repository when changes apply to all repositories; reserve factory customization for deep infrastructure needs.
- Prefer the fragment-based model over the legacy repository-interface-based implementation naming.

Repository fragments let you extend repositories with reusable capabilities. When interfaces clearly describe functionality, implementations isolate persistence logic, and the main repository simply combines the needed fragments, the data access layer becomes easier to test, easier to evolve, and less tied to a monolithic implementation class.

## References

- [Spring Data Neo4j 8.1 – Custom Repository Implementations](https://docs.spring.io/spring-data/neo4j/reference/repositories/custom-implementations.html)
- [Spring Data Neo4j 8.1 – FAQ: Custom base repositories](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Data Commons – Custom Repository Implementations](https://docs.spring.io/spring-data/commons/reference/repositories/custom-implementations.html)
- [Spring Data Neo4j – Neo4jTemplate API](https://docs.spring.io/spring-data/data-neo4j/docs/current/api/org/springframework/data/neo4j/core/Neo4jTemplate.html)
