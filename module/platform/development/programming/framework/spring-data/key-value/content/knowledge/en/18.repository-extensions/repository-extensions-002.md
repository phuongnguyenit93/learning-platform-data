# Organizing Repository Fragments and Implementation Classes

Spring Data KeyValue provides repositories for basic storage operations, but applications often need additional business-specific behavior. Instead of bundling every extension into one large implementation class, Spring Data allows splitting repository behavior into **fragments**: each fragment consists of an interface describing the contract and a corresponding implementation class. The main repository composes the needed fragments, and Spring Data creates a proxy to combine them with the base repository functionality.

This organization keeps each extension clearly scoped, reusable, and independently testable. With Spring Data KeyValue, a fragment can use `KeyValueOperations` or `KeyValueTemplate` to execute queries and updates against the keyspace, while the main repository continues to provide CRUD operations.

## 1. A Repository Composed from Multiple Parts

A Spring Data repository is not necessarily a single interface mapped to a single implementation class. A repository proxy can combine:

- **Main repository interface**: declares the entity type, ID type, and query methods.
- **Repository fragment interface**: declares a group of extension behaviors.
- **Fragment implementation**: implements the methods declared in the fragment.
- **Store-specific base implementation**: provides base operations suited to the storage module, such as KeyValue repository operations.
- **Repository aspects and infrastructure**: adds other Spring Data mechanisms when configured.

```mermaid
flowchart TB
    A["PersonRepository"] --> B["Repository proxy"]
    A --> C["KeyValueRepository<Person, String>"]
    A --> D["PersonMaintenance fragment"]
    A --> E["PersonSearch fragment"]
    B --> F["KeyValue base implementation"]
    B --> G["PersonMaintenanceImpl"]
    B --> H["PersonSearchImpl"]
    F --> I["KeyValueOperations / adapter"]
    G --> I
    H --> I
```

The diagram illustrates composition at a conceptual level. Spring Data discovers the repository and fragment implementations, then creates a proxy that routes calls to the appropriate component.

## 2. Creating a Fragment Interface

Suppose an application manages `Person` entities in the `people` keyspace. The base repository already provides `findById`, `save`, `deleteById`, and other CRUD operations. We want to add a business behavior: rename a person only if they are active.

Example entity:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("people")
public class Person {

    @Id
    private String id;

    private String name;
    private boolean active;

    protected Person() {
    }

    public Person(String id, String name, boolean active) {
        this.id = id;
        this.name = name;
        this.active = active;
    }

    public String getId() { return id; }
    public String getName() { return name; }
    public boolean isActive() { return active; }

    public void rename(String newName) {
        if (newName == null || newName.isBlank()) {
            throw new IllegalArgumentException("Name must not be blank");
        }
        this.name = newName;
    }
}
```

Declare a fragment interface that describes only the behavior the repository needs to provide:

```java
public interface PersonMaintenance {

    boolean renameIfActive(String personId, String newName);
}
```

A fragment interface does not need to extend `Repository` or `CrudRepository`. It is a plain Java contract; the main repository extends this interface to include the behavior in the proxy.

## 3. Creating the Fragment Implementation Class

By Spring Data's default convention, the fragment implementation class is named after the interface plus the `Impl` suffix. For `PersonMaintenance`, the class name is `PersonMaintenanceImpl`:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;

public class PersonMaintenanceImpl implements PersonMaintenance {

    private final KeyValueOperations operations;

    public PersonMaintenanceImpl(KeyValueOperations operations) {
        this.operations = operations;
    }

    @Override
    public boolean renameIfActive(String personId, String newName) {
        Person person = operations.findById(personId, Person.class);

        if (person == null || !person.isActive()) {
            return false;
        }

        person.rename(newName);
        operations.update(person);
        return true;
    }
}
```

`KeyValueOperations` is the key-value operations abstraction; `KeyValueTemplate` implements this abstraction. Constructor injection lets the fragment receive the Spring-managed template/operations without creating a new adapter or Map itself.

The method performs these steps:

1. Find `Person` by ID in the keyspace for type `Person`.
2. Return `false` if not found or if the person is inactive.
3. Invoke the domain behavior `rename` to validate and change the name.
4. Persist the modified entity using `operations.update`.
5. Return `true` when the operation completes.

This example illustrates how a fragment coordinates with the KeyValue API. A read-modify-write sequence can still encounter concurrent updates; placing code in a fragment does not automatically make it a transaction or an atomic operation.

## 4. Composing the Fragment into the Main Repository

The main repository extends both the KeyValue abstraction and the fragment interface:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface PersonRepository
        extends KeyValueRepository<Person, String>, PersonMaintenance {
}
```

When Spring Data creates a proxy for `PersonRepository`, the proxy combines the built-in operations from `KeyValueRepository` with the `renameIfActive` method from the `PersonMaintenance` fragment.

The application can call both sets of behavior through the same repository bean:

```java
Person person = new Person("p-101", "An", true);
personRepository.save(person);

