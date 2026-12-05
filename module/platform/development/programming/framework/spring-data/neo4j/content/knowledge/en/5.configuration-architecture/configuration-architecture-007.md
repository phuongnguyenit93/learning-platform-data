# Distinguishing Driver Configuration Scope from SDN Configuration Scope

Spring Data Neo4j (SDN) builds the graph data layer on top of the Neo4j Java Driver. These two components are closely related but own different configuration scopes. The Driver manages connectivity and communication with the Neo4j Server; SDN uses the Driver to map nodes and relationships to entities, provide repositories, run queries, and integrate transactions with Spring.

If you place an option at the wrong layer, the application may start yet fail to reach the database, or connect successfully while mapping and repositories behave unexpectedly. This lesson helps you identify which settings belong to the Driver and which belong to SDN, how Spring Boot creates components automatically, and when manual customization is needed.

## 1. Architecture from Application to Neo4j Server

An application using SDN typically follows this processing flow:

~~~mermaid
flowchart TD
    A["Service and application business logic"] --> B["Spring Data Neo4j"]
    B --> C["Repository / Neo4jTemplate / Neo4jClient"]
    C --> D["Neo4j Java Driver"]
    D --> E["Bolt / TLS / Connection Pool"]
    E --> F["Neo4j Server and Database"]
~~~

Configuration responsibilities can be divided into two layers:

| Scope | Responsible Component | Configuration Examples |
| --- | --- | --- |
| Connectivity and transport | Neo4j Java Driver | URI, authentication, TLS, pool, timeouts, retries |
| Mapping and data access | Spring Data Neo4j | entity mapping, repository scanning, custom conversions, default database, transaction integration |

The Driver has no knowledge of which Java entity corresponds to which node label. SDN does not implement the Bolt protocol or manage sockets and connection pools itself; SDN delegates those responsibilities to the Driver.

## 2. Neo4j Java Driver Configuration Scope

The Driver is the low-level communication layer between the application and Neo4j Server. A Driver instance manages connections, the connection pool, and session creation to send statements to the server. In a Spring application, you should normally use a single shared Driver for the lifetime of the application; creating a new Driver per request incurs pool initialization and management overhead.

Configuration groups that typically belong to the Driver include:

- **URI and connection mode:** server address, port, and choosing direct vs. routed connections.
- **Authentication:** tokens or credentials used to log in to Neo4j.
- **Connection encryption:** TLS and server certificate verification strategy.
- **Connection pool:** maximum pool size, connection acquisition timeout, and connection lifetime.
- **Timeouts and retries:** connection establishment limits or how long the driver retries transient transactions.
- **Operational observability:** logging, metrics, and leaked-session detection when corresponding options are enabled.

Common URI examples:

| URI Scheme | General Meaning |
| --- | --- |
| `bolt://` | Direct Bolt connection without TLS enabled by the scheme |
| `neo4j://` | Routed connection, suited for Neo4j topologies supporting routing |
| `bolt+s://` | Direct Bolt with TLS and CA certificate verification |
| `neo4j+s://` | Routed connection with TLS and CA certificate verification |
| `bolt+ssc://` or `neo4j+ssc://` | TLS accepting self-signed certificates according to the scheme configuration |

Choose the URI according to your topology and environment security policy. In production, prefer encrypted connections with valid certificate verification; do not casually use schemes that accept self-signed certificates.

## 3. Declaring Driver Configuration with Spring Boot

When using `spring-boot-starter-data-neo4j`, Spring Boot can auto-configure the Driver from application properties. Example `application.yml` for development:

~~~yaml
spring:
  neo4j:
    uri: bolt://localhost:7687
    authentication:
      username: neo4j
      password: ${NEO4J_PASSWORD}
~~~

In this example, `spring.neo4j.uri` and `spring.neo4j.authentication` supply the connection details. The password is read from an environment variable instead of being hardcoded in committed configuration files.

Several pool and timeout properties also reside under `spring.neo4j`. Exact property names can vary across Spring Boot versions, so verify the configuration metadata and documentation for your project's exact version before adding values such as pool size, connection acquisition timeout, or retry duration.

Across different environments, supply URIs and credentials via environment variables or profile configurations. For instance, a developer workstation can use `bolt://localhost:7687`, while a deployed environment uses the URI provided by the Neo4j cluster. Avoid sharing a single password in source code across all environments.

## 4. Spring Data Neo4j Configuration Scope

