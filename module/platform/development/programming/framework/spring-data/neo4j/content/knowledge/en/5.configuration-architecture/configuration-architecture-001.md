# Spring Boot Auto-Configuration for the Driver and Spring Data Neo4j

## Objectives

After this lesson, you will be able to:

- Explain how Spring Boot auto-configuration prepares the components needed for an application to connect to Neo4j.
- Configure the Neo4j Java Driver using **spring.neo4j.\*** properties.
- Understand the roles of **Driver**, **Neo4jClient**, **Neo4jTemplate**, the mapping context, repositories, and the transaction manager.
- Know when to use the default configuration and when to declare custom beans.
- Diagnose common configuration errors and verify the application after startup.

## 1. Why Is Auto-Configuration Needed?

A Spring Data Neo4j application needs multiple components working together to translate Java calls into operations on Neo4j. At a basic level, the application needs:

- The Neo4j Java Driver to open connections and send commands to the Neo4j server.
- Data access components such as Neo4jClient or Neo4jTemplate.
- A mapping context and converters to convert between nodes/relationships and domain objects.
- Repository infrastructure to provide methods for saving, finding, and querying entities.
- A transaction manager so Spring can manage transaction boundaries.

Manually creating every bean in every application makes configuration verbose and prone to inconsistency. Spring Boot auto-configuration inspects dependencies on the classpath, application properties, and already-declared beans to set up the appropriate components.

For an application using Spring Boot, the starter dependency is typically:

~~~gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-neo4j")
}
~~~

Or Maven:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-neo4j</artifactId>
</dependency>
~~~

You should rely on Spring Boot's dependency management to select compatible versions for Spring Data Neo4j and the Neo4j Java Driver. Avoid upgrading the driver or Spring Data Neo4j independently to a version that is incompatible with the Boot version in use.

## 2. Architecture of Auto-Configured Components

The high-level flow when the application starts can be visualized as follows:

~~~text
Spring Boot application
        |
        v
Auto-configuration + application properties
        |
        v
Neo4j Java Driver
        |
        +-----------------------+
        |                       |
        v                       v
   Neo4jClient             Transaction manager
        |                       |
        v                       |
   Neo4jTemplate                |
        |                       |
        +-----------+-----------+
                    |
                    v
       Mapping context + entity converter
                    |
                    v
       Spring Data Neo4j repositories
                    |
                    v
             Neo4j database
~~~

Each component has its own responsibility:

| Component | Role |
|---|---|
| **Driver** | Manages connections, sessions, and sending commands to Neo4j |
| **Neo4jClient** | Provides a lower-level query API, supporting Cypher execution and result mapping |
| **Neo4jTemplate** | Provides entity-oriented operations and supports persistence tasks |
| Mapping context | Holds metadata about domain classes, node labels, IDs, and properties |
| Entity converter | Converts graph data into Java objects and vice versa |
| Repository | Provides CRUD operations, derived queries, and declarative queries |
| Transaction manager | Integrates Neo4j transactions with Spring's transaction mechanism |

This is a conceptual diagram. Bean details and initialization mechanics can vary across Spring Boot and Spring Data Neo4j versions, but the roles of these components remain the foundation for reading and diagnosing configuration.

## 3. Configuring Connections with application.yml

By default, Spring Boot reads properties under the **spring.neo4j** namespace to create and configure the Neo4j Driver.

Example for a development environment running Neo4j locally:

~~~yaml
spring:
  neo4j:
    uri: neo4j://localhost:7687
    authentication:
      username: neo4j
    database: neo4j
~~~

Meaning:

- **spring.neo4j.uri**: the connection address for Neo4j. The default Bolt port is usually **7687**.
- **spring.neo4j.authentication.username**: the account used for authentication.
- **spring.neo4j.authentication.password**: the corresponding password, which can be supplied via an environment variable.
- **spring.neo4j.database**: the target database when the server supports multiple databases and the application needs to select a specific one.

A common URI is **bolt://localhost:7687** when connecting directly to a single server. For environments requiring routing, such as a cluster, a **neo4j://** URI can be used so the driver applies the appropriate routing mechanism. Choose the scheme and security configuration according to your actual Neo4j deployment.