boolean renamed = personRepository.renameIfActive("p-101", "An Nguyen");

Person updated = personRepository.findById("p-101")
    .orElseThrow();
```

The service does not need to know that `renameIfActive` resides in `PersonMaintenanceImpl`. It works against the repository contract.

## 5. Implementation Discovery Conventions

Spring Data locates fragment implementations using naming conventions and repository scanning scope. With the default `Impl` suffix:

| Fragment interface | Implementation class by convention |
|---|---|
| `PersonMaintenance` | `PersonMaintenanceImpl` |
| `PersonSearch` | `PersonSearchImpl` |
| `PersonExport` | `PersonExportImpl` |

To make discovery unambiguous:

- Place the implementation in a package where Spring Data can discover it alongside the repository/fragment interface.
- Keep the class name matching the fragment interface name and the configured suffix.
- Ensure Spring can instantiate the implementation, typically via constructor injection.
- Do not manually register an extra bean that duplicates an implementation already discovered by Spring Data.

The default implementation suffix is `Impl`. Some repository configurations allow changing the suffix via an implementation postfix configuration attribute. If the project customizes the suffix, the implementation class name must match that configuration. Check the attributes of the repository configuration annotation in the Spring Data KeyValue version you are using.

If multiple classes have the same fragment implementation name across different packages, Spring may discover the wrong one or encounter a bean conflict. When necessary, use explicit bean names and appropriate fragment/repository configuration to identify the right implementation.

## 6. Splitting a Repository into Multiple Fragments

When a repository has multiple groups of behaviors, separate them into fragments by responsibility:

```java
public interface PersonMaintenance {
    boolean renameIfActive(String personId, String newName);
}
```

```java
import java.util.List;

public interface PersonSearch {
    List<Person> findActivePeopleByPrefix(String prefix);
}
```

```java
import java.util.List;

public interface PersonExport {
    List<Person> loadForExport();
}
```

Each interface has its own implementation:

```text
PersonMaintenance       -> PersonMaintenanceImpl
PersonSearch            -> PersonSearchImpl
PersonExport            -> PersonExportImpl
```

The main repository composes the required fragments:

```java
public interface PersonRepository extends
        KeyValueRepository<Person, String>,
        PersonMaintenance,
        PersonSearch,
        PersonExport {
}
```

Each fragment should have a cohesive set of responsibilities. For example, advanced search belongs to `PersonSearch`; changing status or details belongs to `PersonMaintenance`; exporting data belongs to `PersonExport`. This separation allows modifying one group of behaviors with minimal impact on the others.

## 7. Composition Order and Duplicate Method Signatures

The order in which fragments are declared on the repository interface matters when multiple components provide methods with the same signature. Fragments are composed in declaration order; a fragment appearing earlier takes higher precedence when method conflicts occur.

For example, two fragments both declare `findVisiblePeople()`:

```java
import java.util.List;

public interface PublicPersonSearch {
    List<Person> findVisiblePeople();
}

public interface AdminPersonSearch {
    List<Person> findVisiblePeople();
}
```

If the repository declares:

```java
public interface PersonRepository extends
        KeyValueRepository<Person, String>,
        AdminPersonSearch,
        PublicPersonSearch {
}
```

then the earlier fragment takes higher precedence in the composition. Even so, the best design avoids having two unrelated fragments expose the same signature with different meanings. Name methods after specific business behaviors so readers clearly see which method is called.

A fragment can also declare a method matching a base repository implementation method to customize its behavior. This is an intentional extension point; check composition order and write tests to verify the proxy actually invokes the intended implementation.

## 8. Using `KeyValueOperations` Inside a Fragment

Fragment implementations often need to access the store. Prefer depending on the `KeyValueOperations` abstraction instead of coupling tightly to a Map or internal adapter structure:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.query.Criteria;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

public class PersonSearchImpl implements PersonSearch {

    private final KeyValueOperations operations;

    public PersonSearchImpl(KeyValueOperations operations) {
        this.operations = operations;
    }

    @Override
    public List<Person> findActivePeopleByPrefix(String prefix) {
        KeyValueQuery<Criteria> query = new KeyValueQuery<>(
            Criteria.where("status").is("ACTIVE")
        );

        List<Person> result = new ArrayList<>();
        operations.find(query, Person.class).forEach(person -> {
            if (person.getName() != null && person.getName().startsWith(prefix)) {
                result.add(person);
            }
        });
        return result;
    }
}
```

This example illustrates how a fragment uses the general query API and then applies an additional prefix filter in the Java layer. It may have to scan every Person with status `ACTIVE`, so it is only appropriate when the result set size is bounded. If the query engine supports a suitable prefix condition, consider pushing the condition down into the query instead of filtering manually.

Depending on `KeyValueOperations` keeps the fragment less coupled to `MapKeyValueAdapter`. When changing adapters, the fragment can remain unchanged if the new adapter implements the same operations contract.

