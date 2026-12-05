# Creating or Using the Spring Boot-Provided Neo4jClient

`Neo4jClient` is the imperative query API of Spring Data Neo4j (SDN), built on top of the Neo4j Java Driver. It allows you to send Cypher queries, bind parameters, and map returned records to the Java types your application needs. In a Spring Boot application using the Spring Data Neo4j starter, you usually do not need to create the client manually: inject the `Neo4jClient` bean provided by auto-configuration.

Understanding how the client is initialized and managed across its lifecycle helps avoid creating unnecessary drivers, duplicating connection configuration, and placing queries in the wrong layer. Repositories fit entity operations defined by domain contracts; `Neo4jClient` fits when you need custom Cypher, aggregated results, or application-mapped projections.

## 1. Where Does Neo4jClient Sit in the Application?

`Neo4jClient` sits in the data access layer and operates on top of the Neo4j Java Driver. It provides a fluent API to build queries, pass parameters, and read results. The client does not replace Neo4j Server, does not create schemas automatically, and is not an independent connection pool.

~~~mermaid
flowchart TD
    A[Controller or API] --> B[Service]
    B --> C[Repository / Neo4jTemplate]
    B --> D[Custom data access using Neo4jClient]
    C --> E[Neo4j Java Driver]
    D --> E
    E --> F[(Neo4j Database)]
~~~

Each component has its own role:

- `Neo4jRepository`: entity operations, CRUD, and derived queries by method name.
- `Neo4jTemplate`: template-level entity operations using SDN's mapping metadata.
- `Neo4jClient`: executes Cypher and allows custom record mapping as needed.
- Neo4j Java Driver: manages communication, sessions, and transactions with Neo4j Server.

You can inject `Neo4jClient` into a custom repository or a dedicated query service. Do not let controllers directly manage the driver or write database queries.

## 2. Adding Dependencies and Configuring the Connection

With Spring Boot, the typical dependency is the starter:

~~~gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-neo4j")
}
~~~

Declare the connection in `application.yml`:

~~~yaml
spring:
  neo4j:
    uri: bolt://localhost:7687
    authentication:
      username: neo4j
      password: ${NEO4J_PASSWORD}
    database: neo4j
~~~

The meaning of each property:

- `spring.neo4j.uri`: the Neo4j address, typically using the `bolt://` or `neo4j://` scheme depending on topology and connection mode.
- `spring.neo4j.authentication.username`: the connection username.
- `spring.neo4j.authentication.password`: the password, which should come from an environment variable or secret store.
- `spring.neo4j.database`: the target database if the application needs to select a specific database.

When the starter and configuration are valid, Spring Boot automatically configures the Neo4j Java Driver along with SDN's data access components, including `Neo4jClient`. Custom beans provided by the application may cause part of the auto-configuration to back off according to Spring Boot's conditional mechanism.

Do not commit real passwords into source control. In deployment environments, use a secret manager or the appropriate secure configuration mechanism.

## 3. Injecting the Spring Boot-Provided Neo4jClient

This is the standard usage in a Spring Boot application:

~~~java
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Repository;

@Repository
public class PersonQueryRepository {

    private final Neo4jClient neo4jClient;

    public PersonQueryRepository(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }
}
~~~

Spring manages the bean lifecycle and injects the client into the constructor. You do not need to call `new Neo4jClient(...)` in every repository or create a new driver for each request.

Constructor injection offers several benefits:

- Dependencies are explicitly stated in the constructor.
- The object can hold `final` references.
- Beans are easy to replace in test configurations.
- The data access layer does not manage connections outside the application's shared configuration.

If your application does not use Spring Boot, or you are configuring SDN manually outside auto-configuration, you can create the client from an already managed `Driver`:

~~~java
import org.neo4j.driver.Driver;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.neo4j.core.Neo4jClient;

@Configuration
public class Neo4jClientConfiguration {

    @Bean
    Neo4jClient neo4jClient(Driver driver) {
        return Neo4jClient.create(driver);
    }
}
~~~

Only declare this bean manually when the current configuration does not already provide `Neo4jClient` or when you intentionally want to customize how the client is created. If auto-configuration already creates the bean, declaring another bean of the same type can cause conflicts or alter configuration behavior.

## 4. When You Need to Create the Driver Manually

In a typical Spring Boot application, prefer using the `Driver` already configured by Boot. If you need to configure the connection yourself in a Spring application without auto-configuration, create a shared `Driver` bean:

~~~java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class Neo4jDriverConfiguration {

    @Bean(destroyMethod = "close")
    Driver neo4jDriver(
            @Value("${app.neo4j.uri}") String uri,
            @Value("${app.neo4j.username}") String username,
            @Value("${app.neo4j.password}") String password) {

        return GraphDatabase.driver(
            uri,
            AuthTokens.basic(username, password)
        );
    }
}
~~~

This example uses custom `app.neo4j.*` properties because the application is managing the configuration itself. `destroyMethod = "close"` instructs Spring to close the driver when the application context shuts down.

`Driver` is a shared object throughout the application lifecycle and is designed to be reused across requests. Do not call `GraphDatabase.driver(...)` inside individual query methods. Repeatedly creating new drivers increases connection overhead and makes resource management difficult.

Once you have a `Driver`, you can create `Neo4jClient` with `Neo4jClient.create(driver)` as shown in the previous section. The driver should be closed exactly once when the application shuts down; do not close the driver after each query.

## 5. Executing Queries and Binding Parameters

Example of finding a person's name by email:

~~~java
import java.util.Optional;

import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Repository;

@Repository
public class PersonQueryRepository {

    private final Neo4jClient neo4jClient;

    public PersonQueryRepository(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    public Optional<String> findNameByEmail(String email) {
        return neo4jClient.query("""
                MATCH (p:Person)
                WHERE p.email = $email
                RETURN p.name AS name
                """)
            .bind(email).to("email")
            .fetchAs(String.class)
            .mappedBy((typeSystem, record) -> record.get("name").asString())
            .one();
    }
}
~~~

Execution flow:

1. `query(...)` accepts the Cypher query.
2. `bind(email).to("email")` binds the Java value to the `$email` parameter.
3. `fetchAs(String.class)` declares the result type expected by the caller.
4. `mappedBy(...)` converts the record into a string from the `name` column.
5. `one()` returns `Optional<String>` for the zero-or-one result case.

Use parameters instead of concatenating input strings into Cypher. This separates data from query syntax, properly handles special characters, and reduces the risk of Cypher injection.

`one()` is suitable when the query condition guarantees at most one record, such as an email with a uniqueness constraint. If a query can return multiple records, use `all()` or explicitly limit the results; do not use `one()` to implicitly pick an arbitrary record.

## 6. Common Ways to Read Results

`Neo4jClient` supports several ways to retrieve results depending on the count and data type:

~~~java
// All records as maps
Collection<Map<String, Object>> rows = neo4jClient.query("""
        MATCH (p:Person)
        RETURN p.name AS name, p.email AS email
        """)
    .fetch()
    .all();
~~~

~~~java
// A single mapped value
Optional<Long> total = neo4jClient.query("""
        MATCH (p:Person)
        RETURN count(p) AS total
        """)
    .fetchAs(Long.class)
    .mappedBy((typeSystem, record) -> record.get("total").asLong())
    .one();
~~~

Common methods:

| API | Result | When to use |
|---|---|---|
| `fetch().all()` | Collection of records as maps | Need multiple columns and want generic data handling |
| `fetchAs(T.class).mappedBy(...).all()` | Collection of type `T` | Need to map multiple records into DTOs or specific types |
| `fetchAs(T.class).mappedBy(...).one()` | `Optional<T>` | Query returns at most one record |
| `fetchAs(T.class).mappedBy(...).first()` | First `Optional<T>` | Need the first record according to a defined query order |

If you use `first()`, include `ORDER BY` in Cypher whenever ordering matters. Without an explicit order, "first" is not a stable business choice.

## 7. Binding Multiple Parameters

When a query has multiple parameters, you can bind each one individually:

~~~java
return neo4jClient.query("""
        MATCH (p:Person)
        WHERE p.active = $active
          AND p.age >= $minAge
        RETURN p.name AS name
        ORDER BY p.name
        """)
    .bind(true).to("active")
    .bind(18).to("minAge")
    .fetchAs(String.class)
    .mappedBy((typeSystem, record) -> record.get("name").asString())
    .all();
~~~

Or pass a parameter map:

~~~java
Map<String, Object> parameters = Map.of(
    "active", true,
    "minAge", 18
);

return neo4jClient.query("""
        MATCH (p:Person)
        WHERE p.active = $active
          AND p.age >= $minAge
        RETURN p.name AS name
        """)
    .bindAll(parameters)
    .fetchAs(String.class)
    .mappedBy((typeSystem, record) -> record.get("name").asString())
    .all();
~~~

Key names in the map must match the Cypher placeholder names without the `$` prefix. Do not pass a map with extra or missing keys relative to the query without checking; keeping the query and its parameters managed together helps avoid errors when adding or changing conditions.

## 8. Using Neo4jClient in a Service

The data access layer should return types tailored to the use case. The service coordinates those results with business logic:

~~~java
import java.util.Optional;

import org.springframework.stereotype.Service;

@Service
public class PersonService {

