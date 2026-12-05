# Creating Your First Node Entity and Neo4jRepository

## Lesson Objectives

Spring Data Neo4j (SDN) helps Java applications work with graph data using node entities, relationships, and repositories. In the first lesson of the Setup chapter, we will connect a Spring Boot application to Neo4j, define a `Person` node, create a `PersonRepository`, and perform save and query operations.

After this lesson, you will be able to:

- Add the Spring Data Neo4j dependency to your project.
- Configure the connection to Neo4j using a URI and authentication credentials.
- Map a Java class to a node with `@Node`.
- Declare an identifier with `@Id` and understand the role of `@Version`.
- Create a repository extending `Neo4jRepository` to use CRUD operations and derived query methods.
- Verify persisted data in the graph.

## 1. Preparing Neo4j and the Spring Boot Project

The application needs a running Neo4j instance reachable over Bolt. You can use Neo4j Desktop, Neo4j Aura, or an instance running in your development environment. In a typical local installation, Bolt uses port `7687`, while Neo4j Browser is usually accessed on port `7474`.

If you use Docker to run Neo4j 5 in your development environment, you can start an instance as follows:

```bash
docker run --name neo4j-dev \
  --publish 7474:7474 \
  --publish 7687:7687 \
  --env NEO4J_AUTH='neo4j/replace-with-local-password' \
  neo4j:5
```

Replace `replace-with-local-password` with a password suitable for your local environment. The password in the example is for development only; never write real passwords in source code or commit secret configurations to version control. If you already have a database, use the URI, username, and password provided by that environment.

### Adding the Dependency

With Gradle, add the Spring Data Neo4j starter to the dependencies block:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-neo4j'
}
```

With Maven, declare the corresponding dependency:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-neo4j</artifactId>
</dependency>
```

When the project uses Spring Boot dependency management, the starter version is normally managed according to the project's Spring Boot version. Keep Spring Boot dependencies within a single compatible version set rather than manually picking an isolated SDN version.

The starter provides Neo4j Driver integration, Spring Data Neo4j, and repository configuration support. With a standard Spring Boot setup, the application does not need to manually construct a driver or transaction manager.

## 2. Configuring the Connection to Neo4j

In `src/main/resources/application.properties`, declare the URI and authentication credentials:

```properties
spring.neo4j.uri=${NEO4J_URI:bolt://localhost:7687}
spring.neo4j.authentication.username=${NEO4J_USERNAME:neo4j}
spring.neo4j.authentication.password=${NEO4J_PASSWORD}
```

Meaning of these properties:

| Property | Role |
|---|---|
| `spring.neo4j.uri` | Bolt connection address or URI provided by the Neo4j service |
| `spring.neo4j.authentication.username` | Account username used for authentication |
| `spring.neo4j.authentication.password` | Account password |

The example above allows overriding the URI and username via environment variables. The `NEO4J_PASSWORD` variable must be set in the application runtime environment. If using Neo4j Aura or a remote server, replace the local URI with the provided connection URI; remote services may require a secure scheme such as `neo4j+s`.

Do not commit passwords into `application.properties`. In deployment environments, load credentials from a secret manager or your platform's environment variable management mechanism. If the application starts up but cannot connect, check the URI, Bolt port, server status, firewall, and credentials.

You can test the connection directly in Neo4j Browser with a simple statement:

```cypher
RETURN 1 AS connected;
```

When you receive `connected = 1`, the database connection is working. This step separates database connectivity errors from entity mapping errors in the application.

## 3. Creating Your First Node Entity with @Node

In Neo4j, a node is an entity in the graph and can carry one or more labels. In SDN, the `@Node` annotation marks a Java class as a node entity. The name in the annotation specifies the label used in the graph.

For example, a user management system needs a `Person` node with an identifier, name, and email:

```java
import java.util.UUID;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    private String id;

    @Version
    private Long version;

    private String name;

    private String email;

    protected Person() {
        // Constructor used by the mapping mechanism.
    }

    public Person(String name, String email) {
        this.id = UUID.randomUUID().toString();
        this.name = name;
        this.email = email;
    }

    public String getId() {
        return id;
    }

    public Long getVersion() {
        return version;
    }

    public String getName() {
        return name;
    }

    public String getEmail() {
        return email;
    }

    public void changeEmail(String email) {
        this.email = email;
    }
}
```

