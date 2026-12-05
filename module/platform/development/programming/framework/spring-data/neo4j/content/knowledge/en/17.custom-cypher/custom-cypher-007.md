# Named Queries and Configuration Locations Across Versions

## Lesson Objectives

After this lesson, you can:

- Explain what a named query in Spring Data Neo4j (SDN) is and at which layer it is looked up.
- Organize Cypher statements in a `.properties` file instead of writing them directly in the repository.
- Name keys correctly according to the entity and repository method name.
- Configure the named query file location using `namedQueriesLocation` across the appropriate SDN versions.
- Distinguish Spring Data named queries from `@Query`, derived queries, and JPA named query mechanisms.

## 1. What Is a Named Query?

When a repository method needs to execute a Cypher query, SDN can obtain the query from several sources. Common approaches are writing it directly with the `@Query` annotation or letting Spring Data derive the query from the method name. Another option is storing Cypher statements in an application properties file and letting the repository reference them by method name. This approach is called a *named query*.

For example, a repository has the method:

```java
Optional<Person> findByEmail(@Param("email") String email);
```

Instead of writing Cypher inside an annotation, the application declares the query in the `neo4j-named-queries.properties` file:

```properties
Person.findByEmail=MATCH (p:Person {email: $email}) RETURN p
```

When the method is called, Spring Data looks up the corresponding named query and executes the Cypher with the passed parameters.

A named query in SDN is an application-side query lookup mechanism in Spring Data. The Cypher statement is packaged inside the application's resources and sent to Neo4j when the repository executes. Declaring one does not create a named query object inside the Neo4j server, nor is it a stored procedure.

## 2. Named Query Key Naming Rules

The standard Spring Data convention is:

```text
<Simple entity name>.<Repository method name>=<Query>
```

For example:

| Element | Value |
| --- | --- |
| Java Entity | `Person` |
| Repository | `PersonRepository` |
| Method | `findFriendsByPersonId` |
| Key in properties | `Person.findFriendsByPersonId` |

The entity name in the key is the simple name of the Java class managed by the repository, not the repository interface name. Even if the `Person` class is annotated with `@Node("People")`, the key still starts with `Person.` because the key name is based on the domain type.

The method name must match the method in the repository exactly, including uppercase and lowercase letters. For example:

```java
public interface PersonRepository
        extends Neo4jRepository<Person, String> {

    List<Person> findFriendsByPersonId(String personId);
}
```

The corresponding key is `Person.findFriendsByPersonId`, not `PersonRepository.findFriendsByPersonId`.

## 3. Named Query File Location

Named queries are stored in a Java Properties file on the application's classpath. The default location commonly used in SDN documentation is:

```text
src/main/resources/META-INF/neo4j-named-queries.properties
```

After building, the file must be packaged into the JAR at the corresponding resource path so Spring can read it during repository initialization.

Example project structure:

```text
src/
└── main/
    ├── java/
    │   └── com/example/graph/
    │       ├── Person.java
    │       └── PersonRepository.java
    └── resources/
        └── META-INF/
            └── neo4j-named-queries.properties
```

Do not place this file inside the Java source directory, do not create it in Neo4j Browser, and do not confuse it with a Neo4j server configuration file. It is a Spring application configuration resource.

### 3.1. Declaring Multiple Named Queries

A single properties file can hold multiple queries for multiple entities:

```properties
Person.findByEmail=MATCH (p:Person {email: $email}) RETURN p
Person.findFriendsByPersonId=MATCH (p:Person {personId: $personId})-[:KNOWS]->(friend:Person) RETURN friend ORDER BY friend.name
Movie.findByTitle=MATCH (m:Movie {title: $title}) RETURN m
```

Each line is a key-value pair:

- The left side of `=` is the lookup key.
- The right side is the Cypher statement.
- Parameters such as `$email`, `$personId`, and `$title` are bound from repository method parameters.

Because this uses Java Properties syntax, a property's content is typically written on a single line. If you need line breaks for readability, you can use a trailing backslash `\` following properties file line-continuation rules. Check escape characters whenever a query contains backslashes or special characters.

## 4. Configuring `namedQueriesLocation` Across Versions

The named query mechanism has been preserved across multiple generations of SDN, while configuration details and repository APIs evolved with each version's architecture.

| SDN Version | Organization | Points to Note |
| --- | --- | --- |
| SDN 5.x and earlier OGM generations | Documentation for these versions guides using `META-INF/neo4j-named-queries.properties` with `Entity.methodName` keys | Refer to exact version documentation since mapping APIs and parameter binding may differ from newer releases |
| SDN 6.x | Architecture based on the Neo4j Java Driver; repository configuration provides the `namedQueriesLocation` attribute | Cypher uses modern parameter syntax like `$email`; named query resources can be specified on the annotation |
| SDN 7.x and 8.x | Continues supporting named query location via `namedQueriesLocation` on repository configuration | Check the Javadoc of the exact version in use; to avoid relying on default locations, configure the path explicitly |

Starting in SDN 6, the repository configuration annotation belongs to the package:

```java
org.springframework.data.neo4j.repository.config.EnableNeo4jRepositories
```

