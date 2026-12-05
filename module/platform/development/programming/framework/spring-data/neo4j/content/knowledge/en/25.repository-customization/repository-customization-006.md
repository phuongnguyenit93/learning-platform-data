# Choosing a Base Repository Class When Changing Shared Behavior

Spring Data Neo4j (SDN) builds repository proxies from the interfaces declared by the application. Most CRUD operations are handled by the default base class **SimpleNeo4jRepository**. When multiple repositories need the same policy or implementation behavior, you can replace this base class with a custom one.

For example, an application has many node types and wants to prevent business code from accidentally calling **findAll()** to load every node of a label. Instead of modifying each repository individually, you can create a base class extending **SimpleNeo4jRepository**, override **findAll()**, and register that class via **repositoryBaseClass**. All configured repositories will then use the new base class.

What matters is choosing the right extension mechanism:

- **Custom repository fragment** adds functionality to one or a selected group of repositories.
- **Custom repository base class** changes the shared default implementation for repositories belonging to the same scan configuration.
- **Base repository interface** standardizes the methods exposed by child repositories; it does not provide implementation itself.

After this lesson, you will be able to:

- Explain the role of **SimpleNeo4jRepository** in a repository proxy.
- Distinguish between repository fragments, base interfaces, and base classes.
- Extend **SimpleNeo4jRepository<T, ID>** with the proper SDN constructor.
- Register a custom class using **@EnableNeo4jRepositories(repositoryBaseClass = ...)**.
- Override default methods while preserving remaining repository operations.
- Identify the scope of application, transactions, and checks needed at application startup.

## 1. How Does a Repository Proxy Use the Base Class?

When an application declares:

~~~java
public interface PersonRepository
        extends Neo4jRepository<Person, Long> {
}
~~~

Spring Data does not require you to write a **PersonRepositoryImpl** class for standard CRUD operations. The repository infrastructure builds a proxy combining multiple components:

1. The store's base repository implementation class.
2. Extension features provided by Spring Data, such as Query by Example.
3. Application-supplied repository fragments.
4. Query methods derived from method names or declared with **@Query**.

In SDN, the default CRUD implementation class is **SimpleNeo4jRepository<T, ID>**. It provides operations such as **save**, **findById**, **findAll**, **delete**, and pagination/sorting methods.

When a default behavior must change broadly, a custom base class lets you inherit the existing implementation and override only the methods that need to change. All other methods continue to use the behavior of **SimpleNeo4jRepository**.

## 2. Distinguishing the Three Ways to Extend a Repository

| Mechanism | Purpose | Scope |
|---|---|---|
| Repository fragment | Add a group of custom business or query methods | Any repository extending the fragment |
| Base repository interface | Define a shared API or restrict exposed methods | Any repository extending the interface |
| Custom repository base class | Change the default implementation, optionally overriding shared CRUD | Repositories belonging to a configuration with **repositoryBaseClass** |

### Repository Fragments When Only Selected Repositories Need Custom Behavior

For example, only the person repository needs a specialized graph search criterion:

~~~java
package com.acme.graph.repository;

import java.util.List;

import com.acme.graph.domain.Person;

public interface PersonGraphSearch {
    List<Person> findPeopleConnectedTo(String personCode);
}
~~~

~~~java
package com.acme.graph.repository;

import java.util.List;
import java.util.Map;

import org.springframework.data.neo4j.core.Neo4jTemplate;

import com.acme.graph.domain.Person;

public class PersonGraphSearchImpl implements PersonGraphSearch {

    private final Neo4jTemplate neo4jTemplate;

    public PersonGraphSearchImpl(Neo4jTemplate neo4jTemplate) {
        this.neo4jTemplate = neo4jTemplate;
    }

    @Override
    public List<Person> findPeopleConnectedTo(String personCode) {
        String cypher = """
            MATCH (source:Person {personCode: $personCode})
                  -[:KNOWS*1..2]-
                  (candidate:Person)
            RETURN DISTINCT candidate
            """;

        return neo4jTemplate.findAll(
            cypher,
            Map.of("personCode", personCode),
            Person.class
        );
    }
}
~~~