You should not put real passwords into configuration files committed to Git. Spring Boot can read the password from the **SPRING_NEO4J_AUTHENTICATION_PASSWORD** environment variable; in the same way, the URI, username, and database can also be provided through the deployment environment.

Commonly used environment variables:

~~~text
SPRING_NEO4J_URI=neo4j://localhost:7687
SPRING_NEO4J_AUTHENTICATION_USERNAME=neo4j
SPRING_NEO4J_AUTHENTICATION_PASSWORD=<secret>
SPRING_NEO4J_DATABASE=neo4j
~~~

This approach works well with containers, deployment servers, and CI/CD pipelines because sensitive information is managed outside the source code.

## 4. What Spring Boot Sets Up from Configuration

When the starter is present on the classpath and the application does not provide replacement beans, auto-configuration prepares the core components.

### Neo4j Driver

The Driver is the foundational connection point. It manages the connection pool and creates sessions to execute queries. A typical application should use a single shared Driver managed as a bean, rather than creating a new driver per request.

Connection properties are read from **spring.neo4j.\***. The Driver requires a URI, authentication credentials, and options appropriate for the environment. If connection fails, errors such as an invalid URI, a stopped server, a blocked port, or invalid credentials typically surface at this stage.

### Neo4jClient and Neo4jTemplate

Built on top of the Driver, the SDN infrastructure provides APIs for data access.

- Use **Neo4jClient** when you need fine-grained control over Cypher queries and want to handle results as records or projections.
- Use **Neo4jTemplate** when you want to work at the entity level and use Spring Data Neo4j persistence operations.
- Use repositories when operations fit CRUD methods, derived queries, or declarative Cypher queries.

Not every application needs to inject all three components. Choose the API based on operation complexity and the level of control required.

### Mapping Context and Converters

SDN needs to know which Java class corresponds to which node. The mapping context manages metadata from domain types; converters use that metadata when transforming data.

Example:

~~~java
@Node("Person")
public class Person {

    @Id
    private String personId;

    private String fullName;
}
~~~

When a repository saves or reads a Person, SDN uses metadata to identify the Person label, the ID field, and the fullName property. Annotations only describe the mapping; nodes are written to the database when the application performs write operations.

### Repository Infrastructure

A repository is built from a domain type and an ID type:

~~~java
public interface PersonRepository
        extends Neo4jRepository<Person, String> {

    Optional<Person> findOneByFullName(String fullName);
}
~~~

In a typical Spring Boot application, repositories are discovered through application package scanning. If the interface resides under the root package of the **@SpringBootApplication** class, the default configuration is usually sufficient.

If repositories live outside the scan scope, you can place the application class in an appropriate root package or explicitly configure the repository scan scope with **@EnableNeo4jRepositories**:

~~~java
@Configuration
@EnableNeo4jRepositories(
    basePackages = "com.example.graph.repositories"
)
public class Neo4jRepositoryConfiguration {
}
~~~

Only declare explicit scan scopes when the package structure requires it. Avoid adding redundant configuration annotations if auto-configuration already discovers repositories properly.

### Transaction Manager

Spring Data Neo4j integrates Spring transactions with Neo4j transactions. With standard configuration, an application can mark business operations with **@Transactional**:

~~~java
@Service
public class PersonService {

    private final PersonRepository people;

    public PersonService(PersonRepository people) {
        this.people = people;
    }

    @Transactional
    public Person rename(String id, String newName) {
        Person person = people.findById(id)
            .orElseThrow(() -> new IllegalArgumentException("Person not found"));

        person.setFullName(newName);
        return people.save(person);
    }
}
~~~

Transaction boundaries should wrap business operations that need to succeed or roll back together. You do not need to open transactions manually for each command when Spring already manages the appropriate boundary.

Note that **@Transactional** is typically enforced through a Spring proxy. Calling a transactional method from another method on the same instance (self-invocation) can bypass the proxy and prevent the transaction from being applied as expected. Place transactional logic in beans invoked through a Spring proxy.

## 5. A Minimal Spring Boot Application

Example package structure:

~~~text
com.example.films
    FilmApplication.java
    domain/
        Person.java
    repository/
        PersonRepository.java
    service/
        PersonService.java
~~~

Startup class:

~~~java
@SpringBootApplication
public class FilmApplication {

    public static void main(String[] args) {
        SpringApplication.run(FilmApplication.class, args);
    }
}
~~~