## 9. Configuring Repository Discovery

For Map repositories, the application can enable repository scanning with `@EnableMapRepositories`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackageClasses = PersonRepository.class)
public class KeyValueRepositoryConfiguration {
}
```

The package containing `PersonRepository` serves as the scanning starting point. The fragment interface and implementation should be placed in packages that repository discovery can locate according to Spring Data conventions.

In a Spring Boot application or with other repository configurations, ensure only the appropriate configuration registers the corresponding repository. If a repository is not discovered, check package scanning and bean infrastructure before modifying the fragment implementation.

## 10. Fragment or Custom Repository Base Class?

Fragments and custom base classes address two different scopes:

| Criterion | Repository fragment | Custom base class |
|---|---|---|
| Scope | One or a few repositories needing specific behavior | Typically applies to all repositories under the configuration |
| Organization | Multiple interfaces and implementations by responsibility | One custom base class extending the appropriate base implementation |
| Reusability | Selectively composed into repositories | Applied broadly via configuration |
| Suitable when | Behavior belongs to one domain or a group of repositories | You want to change shared base repository behavior |
| Configuration | Repository extends the fragment interface | Repository configuration specifies `repositoryBaseClass` if supported by the annotation |

Configuring a base class is an infrastructure-level extension point, not a replacement for fragments for all business needs. If only one repository needs a specialized method, a fragment usually keeps the blast radius clearer.

## 11. Testing Repository Fragments

Integration tests should invoke custom methods through the repository proxy, not merely by instantiating `PersonMaintenanceImpl` directly. That way, the test verifies that Spring Data discovered the fragment and wired the implementation properly.

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class PersonRepositoryFragmentTest {

    @Autowired
    PersonRepository repository;

    @Test
    void invokesCustomFragmentThroughRepositoryProxy() {
        repository.save(new Person("p-101", "An", true));

        assertThat(repository.renameIfActive("p-101", "An Nguyen"))
            .isTrue();

        assertThat(repository.findById("p-101"))
            .hasValueSatisfying(person ->
                assertThat(person.getName()).isEqualTo("An Nguyen")
            );
    }

    @Test
    void doesNotRenameInactivePerson() {
        repository.save(new Person("p-102", "Binh", false));

        assertThat(repository.renameIfActive("p-102", "Binh Nguyen"))
            .isFalse();
    }
}
```

The example requires an application context with Map repositories configured. If tests share a Map store, clean up data or use distinct IDs so tests do not depend on execution order. Additional tests can verify fragment discovery, multiple fragments working together, and duplicate method signatures dispatching in the expected order.

## 12. Common Pitfalls

**Misnaming the implementation.** With the default suffix, fragment `PersonMaintenance` requires implementation `PersonMaintenanceImpl`. Naming it `PersonRepositoryImpl` does not follow the corresponding fragment convention.

**Implementation outside the discovery scope.** Check the repository package, fragment package, and configuration scanning rules.

**Forgetting to have the main repository extend the fragment interface.** Having the implementation class alone is not enough; the repository must compose the fragment interface for the method to appear on the proxy.

**Creating `KeyValueTemplate` manually inside the implementation.** Doing so may create a store or adapter different from the one the repository uses. Inject the Spring-managed `KeyValueOperations`/template.

**Putting all behavior into one large fragment.** A fragment loses the benefit of separation if it contains search, export, update, and unrelated logic. Split by business responsibility.

**Two fragments sharing a method signature without controlling order.** Composition has precedence rules; avoid conflicts or verify precedence with tests.

**Confusing a fragment with a transaction.** A custom method can perform multiple reads/writes and remains subject to the adapter's concurrency and atomicity limits.

**Manual filtering on large datasets.** If a fragment loads all entities and filters in Java, evaluate memory and time costs; prefer letting a capable query engine handle the conditions.

## 13. Checklist for Organizing Repository Extensions

- Each fragment interface describes a cohesive group of related behaviors.
- The main repository extends exactly the fragments it needs.
- Implementation names follow the fragment interface + suffix convention.
- Implementations are discovered within the appropriate package/configuration scope.
- Constructor injection receives the Spring-managed `KeyValueOperations` or template.
- Business logic is placed in the appropriate fragment and uses domain methods to protect invariants.
- Composition order is defined if duplicate method signatures exist.
- Custom base classes are used only when base behavior must change across a broad scope.
- Tests invoke custom methods through the repository proxy against the real adapter.
- Query, concurrency, and transaction limitations of the KeyValue adapter have been evaluated.

Repository fragments help extend Spring Data KeyValue by small, focused responsibilities: the interface defines the contract, the implementation executes the behavior, and the main repository composes fragments with base CRUD operations. When you follow discovery conventions, depend on `KeyValueOperations`, and test through the proxy, extensions become easier to reuse and less tightly coupled to the storage backend.