~~~java
package com.acme.graph.repository;

import org.springframework.data.neo4j.repository.Neo4jRepository;

import com.acme.graph.domain.Person;

public interface PersonRepository
        extends Neo4jRepository<Person, Long>, PersonGraphSearch {
}
~~~

A repository receives the capability only when it extends the fragment interface. The default implementation name appends the **Impl** suffix to the fragment name. A different suffix can be configured via **repositoryImplementationPostfix**, while fragments remain the right choice for adding capabilities selectively.

### Base Repository Interfaces When Standardizing an API

A generic interface can define a shared repository contract:

~~~java
import org.springframework.data.repository.NoRepositoryBean;
import org.springframework.data.neo4j.repository.Neo4jRepository;

@NoRepositoryBean
public interface BaseGraphRepository<T, ID>
        extends Neo4jRepository<T, ID> {
}
~~~

**@NoRepositoryBean** instructs Spring Data not to create a repository proxy directly for this generic interface. Concrete repositories still extend it:

~~~java
public interface PersonRepository
        extends BaseGraphRepository<Person, Long> {
}
~~~

A base interface is useful for centralizing common supertypes or method signatures. However, if you need to change how **findAll()**, **save()**, or another default CRUD method is implemented across many repositories, declaring an interface alone is not enough. In that case, you need a custom base class.

## 3. Extending SimpleNeo4jRepository

A custom SDN base class must extend **SimpleNeo4jRepository<T, ID>**. The superclass constructor accepts two arguments:

- **Neo4jOperations**: the API for interacting with Neo4j; the standard implementation is provided by **Neo4jTemplate**.
- **Neo4jEntityInformation<T, ID>**: metadata about the entity and ID type managed by the repository.

This is the constructor that must be preserved so the repository factory can instantiate the custom base class:

~~~java
package com.acme.graph.repository.support;

import org.springframework.data.neo4j.core.Neo4jOperations;
import org.springframework.data.neo4j.repository.support.Neo4jEntityInformation;
import org.springframework.data.neo4j.repository.support.SimpleNeo4jRepository;

public class GuardedNeo4jRepository<T, ID>
        extends SimpleNeo4jRepository<T, ID> {

    public GuardedNeo4jRepository(
            Neo4jOperations neo4jOperations,
            Neo4jEntityInformation<T, ID> entityInformation) {

        super(neo4jOperations, entityInformation);
    }
}
~~~

Do not instantiate **Neo4jTemplate** or **Neo4jEntityInformation** yourself inside the constructor. The repository factory passes the appropriate instances for each repository. The constructor must forward both arguments directly to the superclass constructor.

The examples in this lesson use imperative repositories. If your application uses reactive repositories, the corresponding base class is **SimpleReactiveNeo4jRepository<T, ID>**; its constructor accepts **ReactiveNeo4jOperations** and **Neo4jEntityInformation<T, ID>**, and it is registered with **@EnableReactiveNeo4jRepositories(repositoryBaseClass = ...)**. Do not use the imperative class for reactive repositories.

## 4. Example: Blocking Unbounded findAll()

In a large graph, calling **findAll()** can load far more nodes than a screen or service needs. You can establish a shared policy: disallow loading all nodes with an unfiltered method, forcing callers to use filtered queries or pagination.

Override the method in the base class:

~~~java
package com.acme.graph.repository.support;

import java.util.List;

import org.springframework.data.neo4j.core.Neo4jOperations;
import org.springframework.data.neo4j.repository.support.Neo4jEntityInformation;
import org.springframework.data.neo4j.repository.support.SimpleNeo4jRepository;
import org.springframework.transaction.annotation.Transactional;

public class GuardedNeo4jRepository<T, ID>
        extends SimpleNeo4jRepository<T, ID> {

    public GuardedNeo4jRepository(
            Neo4jOperations neo4jOperations,
            Neo4jEntityInformation<T, ID> entityInformation) {

        super(neo4jOperations, entityInformation);
    }

    @Override
    @Transactional(readOnly = true)
    public List<T> findAll() {
        throw new UnsupportedOperationException(
            "Unbounded findAll() is disabled. "
            + "Use a filtered query or pagination instead."
        );
    }
}
~~~