Key points to understand:

- `@Node("Person")` declares the `Person` label. When saving the entity, SDN maps it to a node carrying this label.
- `@Id` marks the node's identifier field. In this example, the ID is generated application-side using a UUID so it can be used reliably outside the database.
- `@Version` enables optimistic locking and helps SDN recognize new entities when using application-assigned identifiers. Leave the version field `null` when creating a new entity; SDN manages the version value during persistence.
- The `name` and `email` fields are mapped to node properties using the field names.
- The no-arg constructor is kept `protected` for the mapping mechanism. Other constructors and accessors follow your project's conventions.

### Choosing an Identifier Strategy

The identifier is a critical part of an entity. In the example above, the application generates a UUID itself and assigns it to `id`. This is convenient when the ID needs to be used in APIs or exchanged across services.

When using application-assigned IDs, declare `@Version` as shown so SDN can distinguish new entities from existing ones and control concurrent updates. Do not manually assign or modify the version in business logic.

SDN also supports `@GeneratedValue` to use Neo4j's ID generation mechanisms. Understand the generated ID type and its limitations before choosing it. Internal database IDs should not by default become public or business identifiers in the application. Whichever strategy you choose, the entity's ID type must match the ID type declared on the repository.

### Node Data Constraints

If `id` must be unique within the `Person` label, create a uniqueness constraint in Neo4j:

```cypher
CREATE CONSTRAINT person_id_unique IF NOT EXISTS
FOR (p:Person) REQUIRE p.id IS UNIQUE;
```

If email must also be unique according to business rules, you can create an additional constraint:

```cypher
CREATE CONSTRAINT person_email_unique IF NOT EXISTS
FOR (p:Person) REQUIRE p.email IS UNIQUE;
```

Constraints enforce uniqueness directly at the database level, even when multiple applications or multiple threads write concurrently. Only create an email constraint when business rules genuinely require unique emails and existing data satisfies that condition.

## 4. Creating Your First Neo4jRepository

Spring Data Neo4j provides `Neo4jRepository` for building repositories for node entities. Create the `PersonRepository` interface:

```java
import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository
        extends Neo4jRepository<Person, String> {

    Optional<Person> findByEmail(String email);

    boolean existsByEmail(String email);
}
```

The two type parameters of `Neo4jRepository` are:

- `Person`: the entity managed by the repository.
- `String`: the type of the `@Id` field in the entity.

Extending `Neo4jRepository` provides common operations out of the box, such as:

| Method | Purpose |
|---|---|
| `save(entity)` | Saves a new entity or updates an existing entity |
| `findById(id)` | Finds an entity by ID, returning an `Optional` |
| `findAll()` | Retrieves entities matching the repository |
| `existsById(id)` | Checks whether an entity exists by ID |
| `deleteById(id)` | Deletes an entity by ID |
| `count()` | Counts the number of entities |

Beyond built-in methods, SDN supports derived queries from method names. For example, `findByEmail` is parsed to look up a `Person` node whose `email` property matches the parameter. `existsByEmail` returns whether a match exists without writing Cypher manually.

Method names must reference mapped Java properties and follow Spring Data's query naming conventions. For complex queries, conditions on relationships, or custom results, you can declare Cypher using `@Query` on the repository in subsequent lessons.

## 5. Calling the Repository from a Service