    private final PersonQueryRepository queries;

    public PersonService(PersonQueryRepository queries) {
        this.queries = queries;
    }

    public String getDisplayName(String email) {
        return queries.findNameByEmail(email)
            .orElseThrow(() -> new IllegalArgumentException("Person not found"));
    }
}
~~~

This example keeps Cypher details inside the data access layer and lets the service decide how to handle a not-found case. In larger applications, return DTOs instead of letting services depend on `Map<String, Object>` or driver `Record` types.

## 9. Transactions and Resource Lifecycle

`Neo4jClient` uses the driver and participates in Spring Data Neo4j's transaction mechanism when configured in the application context. For business logic involving multiple read/write operations that require atomicity, set the boundary at the service layer with `@Transactional`:

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PersonCommandService {

    private final PersonQueryRepository queries;

    public PersonCommandService(PersonQueryRepository queries) {
        this.queries = queries;
    }

    @Transactional
    public void updatePersonGraph() {
        // Call SDN/Neo4jClient operations belonging to the same use case.
    }
}
~~~

Make sure operations use the same transaction manager and transaction management mechanism. If you open sessions or transactions directly from the driver, do not assume they automatically join an active Spring transaction; use the proper integration mechanism or manage driver transactions explicitly.

For normal queries through `Neo4jClient`, there is no need to manually open a driver `Session` per query. The client manages execution through the driver. When using the Java Driver directly outside the client, you must manage the `Session` and `Result` lifecycle according to the driver API and close the session when finished.

## 10. When to Use Neo4jClient Instead of a Repository?

| Need | Recommended API | Reason |
|---|---|---|
| Entity CRUD by ID | `Neo4jRepository` | Clear contract and minimal boilerplate |
| Find entities by property | Derived query or `@Query` | SDN maps results to entities |
| Aggregation queries such as `count`, `sum` | `Neo4jClient` | Maps directly to scalars or DTOs |
| Custom Cypher returning multiple columns | `Neo4jClient` | Full control over records and result types |
| Template-style entity operations | `Neo4jTemplate` | Leverages SDN mapping metadata |
| Specialized integration needing low-level driver API | Neo4j Java Driver | Direct control over sessions and transactions |

You do not need to use `Neo4jClient` for every query. If a derived query or repository method expresses the business intent clearly, prefer it. Choose the client when you need Cypher flexibility or results that are not full entities.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Creating `Driver` or `Neo4jClient` per request | Increases initialization overhead and complicates resource management | Inject the Spring-managed singleton bean |
| Declaring a manual client when Boot already creates the bean | Can cause conflicts or alter auto-configuration | Inject the existing bean; customize only with good reason |
| Hardcoding passwords in source code | Exposes credentials | Use environment variables or a secret store |
| Concatenating user values into Cypher | Risk of Cypher injection and escaping bugs | Bind via `.bind(...).to(...)` or `.bindAll(...)` |
| Calling `one()` on a query that can return multiple records | Causes result size errors | Use `all()` or apply explicit limits and ordering |
| Calling `first()` without `ORDER BY` | Unstable first result | Define ordering in Cypher |
| Opening a driver session manually and forgetting to close it | Resource leak | Use try-with-resources and proper transaction management |
| Assuming the client creates schemas automatically | Nodes/constraints/indexes do not appear on their own | Manage schemas via migrations or separate Cypher scripts |

## 12. Self-Check

1. When using `spring-boot-starter-data-neo4j`, why do you usually not need to create `Neo4jClient` manually?
2. How does `Neo4jClient` differ from `Neo4jRepository` in intended use?
3. Why should `Driver` be shared across the application lifecycle?
4. Which Cypher placeholder does `.bind(value).to("name")` bind to?
5. What is the difference between `one()`, `first()`, and `all()`?
6. When should you create a `Neo4jClient` bean manually?
7. Why should you avoid opening a driver session per query when using `Neo4jClient`?

In a Spring Boot application, let auto-configuration provide `Neo4jClient` and inject it via constructor. Only create the client manually when managing driver configuration yourself or when you intentionally need a custom setup. Always bind parameter values, choose the appropriate fetch method, and place transactions at business boundaries.