This class alters only the behavior of the **no-argument findAll()**. Other methods such as **findById**, **findAll(Pageable)**, **findAll(Sort)**, **save**, and **delete** continue to use the inherited implementation unless the application explicitly overrides them as well.

This is a protective policy at the repository layer. It does not replace sound search API design: services should still use derived finders, **@Query**, or **Pageable** methods to bound result sizes.

## 5. Registering the Custom Base Class

After creating the base class, configure repository scanning so Spring Data uses it:

~~~java
package com.acme.graph.config;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.repository.config.EnableNeo4jRepositories;

import com.acme.graph.repository.support.GuardedNeo4jRepository;

@Configuration
@EnableNeo4jRepositories(
    basePackages = "com.acme.graph.repository",
    repositoryBaseClass = GuardedNeo4jRepository.class
)
public class Neo4jRepositoryConfiguration {
}
~~~

The **repositoryBaseClass** attribute specifies the base class used to create repository proxies under this configuration. Every repository discovered in the **com.acme.graph.repository** package will use **GuardedNeo4jRepository** as its base implementation.

Concrete repositories are still declared as usual:

~~~java
package com.acme.graph.repository;

import java.util.List;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import com.acme.graph.domain.Person;

public interface PersonRepository
        extends Neo4jRepository<Person, Long> {

    List<Person> findByCity(String city);
}
~~~

When Spring creates **PersonRepository**, the proxy uses **GuardedNeo4jRepository<Person, Long>** as its base implementation. Calls to **findAll()** hit the overridden method; calls to **findByCity()** continue to be handled by derived query generation.

If an application has multiple **@EnableNeo4jRepositories** configurations scanning different packages, specify **repositoryBaseClass** on each configuration where the policy should apply. The scope of the base class is tied to the repository scanning configuration and does not implicitly cover every repository across the entire application.

In a Spring Boot application, avoid creating two overlapping scan configurations for the same package. Choose one clear repository configuration point and verify that each repository proxy is created exactly once.

## 6. Changing CRUD Methods and Transactions

Other CRUD methods can be overridden if shared behavior genuinely needs to change. For example, when overriding **save()** to add pre-save validation, preserve the exact generic signature:

~~~java
@Override
@Transactional
public <S extends T> S save(S entity) {
    validateBeforeSave(entity);
    return super.save(entity);
}

protected <S extends T> void validateBeforeSave(S entity) {
    // Apply common rules if any.
}
~~~

In this example, **save()** still returns the instance returned by the superclass. Never discard the return value of **super.save(entity)**, because SDN may update the ID or version during saving.

Notes on transactions:

- CRUD methods provided by **SimpleNeo4jRepository** already carry their corresponding transaction configuration. Do not generalize that every derived query or custom query is read-only by default.
- When overriding a method, declare **@Transactional(readOnly = true)** for read-only operations and **@Transactional** for write operations when transaction boundaries need to be explicit.
- If the new method invokes multiple repository or template operations and requires atomicity, place the transaction on the appropriate method.
- Do not open a Driver session or transaction manually inside the base class when already using SDN's transaction infrastructure.
- When overriding a method with underlying behavior, call **super** if you want to keep the default logic; replace it completely only when you fully understand the responsibilities handled by the original implementation.

A custom base class becomes shared infrastructure. A change in it can affect every repository under that configuration, so evaluate compatibility carefully before overriding core CRUD methods.

## 7. Precedence Order Between Base Class and Fragments

Spring Data repositories are composed from fragments. Custom fragments take precedence over the base implementation and repository aspects. This allows a specific repository to override shared behavior when a business exception is warranted.

Example:

- **GuardedNeo4jRepository** blocks **findAll()** for all repositories in the configuration.
- A dedicated fragment can provide a specialized search method for one repository.
- If a fragment implements the same method signature as the base implementation, the fragment can take precedence when the proxy resolves the call.