This annotation provides the `namedQueriesLocation` attribute to specify the properties file location. For reactive applications, the corresponding annotation is `EnableReactiveNeo4jRepositories`, which also has the attribute for configuring the named query location.

One detail to check when upgrading: generated Javadoc for some SDN 8.x releases describes the default path as `META-INFO/neo4j-named-queries.properties`, whereas earlier documentation and standard Java resource conventions use `META-INF`. To avoid depending on discrepancies in default descriptions across versions, specify the file location explicitly via `namedQueriesLocation` and place the resource at that exact path.

## 5. Configuring the File Location in SDN 6.x, 7.x, and 8.x

If the application declares repository configuration explicitly, you can set the path clearly using `namedQueriesLocation`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.repository.config.EnableNeo4jRepositories;

@Configuration
@EnableNeo4jRepositories(
    basePackages = "com.example.graph.repository",
    namedQueriesLocation =
        "classpath:META-INF/neo4j-named-queries.properties"
)
public class Neo4jRepositoryConfiguration {
}
```

In this example:

- `basePackages` specifies the packages containing repositories to scan.
- `namedQueriesLocation` specifies the properties resource on the classpath.
- The `classpath:` prefix tells Spring to locate the file among resources packaged with the application.

If you want to place the file elsewhere, such as `src/main/resources/queries/graph-queries.properties`, configure the corresponding path:

```java
@EnableNeo4jRepositories(
    basePackages = "com.example.graph.repository",
    namedQueriesLocation = "classpath:queries/graph-queries.properties"
)
```

When using Spring Boot's automatic repository scanning, you do not need to add a configuration annotation merely to enable repositories if auto-configuration is already active. However, when changing the named query location away from the default, provide explicit repository configuration and ensure you do not register duplicate repository groups.

For reactive applications, use `@EnableReactiveNeo4jRepositories` in package `org.springframework.data.neo4j.repository.config` and declare the `namedQueriesLocation` attribute similarly.

## 6. Complete Example: Repository and Properties File

Suppose the entity is:

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    private String id;

    private String personId;

    private String name;

    private String email;

    protected Person() {
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getPersonId() {
        return personId;
    }
}
```

Repository:

```java
import java.util.List;
import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.repository.query.Param;

public interface PersonRepository
        extends Neo4jRepository<Person, String> {

    Optional<Person> findByEmail(@Param("email") String email);

    List<Person> findFriendsByPersonId(
        @Param("personId") String personId
    );
}
```

File `src/main/resources/META-INF/neo4j-named-queries.properties`:

```properties
Person.findByEmail=MATCH (p:Person {email: $email}) RETURN p
Person.findFriendsByPersonId=MATCH (p:Person {personId: $personId})-[:KNOWS]->(friend:Person) RETURN friend ORDER BY friend.name
```

When the service calls:

```java
Person person = personRepository.findByEmail("an@example.com")
    .orElseThrow();

List<Person> friends =
    personRepository.findFriendsByPersonId(person.getPersonId());
```

Spring Data looks up the named query based on the entity and method name, binds parameter values, and executes the Cypher. Returned nodes are mapped by SDN into `Person` entities according to the repository return type.

In the example, `@Param` makes the parameter name used in Cypher explicit. This is a safe practice to avoid depending on whether the compiler retains Java parameter names.

## 7. How Do Named Queries, @Query, and Derived Queries Differ?

All three approaches can serve repository queries, but they suit different needs.

| Declaration Style | Query Location | When Appropriate |
| --- | --- | --- |
| Derived query | Inferred from method name | Simple conditions that can be expressed clearly via method names |
| `@Query` | Directly on the repository method | Short Cypher or when keeping method and query together is preferred |
| Named query | Separate properties file on classpath | Long Cypher, wanting to separate queries from interfaces or manage them centrally |

Derived query example:

```java
List<Person> findByName(String name);
```

`@Query` example:

```java
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.data.repository.query.Param;

@Query("""
    MATCH (p:Person {name: $name})
    RETURN p
    """)
Optional<Person> findPersonByName(@Param("name") String name);
```

Named query example:

```properties
Person.findPersonByName=MATCH (p:Person {name: $name}) RETURN p
```

If a query is short and serves only one method, `@Query` is usually easier to follow because the statement sits right alongside the repository API declaration. If there are many long Cypher statements or a need to separate query resources from Java code, named queries keep repositories cleaner.

Named queries do not replace custom repository implementations. When a query needs to be built dynamically across multiple business branches, involves multi-step operations, or requires special result handling, you can use `Neo4jClient`, `Neo4jTemplate`, or a custom repository implementation.

## 8. How Spring Data Selects Queries

The Spring Data repository infrastructure supports query lookup strategies. The common `CREATE_IF_NOT_FOUND` strategy looks for a declared query first; only if none is found does the framework attempt to derive a query from the method name.

This means a method can have a name resembling a derived query yet still execute the Cypher from the named queries file if the matching key exists.

For example:

```java
Optional<Person> findByEmail(String email);
```

If the file contains:

```properties
Person.findByEmail=MATCH (p:Person {email: $email}) RETURN p
```