A repository is the data access component. The service layer should handle business rules and define transaction boundaries. The example below illustrates registering a user and finding a user by email:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PersonService {

    private final PersonRepository personRepository;

    public PersonService(PersonRepository personRepository) {
        this.personRepository = personRepository;
    }

    @Transactional
    public Person register(String name, String email) {
        if (personRepository.existsByEmail(email)) {
            throw new IllegalArgumentException("Email already exists");
        }

        Person person = new Person(name, email);
        return personRepository.save(person);
    }

    @Transactional(readOnly = true)
    public Person getByEmail(String email) {
        return personRepository.findByEmail(email)
                .orElseThrow(() ->
                        new IllegalArgumentException("Person not found"));
    }
}
```

In this example:

1. Spring injects `PersonRepository` via the constructor.
2. The service checks the email according to business rules.
3. The service creates a `Person` entity with a new UUID and an initial `null` version.
4. `save` sends the write operation to Neo4j and returns the persisted entity.
5. The read method looks up by email and handles the case where no result is found.

Checking existence before saving yields friendlier error messages, but it does not replace a uniqueness constraint. Two concurrent requests can still pass the check simultaneously; the database constraint is the final line of defense. The application should translate constraint violation errors into appropriate responses.

For business workflows involving multiple reads and writes that must succeed or roll back together, place `@Transactional` on the service method encompassing the whole workflow. Spring Boot together with the Data Neo4j starter configures the transaction infrastructure for standard applications. Individual repository operations also run inside transactions according to Spring Data's mechanism.

## 6. Letting Spring Boot Discover Repositories

Spring Boot automatically configures repositories when their interfaces reside within the package scan scope of the `@SpringBootApplication` class. A simple package layout might look like:

```text
com.example.graphapp
├── GraphApplication.java
├── person
│   ├── Person.java
│   ├── PersonRepository.java
│   └── PersonService.java
└── config
```

The main application class:

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class GraphApplication {

    public static void main(String[] args) {
        SpringApplication.run(GraphApplication.class, args);
    }
}
```

Place the main class in the root package so component scanning and repository scanning cover all sub-packages. If repositories live outside the default scan scope, configure package scanning accordingly, such as with `@EnableNeo4jRepositories`. Do not add this annotation if your package layout is already discovered automatically by Spring Boot.

When the application starts, Spring creates a bean for the repository and injects it into the service. If you encounter an error stating that the repository bean could not be found, check the main application class's package, the repository's package, and the starter dependency before writing manual configuration.

## 7. Verifying the Saved Node

After calling `PersonService.register`, open Neo4j Browser and run:

```cypher
MATCH (p:Person)
RETURN p.id AS id, p.name AS name, p.email AS email
ORDER BY p.name;
```

The output should contain a node with the `Person` label and corresponding properties. You can inspect a specific record by ID:

```cypher
MATCH (p:Person {id: $personId})
RETURN p;
```

In Neo4j Browser, replace `$personId` with an actual value or pass the parameter through Browser's interface. If the query returns no node, verify that the service was called successfully, the transaction committed, and the application is connected to the right database.

You can check the node count:

```cypher
MATCH (p:Person)
RETURN count(p) AS personCount;
```

Avoid using `findAll()` to load every node once the dataset grows large. For large collections, design pagination or filtered queries to limit returned data.

## 8. Common Setup Errors

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Connection refused or timeout | Neo4j is not running, wrong URI, or Bolt port blocked | Check server status, URI, and port `7687` |
| Authentication failed | Incorrect username or password | Verify database credentials |
| `PersonRepository` bean not found | Repository is outside package scan or starter is missing | Check dependencies and package placement |
| Entity fails to save | Missing `@Id`, mismatched ID type, or invalid entity config | Inspect the entity and mapping logs |
| Duplicate ID nodes created | Missing uniqueness constraint or inconsistent ID strategy | Create a constraint and check ID generation rules |
| Optimistic locking error | Stale version or entity updated concurrently | Re-read the latest entity and handle the conflict per business rules |
| Finding by email returns no result | Stored value and search value differ | Inspect stored data and normalize emails consistently in the application layer |

## 9. Self-Check

1. What role does `@Node("Person")` play when SDN maps data?
2. Why must the ID type in `Neo4jRepository<Person, String>` match the type of the `@Id` field?
3. When assigning UUIDs manually to an entity, how does `@Version` assist SDN?
4. How does Spring Data handle `findByEmail` even though the repository has no Cypher written?
5. Why can checking `existsByEmail` before saving not replace a uniqueness constraint?
6. When should `@Transactional` be placed on a service method rather than calling the repository directly?

Try creating a `Person` node, saving it with `PersonRepository`, finding it again by email, and verifying the node in Neo4j Browser. Then change the email, save the entity again, and observe the updated data in the graph.
