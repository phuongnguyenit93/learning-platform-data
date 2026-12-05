# Enabling Map Repositories with `@EnableMapRepositories`

Spring Data KeyValue provides repositories backed by key-value data structures. With Map repositories, an application can store and query entities in a `Map` directly inside the Java process. The `@EnableMapRepositories` annotation enables this repository infrastructure, scans for repository interfaces in the specified packages, and connects them to `KeyValueTemplate`.

A Map repository configuration is well suited for learning examples, testing, simple caching, or transient data tied to the application lifecycle. The default backend is `ConcurrentHashMap`, so data resides in the process memory. It does not automatically persist across application restarts and is not automatically shared across multiple instances.

## 1. Role of `@EnableMapRepositories`

`@EnableMapRepositories` resides in the `org.springframework.data.map.repository.config` package. Place the annotation on a Spring configuration class to enable discovery and registration of Map repositories.

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories
public class KeyValueConfiguration {
}
```

When no packages are declared, Spring Data scans the package containing the class annotated with `@EnableMapRepositories` and its subpackages according to repository scanning rules. Therefore, if `KeyValueConfiguration` is located in `com.example.config` while the repositories are in `com.example.people.repository`, the default configuration may fail to find the repositories. Place the configuration class in an appropriate parent package or explicitly declare the packages to scan.

This annotation registers the Map repository infrastructure and uses `KeyValueTemplate` as the data access layer. In the default configuration, the template is referenced by the bean name `mapKeyValueTemplate` and the Map backing store uses `ConcurrentHashMap`.

## 2. Specifying Repository Packages

There are three common ways to specify the packages to scan:

| Attribute | Usage | When Appropriate |
|---|---|---|
| `value` | `@EnableMapRepositories("com.example.repository")` | Shorthand syntax for one or more packages |
| `basePackages` | `@EnableMapRepositories(basePackages = "com.example.repository")` | When specifying packages explicitly as strings |
| `basePackageClasses` | `@EnableMapRepositories(basePackageClasses = PersonRepository.class)` | When using Java types to avoid package name typos |

Example using `basePackageClasses`:

```java
@Configuration
@EnableMapRepositories(basePackageClasses = PersonRepository.class)
public class KeyValueConfiguration {
}
```

The package containing `PersonRepository` will be used as the starting point for scanning. In large applications, a dedicated marker interface or class in the repository package can be used to keep the configuration independent of a specific repository.

If you only want to scan a specific group of repositories, restrict the package scope explicitly. Setting an overly broad scan scope can cause Spring to accidentally pick up repositories belonging to other modules or persistence types, leading to hard-to-control configurations.

## 3. Declaring an Entity Stored in a Map

An entity requires an identifier property annotated with `@Id`. `@KeySpace` specifies the keyspace to which the entity belongs. If no custom keyspace is declared, Spring Data KeyValue derives the keyspace from the entity type by default.

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("people")
public class Person {

    @Id
    private String id;

    private String firstName;
    private String lastName;

    public Person() {
    }

    public Person(String id, String firstName, String lastName) {
        this.id = id;
        this.firstName = firstName;
        this.lastName = lastName;
    }

    public String getId() {
        return id;
    }

    public String getFirstName() {
        return firstName;
    }

    public String getLastName() {
        return lastName;
    }

    public void setId(String id) {
        this.id = id;
    }

    public void setFirstName(String firstName) {
        this.firstName = firstName;
    }

    public void setLastName(String lastName) {
        this.lastName = lastName;
    }
}
```

With the entity above, `people` is the keyspace and the value of `id` is the key identifying a record within that keyspace. The logical structure can be visualized as follows:

```text
people
  ├── p-101 -> Person(id=p-101, firstName=An, lastName=Nguyen)
  └── p-102 -> Person(id=p-102, firstName=Mai, lastName=Tran)
```

Keyspaces separate groups of data. An ID should be stable and unique within its corresponding keyspace. Frequently changing properties such as a name or status should not be used as an ID.

## 4. Creating a Repository Interface

Map repositories are built on top of `KeyValueTemplate` and can use familiar Spring Data repository abstractions. For example:

```java
import java.util.List;

import org.springframework.data.repository.CrudRepository;

public interface PersonRepository extends CrudRepository<Person, String> {

    List<Person> findByLastName(String lastName);
}
```

The two generic parameters of `CrudRepository` are the entity type and the ID type, respectively. In this example, the entity is `Person` and the ID is `String`, matching the `id` property.

The `findByLastName` method is a derived query: Spring Data parses the method name and generates a query based on the `lastName` property. Map repositories use the default query creator and query engine to handle the query expressions, filtering, and sorting supported by that configuration. This is the query mechanism of Spring Data KeyValue, not SQL statements.

You do not need to annotate each interface with `@Repository` just to enable the repository. `@EnableMapRepositories` detects matching interfaces in the configured packages and registers the repository beans for Spring to manage.

## 5. Using the Repository in an Application

Once the repository is registered, it can be injected into a service or another Spring bean:

```java
import java.util.List;
import java.util.Optional;

import org.springframework.stereotype.Service;

@Service
public class PersonService {

    private final PersonRepository personRepository;

    public PersonService(PersonRepository personRepository) {
        this.personRepository = personRepository;
    }

    public Person create(String id, String firstName, String lastName) {
        return personRepository.save(new Person(id, firstName, lastName));
    }

    public Optional<Person> find(String id) {
        return personRepository.findById(id);
    }

    public List<Person> findByLastName(String lastName) {
        return personRepository.findByLastName(lastName);
    }

    public void delete(String id) {
        personRepository.deleteById(id);
    }
}
```

Common operations include:

| Operation | Repository API | Meaning |
|---|---|---|
| Save or update | `save(entity)` | Stores the entity by ID |
| Find by ID | `findById(id)` | Returns an `Optional` containing the entity if found |
| List all | `findAll()` | Retrieves the entities managed by the repository |
| Count | `count()` | Counts the number of entities |
| Delete by ID | `deleteById(id)` | Deletes the entity with the matching ID |
| Query by property | `findByLastName(value)` | Uses the derived query declared on the interface |

In the example above, the ID is explicitly passed when creating the entity. This clearly illustrates how keys are used to locate data. If you want IDs to be generated automatically, check the ID generation mechanism and supported ID types for the version of Spring Data KeyValue you are using.

## 6. Customizing the Map Backing Store

`@EnableMapRepositories` uses `ConcurrentHashMap` as the underlying Map storage structure by default. A different Map type can be specified using the `mapType` attribute:

```java
import java.util.concurrent.ConcurrentHashMap;

@Configuration
@EnableMapRepositories(
    basePackageClasses = PersonRepository.class,
    mapType = ConcurrentHashMap.class
)
public class KeyValueConfiguration {
}
```

The example above explicitly states the default value to make the configuration easier to read. When choosing another Map type, consider concurrent access support, key comparison semantics, performance, and the adapter's requirements. The chosen Map type must satisfy the contract required by the adapter.

The `mapType` attribute is ignored when the application context already contains a matching `KeyValueTemplate` or when `keySpaceStoreRef` is configured to use a custom `KeySpaceStore`. In those cases, the backend is determined by the provided template or store.

### Providing an Explicit `KeyValueTemplate`

When you need to create the adapter manually, initialize the store with pre-existing data, or adjust template settings, you can declare the infrastructure beans explicitly:

```java
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(
    basePackageClasses = PersonRepository.class,
    keyValueTemplateRef = "mapKeyValueTemplate"
)
public class KeyValueConfiguration {

    @Bean
    KeyValueOperations mapKeyValueTemplate() {
        return new KeyValueTemplate(mapKeyValueAdapter());
    }

    @Bean
    KeyValueAdapter mapKeyValueAdapter() {
        return new MapKeyValueAdapter(ConcurrentHashMap.class);
    }
}
```

`KeyValueAdapter` encapsulates operations on the underlying storage structure. `KeyValueTemplate` uses the adapter to execute read, write, and query operations. The repository references the `KeyValueOperations` bean via `keyValueTemplateRef`; the value here matches the bean name `mapKeyValueTemplate`.

When using an explicit configuration, ensure that the bean name in `keyValueTemplateRef` matches the registered bean exactly. If configuring multiple repository groups that use different templates, specify the corresponding template for each group to avoid wiring them to the wrong backend.