Use a base class for truly universal policies. If only a few repositories need different behavior, consider a fragment instead of adding entity-name conditionals to the base class.

## 8. When Should You Choose a Base Class?

| Need | Suitable extension approach |
|---|---|
| Block a default CRUD method across all configured repositories | Custom repository base class |
| Add a search method solely for PersonRepository | Repository fragment |
| Share a group of custom methods across several repositories | Reusable repository fragment |
| Standardize supertypes or restrict the API exposed by repositories | Base repository interface with **@NoRepositoryBean** |
| Deeply customize proxy creation, advisors, or factory behavior | RepositoryFactoryCustomizer or custom factory bean |

Do not choose a base class just to add an isolated method to a single repository. Every change to a base class has a wider blast radius and increases the responsibilities of the foundational layer.

## 9. Common Mistakes

**Wrong superclass constructor.** The custom base class constructor must accept **Neo4jOperations** and **Neo4jEntityInformation<T, ID>** and forward them to **super(...)**. Missing a compatible constructor can prevent the repository factory from initializing the proxy.

**Confusing repositoryBaseClass with repositoryImplementationPostfix.** **repositoryBaseClass** selects the base implementation class. **repositoryImplementationPostfix** only adjusts the implementation name suffix when Spring Data scans for repository fragments.

**Applying the wrong scope.** The base class applies only to repositories created by the corresponding **@EnableNeo4jRepositories** configuration. Check package scanning if a repository does not pick up the new behavior.

**Forgetting @NoRepositoryBean on a generic base interface.** Spring may try to create a repository directly from an interface whose type parameters are not concrete. Use **@NoRepositoryBean** on intermediate generic interfaces.

**Overriding CRUD without preserving the method contract.** Keep the generic types, return type, transaction behavior, and method semantics intact. When modifying **save()**, account for immutable entities, IDs, and versions.

**Replacing all behavior without calling super.** Without calling **super**, SDN's default logic does not run. Only do this when the new implementation genuinely replaces that entire responsibility.

**Having multiple repository configurations scan the same package.** Overlapping configurations can cause duplicate repository registration or unpredictable behavior. Keep scanning scopes cleanly organized.

**Putting entity-specific rules into the base class.** A base class should not contain conditionals tied to entity class names or a single repository's business rules. Use fragments to isolate special cases.

## 10. Self-Check

1. What role does **SimpleNeo4jRepository<T, ID>** play in a repository proxy?
2. Which argument types must a custom repository base class constructor accept?
3. How does **repositoryBaseClass** differ from **repositoryImplementationPostfix**?
4. When should you use a repository fragment instead of a custom base class?
5. Why does a generic base repository interface need **@NoRepositoryBean**?
6. When overriding **save()**, why should you preserve the return type and return the result from **super.save(entity)**?
7. What determines the scope of application of a custom base class?

**Hands-on exercise:** Build **GuardedNeo4jRepository<T, ID>** extending **SimpleNeo4jRepository<T, ID>** and override **findAll()** to block unbounded reads. Register the class via **@EnableNeo4jRepositories(repositoryBaseClass = ...)**. Create two repositories **PersonRepository** and **MovieRepository**, verify both enforce the new policy while **findByCity()**, **findByTitle()**, **findById()**, and **findAll(Pageable)** continue to work. Then create a repository fragment exclusively for PersonRepository and compare the blast radius of both mechanisms.

## References

- [Spring Data Neo4j — Custom Repository Implementations](https://docs.spring.io/spring-data/neo4j/reference/repositories/custom-implementations.html)
- [Spring Data Neo4j — FAQ: Custom base repositories](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Spring Data Neo4j API — SimpleNeo4jRepository](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/repository/support/SimpleNeo4jRepository.html)
- [Spring Data Neo4j API — EnableNeo4jRepositories](https://docs.spring.io/spring-data/neo4j/docs/8.1.x/api/org/springframework/data/neo4j/repository/config/EnableNeo4jRepositories.html)
- [Spring Data Neo4j API — Neo4jEntityInformation](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/repository/support/Neo4jEntityInformation.html)