SDN operates at the application's persistence layer. It uses the Driver while adding concepts the Driver does not manage:

- **Mapping context:** determines how SDN discovers and maps `@Node` classes, properties, and `@Relationship` fields.
- **Repositories:** generates implementations for interfaces extending `Neo4jRepository` and discovers query methods.
- **Neo4jClient and Neo4jTemplate:** provide lower-level Cypher execution and data manipulation APIs below repositories.
- **Custom conversions:** converts between Java types and types stored by Neo4j.
- **Transaction integration:** integrates SDN operations with Spring's transaction management.
- **Default database and scan scopes:** selects the database for SDN operations and the packages containing repositories or entities.

For example, an application can specify the default database for SDN using `spring.data.neo4j.database` if the Spring Boot version in use supports this property:

~~~yaml
spring:
  data:
    neo4j:
      database: graphdb
~~~

This database property selects the default database targeted by the SDN layer. It does not replace the Driver's URI or authentication credentials. The connecting account must still have permission to access the selected database.

### 4.1. Entity Mapping

Annotations such as `@Node`, `@Id`, and `@Relationship` belong to the data model mapped by SDN. They describe node labels, identifiers, and relationships between entities. For example:

~~~java
@Node("Person")
public class Person {
    @Id
    private String id;

    private String name;

    @Relationship(type = "FOLLOWS", direction = Relationship.Direction.OUTGOING)
    private Set<Person> follows = new HashSet<>();
}
~~~

These annotations do not configure server addresses, TLS, or connection pools. If mapping is wrong, the Driver connection can still succeed normally; the issue lies in the domain model or SDN configuration.

### 4.2. Repositories and Scan Scope

Spring Boot usually discovers repositories automatically within the application's package following auto-configuration conventions. Only when repositories live outside the default package or require explicit scope control do you need dedicated scan configuration, for example:

~~~java
@Configuration
@EnableNeo4jRepositories(basePackages = "com.example.graph.repository")
public class Neo4jRepositoryConfiguration {
}
~~~

Do not mechanically add extra scan configuration if Spring Boot already discovers repositories properly. Duplicate scan configs or misconfigured packages can prevent repositories from being initialized as expected.

### 4.3. Custom Conversions and Mapping

When the domain model uses custom Java types—such as `Money`, `Coordinate`, or value objects—SDN may require converters to translate those types into Neo4j-supported values and back. This is an SDN mapping customization, not a Driver connection pool option.

Register converters via the `Neo4jConversions` mechanism of your SDN version. Read and write converters must be consistent: values written to Neo4j must be readable back as the corresponding Java type. Write tests covering both conversion directions and legacy data if a schema already exists.

## 5. Transactions: Which Part Do Driver and SDN Handle?

The Driver provides sessions and transactions at the Neo4j communication level. SDN integrates repository, template, and client operations with Spring transaction management. In a Spring Boot application, the Neo4j transaction manager is typically auto-configured alongside the persistence components.

For instance, a use case can update a relationship and write another business record within the same transaction:

~~~java
@Service
public class FollowService {

    private final PersonRepository personRepository;

    public FollowService(PersonRepository personRepository) {
        this.personRepository = personRepository;
    }

    @Transactional
    public void follow(String followerId, String targetId) {
        personRepository.createFollow(followerId, targetId);
        // Other SDN operations in the same transaction can be placed here.
    }
}
~~~

`@Transactional` is a transaction mechanism at the Spring/SDN layer. Driver retry settings do not replace business transaction boundaries. Likewise, calling multiple repository methods does not automatically mean they belong to the same transaction without an enclosing transaction boundary.

For read-only operations, you can use `@Transactional(readOnly = true)` when appropriate for the use case. This is transaction metadata for Spring; do not treat it as an authorization mechanism in Neo4j.

## 6. Customizing the Driver When Defaults Are Not Enough

If you need deep tuning of the connection pool or timeouts, you can define a custom Driver bean. Example illustrating Driver configuration:

~~~java
Config driverConfig = Config.builder()
    .withMaxConnectionPoolSize(50)
    .withConnectionAcquisitionTimeout(Duration.ofSeconds(30))
    .withMaxConnectionLifetime(Duration.ofMinutes(30))
    .build();

Driver driver = GraphDatabase.driver(
    uri,
    AuthTokens.basic(username, password),
    driverConfig
);
~~~

These values are only examples illustrating Driver-level options; choose numbers based on actual workload, Neo4j Server connection limits, and Driver version. Do not increase pool size unboundedly, since every connection consumes resources on both client and server.