### Extending Keyspace Storage

In Spring Data KeyValue versions that support `KeySpaceStore`, `@EnableMapRepositories` provides the `keySpaceStoreRef` attribute to reference a custom keyspace store bean. `KeySpaceStore` supplies a Map per keyspace, allowing you to change where data is held while still using the Map repository mechanism.

This is an extension point for custom adapters or storage structures. Check the API of the version in use before applying it, as `keySpaceStoreRef` was added in newer versions. When a custom store is specified, the default `mapType` setting no longer determines the backend.

## 7. Querying and Limitations of Map Repositories

Map repositories support derived queries from method names. For example, `findByLastName` describes a condition based on an entity property. The query engine executes queries against keyspace data according to the Map adapter's mechanism.

When more complex queries are needed, Spring Data KeyValue allows customizing `QueryEngineFactory` and `QueryCreator` through the corresponding attributes of `@EnableMapRepositories`. Both components must be compatible: the query engine must be able to handle the expressions produced by the query creator. Replacing one component alone without checking the contract between them can break queries.

Map repositories do not provide the full capabilities of a database management system. You should not assume that every query pattern has indexes, joins, multi-record transactions, or the optimization capabilities of a dedicated database. As data volume grows, property-based queries may have to scan many elements, with cost depending on the query engine and Map structure.

## 8. Data Lifecycle and Durability

With the default configuration, data is held in a Map inside JVM memory. This leads to important operational characteristics:

- Data is typically lost when the process stops or restarts.
- Each application instance has its own Map region; instances do not automatically synchronize data with one another.
- `ConcurrentHashMap` supports concurrent access at the Map structure level, but this does not automatically turn a read-modify-write sequence on an entity into an atomic transaction.
- Data does not automatically have backups, crash recovery, or durable storage.
- Clearing data or reinitializing the context should be considered in light of the lifecycle of the application and store beans.

Therefore, Map repositories are useful for tests, demos, temporary caches, or data that can be reconstructed. Do not use this default configuration as the sole source of truth for business data that requires long-term persistence. When durability, cross-instance sharing, transactions, or recovery capabilities are required, choose a backend that satisfies those requirements and use the corresponding adapter.

## 9. Common Configuration Errors

**Repository not discovered.** Check the interface's package and the scan scope in `@EnableMapRepositories`. If the configuration class is outside the repository package, declare `basePackages` or `basePackageClasses`.

**`KeyValueOperations` or template not found.** If configuring the template manually, verify that the bean is registered and its name matches `keyValueTemplateRef`. When using the default configuration, avoid declaring a reference to a non-existent bean name.

**Mismatched ID type.** The second type parameter of `CrudRepository<Person, String>` must match the type of the property annotated with `@Id`. Also verify ID values when calling `findById`, `save`, and `deleteById`.

**Derived query does not match property.** Property names in query methods must match the entity model, for example `findByLastName` corresponds to `lastName`. A method name that is valid Java syntax does not guarantee it points to a valid entity property.

**Data disappears after restart.** This is the expected behavior of an in-memory Map. Determine whether the data can be regenerated or whether you need to switch to a durable backend.

**Multiple instances see different data.** Each process has its own Map. To share state, use a shared data store instead of the default local Map.

## 10. Configuration Checklist

Before using Map repositories, confirm that:

1. The module has a Spring Data KeyValue dependency compatible with the application's Spring Data version.
2. A configuration class is annotated with `@EnableMapRepositories`.
3. The packages containing repositories are within the scan scope.
4. Entities have `@Id` with an appropriate data type; keyspaces are explicitly declared if a custom name is needed.
5. Repository interfaces extend the appropriate abstraction and declare the correct ID type.
6. The template name is referenced accurately if a custom `KeyValueTemplate` is configured.
7. Query methods reference valid entity properties.
8. The development team understands that default Map data exists only in the process memory.

## References

- [Map Repositories — Spring Data KeyValue Reference](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/repository/map-repositories.html)
- [Template API — Spring Data KeyValue Reference](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/template.html)
- [EnableMapRepositories — Spring Data KeyValue API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/map/repository/config/EnableMapRepositories.html)