Entity:

~~~java
@Node("Person")
public class Person {

    @Id
    private String personId;

    private String fullName;

    protected Person() {
        // Constructor for the persistence framework's entity instantiation mechanism.
    }

    public Person(String personId, String fullName) {
        this.personId = personId;
        this.fullName = fullName;
    }

    public String getPersonId() {
        return personId;
    }

    public String getFullName() {
        return fullName;
    }

    public void setFullName(String fullName) {
        this.fullName = fullName;
    }
}
~~~

Repository:

~~~java
public interface PersonRepository
        extends Neo4jRepository<Person, String> {
}
~~~

Service:

~~~java
@Service
public class PersonService {

    private final PersonRepository people;

    public PersonService(PersonRepository people) {
        this.people = people;
    }

    @Transactional
    public Person create(String id, String name) {
        return people.save(new Person(id, name));
    }

    @Transactional(readOnly = true)
    public Optional<Person> find(String id) {
        return people.findById(id);
    }
}
~~~

With the starter dependency and valid connection configuration, Spring Boot creates the required beans so `PersonRepository` can be injected into the service. There is no need to manually instantiate the Driver, client, template, or transaction manager in this standard example.

## 6. Separating Configuration by Environment

Connection details on a development machine usually differ from test and production environments. Spring Boot supports profiles to keep configuration separated by environment.

Example default configuration without a password:

~~~yaml
# application.yml
spring:
  application:
    name: film-service
  neo4j:
    uri: neo4j://localhost:7687
    authentication:
      username: neo4j
    database: neo4j
~~~

When running the production profile, you can supply the corresponding environment variables:

~~~text
SPRING_PROFILES_ACTIVE=prod
SPRING_NEO4J_URI=neo4j+s://graph.example.com
SPRING_NEO4J_AUTHENTICATION_USERNAME=film-service
SPRING_NEO4J_AUTHENTICATION_PASSWORD=<secret-from-secret-manager>
SPRING_NEO4J_DATABASE=neo4j
~~~

A **neo4j+s://** URI requires a secure TLS connection as supported by the driver. Certificates and trust configuration must match the server environment. Do not disable certificate verification as a temporary workaround for production connection errors.

Some configuration guidelines:

- Use a dedicated URI and credentials for each environment.
- Store passwords in a secret manager or your deployment platform's secret management system.
- Grant the application account only the minimum database privileges required.
- Do not enable logs containing credentials or sensitive data.
- Verify connectivity from the actual runtime environment, because hostnames and network routes inside containers may differ from your development machine.

## 7. When Do You Need to Customize the Driver Bean?

Property-based configuration is sufficient for most applications. However, sometimes you need to configure the Driver in Java—for example, to set a specialized option, a custom authentication mechanism, or an infrastructure-specific trust strategy.

Example configuration skeleton:

~~~java
@Configuration
public class CustomNeo4jDriverConfiguration {

    @Bean
    Driver neo4jDriver(Environment environment) {

        String uri = environment.getRequiredProperty("spring.neo4j.uri");
        String username = environment.getRequiredProperty(
            "spring.neo4j.authentication.username"
        );
        String password = environment.getRequiredProperty(
            "spring.neo4j.authentication.password"
        );

        return GraphDatabase.driver(
            uri,
            AuthTokens.basic(username, password)
        );
    }
}
~~~

This example requires the corresponding imports from the Neo4j Driver and Spring, such as Driver, GraphDatabase, AuthTokens, Configuration, Bean, and Environment. In a real project, add connection and trust options appropriate for your environment. The Driver is a long-lived resource whose lifecycle should be managed by Spring. Do not create a new driver on every service call or request.

Spring Boot auto-configuration is designed to back off when the application already supplies a corresponding bean. Therefore, when declaring a custom Driver, verify that the remaining beans SDN needs are still created from that Driver. If you also replace Neo4jClient, Neo4jTemplate, or the transaction manager, ensure they use the same configuration and desired connection source.

Do not customize beans merely to change the URI, username, or password; the **spring.neo4j.\*** properties are built for that purpose. Java configuration should be reserved for requirements that properties cannot express.

## 8. Checking Auto-Configuration at Application Startup

If the application fails to start, classify the failure layer by layer:

1. **Dependencies:** Is the starter on the runtime classpath? Are Spring Boot and SDN versions managed consistently?
2. **Property binding:** Are the URI and authentication credentials loaded from the right file, profile, or environment variables?
3. **Network and authentication:** Can the application reach the hostname, port, and database? Can the account log in?
4. **Bean creation:** Are the Driver, client, template, or transaction manager missing or declared multiple times?
5. **Repository scanning:** Are repositories within the package scanning scope, and do domain types have valid mappings?
6. **Query and mapping:** Does Cypher return a data shape that matches the declared Java return type?

You can enable Spring Boot configuration logging in development to see which auto-configurations were applied or skipped. Using the condition evaluation report, inspect classpath, property, and existing-bean conditions to understand why a configuration was not created.

Do not indiscriminately enable debug or verbose logging in production if logs might expose sensitive data. Limit the scope and duration of diagnostics.

Some common errors:

| Symptom | Common Cause | Resolution |
|---|---|---|
| Cannot create Driver | Invalid URI, missing authentication config, or driver missing from classpath | Check starter, properties, and startup logs |
| Connection refused | Neo4j is not running, wrong port, or server is unreachable | Check server status, network, and port |
| Authentication failure | Incorrect username/password or credentials not loaded | Check environment variables and account permissions |
| Repository bean not found | Repository is outside scan scope or repository configuration is not enabled | Check application and repository packages |
| No qualifying bean for SDN API | Auto-configuration excluded or required bean was incompletely replaced | Check the condition report and custom beans |
| Query runs but returns no results | Wrong database, label, property, or data has not been created | Verify target database and run Cypher directly |
| Mapping error when reading results | Return type does not match the data returned by Cypher | Return matching nodes, a projection, or an appropriate DTO |

## 9. Testing Neo4j Configuration

Configuration tests should verify both the Spring context and connectivity to Neo4j.

For full-application integration tests, you can use **@SpringBootTest** to initialize a context close to the real runtime configuration. For tests focused on repositories and mapping, Spring Data Neo4j provides the **@DataNeo4jTest** test slice in supported versions. A test slice loads only part of the context; it still requires a Neo4j server or compatible test database to execute queries.

Example testing a repository in an integration test:

~~~java
@DataNeo4jTest
class PersonRepositoryTest {

    @Autowired
    private PersonRepository people;

    @Test
    void savesAndLoadsPerson() {
        Person saved = people.save(
            new Person("person-test-1", "An")
        );

        Optional<Person> loaded = people.findById("person-test-1");

        assertThat(loaded).isPresent();
        assertThat(loaded.get().getFullName()).isEqualTo("An");
    }
}
~~~

This example assumes the entity has the corresponding constructor and getters shown earlier. Test configuration must point to an accessible test database; never use a production database to run write tests.

If using Testcontainers, you can start a dedicated Neo4j container for tests and provide the container's URI and credentials to the Spring context via the dynamic properties mechanism supported by your Spring Boot and Testcontainers versions. This keeps tests independent of any locally installed Neo4j instance.

## 10. Pre-Deployment Configuration Checklist

Before deploying the application to a shared environment, verify:

- The Spring Data Neo4j starter is declared and its version is compatible with Spring Boot.
- The URI points to the correct server and database.
- Credentials are sourced from a secure secret store.
- The account has just enough permissions for the application's operations.
- Repositories are within the scanning scope.
- Entities have appropriate labels and identifiers.
- The transaction manager and transactional operations follow business boundaries.
- Integration tests run against a test database.
- Logs do not expose passwords, tokens, or sensitive data.
- Pool and timeout settings are evaluated against real load instead of blindly keeping development defaults.

## Conclusion

Spring Boot auto-configuration significantly reduces the effort required to set up Spring Data Neo4j. With the right starter and **spring.neo4j.\*** properties, an application receives the Driver, client/template, mapping infrastructure, repositories, and transaction integration without manually creating each bean.

Start with property configuration and let Boot manage the lifecycle of default components. Declare custom beans only when there is a clear technical requirement, and verify that the remaining SDN components use the right Driver. When troubleshooting, work layer by layer from dependencies and properties to connectivity, bean creation, repository scanning, and finally mapping/queries; this layered approach speeds up root-cause analysis and keeps configuration consistent across environments.