When declaring a custom `Driver` bean, Spring Boot auto-configuration backs off because a bean of that type already exists. In that case, the application must ensure the URI, authentication, TLS, and required options are passed into the custom Driver. Avoid creating two independent Driver beans unless SDN and manual access intentionally target different connections.

The Driver should be managed for the application lifecycle and closed when the application stops. Do not create and close a Driver inside each service method. Sessions are shorter-lived resources and should be scoped to an operation or transaction.

## 7. Choosing the Right Layer for a Configuration Requirement

| Requirement | Appropriate Place to Configure |
| --- | --- |
| Change Neo4j Server address | Driver / `spring.neo4j.uri` |
| Change username or password | Driver authentication / `spring.neo4j.authentication` |
| Enable TLS or choose connection scheme | Driver URI and security configuration |
| Tune number of concurrent connections | Driver connection pool |
| Change default database for SDN operations | SDN / `spring.data.neo4j.database` |
| Change package containing repositories | SDN repository scanning |
| Convert custom domain types | SDN custom conversions |
| Adjust how nodes and relationships are mapped | SDN mapping and entity annotations |
| Wrap multiple repository operations in one business unit | Spring transaction management integrated with SDN |

A quick sanity check is to ask whether the requirement relates to establishing a connection to the server or how the application represents and manipulates data. If it is connectivity, start with the Driver. If it is entities, repositories, mapping, or transactions in a Spring application, start with SDN and Spring.

## 8. Common Configuration Errors

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| Application cannot connect to server | Wrong URI, port, TLS, or authentication | Check `spring.neo4j.*`, URI scheme, and Driver logs |
| Connection succeeds but queries report missing database | Wrong default database name or insufficient account privileges | Check `spring.data.neo4j.database` and Neo4j user permissions |
| Repositories are not created | Repository package is outside scan scope or enable config is misconfigured | Check application packages and `@EnableNeo4jRepositories` |
| Entities are not mapped as expected | Incorrect `@Node`, `@Id`, `@Relationship`, or custom conversion | Check the mapping model and returned data |
| Pool exhausted or requests wait a long time | Pool too small, sessions not closed, or load exceeds server capacity | Inspect metrics/logs, pool configuration, and session lifecycle |
| Transaction does not span operations | Missing transaction manager or calls bypassing proxy boundaries | Check transaction configuration and `@Transactional` placement |
| Two connections exist with different configs | Unintentionally defining a custom Driver bean alongside auto-configuration | Check number of Driver beans and where they are created |

Do not treat every error by blindly increasing connection pool sizes or timeouts. First determine whether the error lies in connectivity, database permissions, mapping, repositories, or transactions. Adjusting the right layer prevents masking root causes and keeps configuration maintainable.

## 9. Configuration Verification Workflow

After changing configuration, verify in the following order:

1. **Verify the Driver:** check environment URI and authentication; you can call `driver.verifyConnectivity()` in a health check step or appropriate integration test.
2. **Verify the database:** confirm the user has access privileges for the selected default database.
3. **Verify SDN mapping:** try reading or saving a simple entity with `@Node` and a valid identifier.
4. **Verify repositories:** invoke a repository method or a parameterized Cypher query.
5. **Verify transactions:** test a use case with multiple write operations and verify rollback on an error inside the transaction.
6. **Observe resources:** monitor connection count, pool wait time, query duration, and logs under expected load.

A successful Driver check only proves that the transport layer can talk to the server. It does not prove that SDN entity mapping, repository scanning, or transactions are configured properly. Conversely, if a repository fails to work after connectivity is verified, do not immediately conclude that the Driver is broken.

## 10. Self-Check Exercises

1. List three configuration examples belonging to the Neo4j Java Driver and explain why.
2. Why do `spring.neo4j.uri` and `spring.data.neo4j.database` belong to two different scopes?
3. An application connects successfully, but repositories are not created. Which SDN components will you inspect?
4. When is a custom Driver bean needed? What must be verified when auto-configuration backs off?
5. Explain the role of `@Transactional` in a use case calling multiple repository methods.
6. Why is increasing the connection pool not a default fix for every timeout error?

After completing this lesson, you should be able to identify which configuration controls Driver connectivity and which controls SDN mapping, repositories, default database, and transactions. This separation keeps Spring Data Neo4j configuration clear, easy to verify, and tailored to each deployment environment.