the declared query is used instead of the query derived from the method name under the default lookup mechanism.

In SDN 8.x, the Javadoc for `@EnableNeo4jRepositories` focuses on repository configuration attributes and includes `namedQueriesLocation`; do not blindly copy `queryLookupStrategy` examples from another Spring Data module if your SDN version's annotation lacks that attribute. Verify the exact version's API before adding configuration.

## 9. Parameters in Named Queries

Named queries follow the same parameter binding principles as Cypher in `@Query`. With modern Cypher syntax, parameters are written with the `$` prefix:

```properties
Person.findByStatus=MATCH (p:Person {status: $status}) RETURN p
```

Repository:

```java
List<Person> findByStatus(@Param("status") String status);
```

The name in `@Param("status")` must match `$status` in the Cypher statement. Do not concatenate input values into query strings using Java string concatenation. Parameter binding enables query reuse and reduces injection risks from input data.

If the project relies on Java parameter names instead of `@Param`, ensure the build preserves parameter name metadata using the appropriate compiler option. Declaring `@Param` explicitly is usually easier to read and less dependent on build configuration.

## 10. Common Mistakes When Configuring Named Queries

| Mistake | Cause | Resolution |
| --- | --- | --- |
| Repository cannot find named query | Key does not match entity or method name | Verify the `Entity.methodName` format |
| Key uses repository name | Confusing domain type with repository interface | Use the Java entity class name |
| File is not loaded | File is outside the classpath or at the wrong path | Place inside `src/main/resources` and verify `namedQueriesLocation` |
| Using `META-INFO` instead of `META-INF` | Confusion from default descriptions in some Javadocs | Specify the resource location explicitly and place the file at that exact path |
| Cypher reports missing parameter | `$param` name does not match `@Param` | Synchronize names on both sides |
| Named query is not used | Method declares another query or key is not found | Check `@Query`, key name, and lookup configuration |
| Properties split incorrectly across lines | Line breaks not following Java Properties rules | Write on one line or continue lines properly with `\` |
| Using legacy Cypher parameter syntax | Copying queries from very old Neo4j examples | In modern Neo4j, use `$parameter` |

## 11. Checklist When a Named Query Does Not Work

When calling a repository method and the query is not picked up from the properties file, check in order:

1. Confirm the repository manages the intended entity type.
2. Construct the key using the simple entity class name and exact method name.
3. Verify the file is present on the application classpath after building.
4. Check the default file location or the configured `namedQueriesLocation` value.
5. Match every `$name` parameter in Cypher against `@Param("name")`.
6. Check whether the method declares `@Query` or another query mechanism that takes precedence over the named query.
7. Test the Cypher syntax independently in Neo4j Browser with the same data structure and sample parameters.
8. Inspect repository initialization logs for properties loading errors or query parsing failures.

When upgrading SDN, verify annotation packages, resource locations, and parameter binding rules against the target version's documentation. Do not take examples from SDN 5.x and apply them verbatim to SDN 6.x or later, as those versions introduced driver and mapping architecture changes.

## 12. Self-Check Questions

1. Are SDN named queries stored at the application layer or inside the Neo4j server?
2. Is the key `Person.findByEmail` formed from the entity name or the repository name?
3. Which directory on the classpath typically holds the default named queries file?
4. What is the `namedQueriesLocation` attribute on `@EnableNeo4jRepositories` used for?
5. From SDN 6 onward, why is it necessary to check configuration packages and APIs by version?
6. Which part of Cypher must the parameter name in `@Param` match?
7. When should you choose a named query instead of `@Query`?
8. Why should SDN named queries not be confused with JPA's `@NamedQuery`?
9. If a named query cannot be found, which components should you check first?

## References

- [Spring Data Neo4j – EnableNeo4jRepositories API](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/repository/config/EnableNeo4jRepositories.html)
- [Spring Data Neo4j – Defining Query Methods](https://docs.spring.io/spring-data/neo4j/reference/repositories/query-methods-details.html)
- [Spring Data Neo4j 5.3 – Reference Documentation](https://docs.spring.io/spring-data/neo4j/docs/5.3.6.RELEASE/reference/html/)
- [Spring Data Neo4j 6.0 – Reference Documentation](https://docs.spring.io/spring-data/neo4j/docs/6.0.1/reference/html/)

## Conclusion

Named queries let you separate Cypher statements from repository interfaces by storing queries in a properties file on the classpath. Query keys follow the simple entity name and repository method name, while parameters are bound from method arguments.

In SDN 5.x, version documentation specifies `META-INF/neo4j-named-queries.properties`. Starting in SDN 6.x, repository configuration includes the `namedQueriesLocation` attribute; SDN 7.x and 8.x continue supporting this mechanism. When upgrading, check the exact version's API and declare resource paths explicitly to avoid confusion over default locations.

Choose named queries when managing large sets of long Cypher statements or separating queries from Java code. For short queries, `@Query` is usually easier to read; for simple conditions, derived queries remain concise. Whichever approach you pick, name keys accurately, bind parameters explicitly, and verify the properties file is packaged with the application.
