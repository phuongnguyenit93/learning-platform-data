# Configuring spring.neo4j and spring.data.neo4j.database

For a Spring Data Neo4j application to connect to the right server and operate on the right database, you need to configure two main property groups. `spring.neo4j` describes the Bolt connection, authentication credentials, and Neo4j Java Driver options. `spring.data.neo4j.database` selects the database that Spring Data Neo4j uses when executing data operations.

These two property groups have distinct roles: the URI tells the application which server to connect to and with which protocol, while the database name tells the application which database inside that server to operate on. Configuring both clearly keeps local, test, and production environments consistent.

## 1. Preparing Dependencies and Connection Information

Spring Boot applications typically use the `spring-boot-starter-data-neo4j` starter. This starter brings Spring Data Neo4j and the required integration components into the application, and lets Spring Boot auto-configure Neo4j Java Driver based on the `spring.neo4j` properties.

Example Gradle dependency declaration when the project already uses Spring Boot dependency management:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-neo4j")
}
```

Before configuring, gather the following details:

- **Connection URI:** hostname, port, and scheme used by Neo4j Driver.
- **Username:** the application's Neo4j account.
- **Password:** the corresponding password.
- **Database:** the name of the database the application will access, e.g. `neo4j`.
- **TLS and routing:** whether the environment requires encrypted connections or uses a cluster.

With Neo4j installed locally, Bolt normally listens on port `7687`. The default Neo4j Browser is typically accessed over HTTP on port `7474`; that is an administrative web UI, not the Bolt URI used to configure Neo4j Driver.

## 2. Basic Configuration in application.yml

Both important property groups can be placed in `src/main/resources/application.yml`:

```yaml
spring:
  neo4j:
    uri: ${NEO4J_URI:bolt://localhost:7687}
    authentication:
      username: ${NEO4J_USERNAME:neo4j}
      password: ${NEO4J_PASSWORD}
  data:
    neo4j:
      database: ${NEO4J_DATABASE:neo4j}
```

Meaning of each property:

| Property | Role | Example |
|---|---|---|
| `spring.neo4j.uri` | Connection address used by Neo4j Driver | `bolt://localhost:7687` |
| `spring.neo4j.authentication.username` | Account username to authenticate with Neo4j | `neo4j` |
| `spring.neo4j.authentication.password` | Account password | Loaded from the `NEO4J_PASSWORD` environment variable |
| `spring.data.neo4j.database` | Target database for Spring Data Neo4j operations | `neo4j` |

The `${VAR_NAME:default_value}` syntax lets Spring read a value from an environment variable and fall back to the value after `:` if the variable is not set. For example, if `NEO4J_URI` is unset, the application uses `bolt://localhost:7687`. In the configuration above, the password has no default; `NEO4J_PASSWORD` must be supplied when running the application.

Never put real passwords into configuration files committed to Git. Use environment variables, a secret manager, or your deployment platform's secret injection mechanism. The `neo4j` username and localhost address in the example are only appropriate for controlled development environments.

## 3. Distinguishing Connection URI and Database Name

`spring.neo4j.uri` and `spring.data.neo4j.database` do not substitute for one another.

- The URI routes the connection to a Neo4j server or cluster. It includes the scheme, hostname, and optionally a port.
- Database is the logical database name inside the Neo4j server. A single server can manage multiple databases, depending on the deployed version and edition.

For instance, an application might connect to `bolt://db.internal:7687` while selecting the `orders` database. If you only switch the target database to `catalog`, the URI stays the same; only `spring.data.neo4j.database` changes.

If no database is specified, the driver or integration setup may use the server's or account's default database. Avoid relying on defaults when your application uses multiple databases or multiple environments. Configure the database name explicitly and ensure that the database exists and the application user has permission to access it.

Common database name configuration examples:

```yaml
spring:
  data:
    neo4j:
      database: orders
```

Or passed via an environment variable:

```text
NEO4J_DATABASE=orders
```

Database names must follow Neo4j's naming rules. In real deployment environments, standardize database names by role and environment, and avoid sharing the same database across unrelated applications unless data sharing is intentional.

## 4. Choosing the Right URI Scheme

Neo4j Java Driver supports these common connection schemes:

| Scheme | Meaning | Use Case |
|---|---|---|
| `bolt://` | Direct Bolt connection, TLS not enabled by scheme | Local machine or protected development network |
| `neo4j://` | Bolt connection with routing support | Neo4j cluster or environments requiring routing |
| `bolt+s://` | Direct Bolt over TLS with certificate verification | Encrypted direct connections |
| `neo4j+s://` | Routed connection over TLS with certificate verification | Neo4j clusters or managed services requiring TLS |

Example configuration for a TLS-enabled Neo4j service:

```yaml
spring:
  neo4j:
    uri: neo4j+s://graph.example.com
    authentication:
      username: ${NEO4J_USERNAME}
      password: ${NEO4J_PASSWORD}
  data:
    neo4j:
      database: ${NEO4J_DATABASE:orders}
```

The `+s` scheme requires a TLS connection and verifies certificates according to the environment's trust configuration. The server must present a valid certificate and the hostname must match. Never downgrade certificate verification just to make connection errors disappear in production. If your system uses internal certificates, configure the trust store or CA certificate according to your organization's deployment guidelines.

Do not put `http://localhost:7474` in `spring.neo4j.uri`. The driver uses the Bolt protocol, not the Neo4j Browser web URL or HTTP admin endpoint.

## 5. Separating Configuration by Environment

Each environment may have a different URI and database. Spring Boot supports profiles to separate local, test, and production configurations.

Example `application-local.yml`:

```yaml
spring:
  neo4j:
    uri: bolt://localhost:7687
    authentication:
      username: neo4j
      password: ${NEO4J_PASSWORD}
  data:
    neo4j:
      database: neo4j
```

Example `application-prod.yml`:

```yaml
spring:
  neo4j:
    uri: ${NEO4J_URI}
    authentication:
      username: ${NEO4J_USERNAME}
      password: ${NEO4J_PASSWORD}
  data:
    neo4j:
      database: ${NEO4J_DATABASE}
```

Activate a profile via the `SPRING_PROFILES_ACTIVE=local` or `SPRING_PROFILES_ACTIVE=prod` environment variable. A profile only selects the corresponding config set; environment variables still must be provided if the config file references them.

Spring Boot also supports setting properties directly via environment variables using relaxed binding rules. Common variable names include:

| Property | Environment variable |
|---|---|
| `spring.neo4j.uri` | `SPRING_NEO4J_URI` |
| `spring.neo4j.authentication.username` | `SPRING_NEO4J_AUTHENTICATION_USERNAME` |
| `spring.neo4j.authentication.password` | `SPRING_NEO4J_AUTHENTICATION_PASSWORD` |
| `spring.data.neo4j.database` | `SPRING_DATA_NEO4J_DATABASE` |

When using property-named environment variables directly, ensure you do not simultaneously set multiple conflicting configuration sources that make it unclear which source takes precedence. You can inspect effective properties via appropriate startup logs or Spring Boot Actuator in a secured development environment; avoid publicly exposing endpoints containing sensitive information.

## 6. Configuring the Connection Pool When Needed

Neo4j Java Driver manages a pool of connections to reuse sessions and connections efficiently. Spring Boot provides several properties under `spring.neo4j.pool`, such as limiting pool size and connection acquisition timeout:

```yaml
spring:
  neo4j:
    pool:
      max-connection-pool-size: 40
      connection-acquisition-timeout: 30s
```

These numbers are configuration examples only, not optimal values for every system. Pool sizing should account for the number of application instances, concurrent requests, Neo4j connection limits, and query execution times. Increasing the pool too much can add load to the database without improving throughput.

Measure active connection count, connection acquisition wait time, and query latency before tuning. Check the list of supported properties for the Spring Boot version your project uses, as options and defaults can vary across versions.

## 7. Spring Boot Auto-Configuration of Driver and Repositories

When the starter is declared and connection properties are valid, Spring Boot auto-configures `org.neo4j.driver.Driver`, Spring Data Neo4j integration, and repositories. Typical applications do not need to create a `Driver` bean manually just to change URI, username, password, or database.

Repository example:

```java
import java.util.Optional;

import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository extends Neo4jRepository<Person, String> {
    Optional<Person> findByEmail(String email);
}
```

The repository uses the Spring-managed connection configuration. The database is selected via `spring.data.neo4j.database`, while entity mapping and query execution are handled by Spring Data Neo4j.

Only define a custom `Driver` bean when specialized settings cannot be satisfied by auto-configuration. When configuring a `Driver` manually, you become responsible for authentication configuration, lifecycle management, and closing the `Driver` on application shutdown. Also verify interactions with other auto-configured beans so you do not inadvertently lose database selection or transaction manager configuration.

## 8. Verifying the Connection and Selected Database

Connection verification should be run from the Spring Boot application itself because being able to open Neo4j Browser does not prove the application uses the right URI, credentials, or database.

You can use Neo4j Browser to check server-side information:

```cypher
SHOW DATABASES;
```

This command verifies that the target database exists and is in a healthy state. The account running it must have privileges to view database metadata. Next, execute a simple query through a repository or the application's `Neo4jClient` to verify the live configuration.

Example using `Neo4jClient` to test a read query:

```java
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Component;

@Component
public class Neo4jConnectionCheck {

    private final Neo4jClient neo4jClient;

    public Neo4jConnectionCheck(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    public long check() {
        return neo4jClient.query("RETURN 1 AS value")
                .fetchAs(Long.class)
                .mappedBy((typeSystem, record) -> record.get("value").asLong())
                .one()
                .orElseThrow();
    }
}
```

If the method returns `1`, the application has executed a query using the active Neo4j configuration. To verify the exact database, check the current database name using a Cypher query suitable for your Neo4j version and account privileges, or check a test record that exists only in the target database.

## 9. Common Configuration Errors

| Symptom | Possible Cause | How to Check and Fix |
|---|---|---|
| Connection refused | Wrong host/port, Neo4j not running, or port not published | Check `spring.neo4j.uri`, server status, and Bolt port `7687` |
| Authentication failure | Wrong username or password, or secret not passed | Check environment variables and the Neo4j account; never log passwords |
| Database not found | `spring.data.neo4j.database` points to a non-existent database | Verify the name with `SHOW DATABASES` and fix the configuration |
| Not authorized | Account can sign in but lacks permissions on the database | Grant the minimum required privileges on the target database |
| TLS handshake or certificate error | Mismatched TLS scheme, CA, or hostname | Check `+s`, server certificate, hostname, and trust store |
| Application connects but reads empty data | Wrong database selected or data resides in another environment | Verify the selected database and inspect data in the exact database |
| Requests wait long before running queries | Pool exhausted or queries hold connections too long | Monitor pool metrics, query duration, and concurrency before raising limits |

When troubleshooting, read the root cause in the exception and Neo4j Driver logs. Avoid putting passwords, tokens, or sensitive connection details into logs, screenshots, or bug reports.

## 10. Hands-On Exercise

Perform the following steps in a development Neo4j environment:

1. Start Neo4j and verify Bolt is listening on `localhost:7687`.
2. Create or verify that the `neo4j` database exists and the application account has access permissions.
3. Set `NEO4J_PASSWORD` in the application runtime environment.
4. Configure `spring.neo4j.uri`, `spring.neo4j.authentication.username`, `spring.neo4j.authentication.password`, and `spring.data.neo4j.database` in `application.yml`.
5. Start Spring Boot and invoke a repository method or `Neo4jClient` to run `RETURN 1 AS value`.
6. Change `NEO4J_DATABASE` to another created database, restart the application, and confirm data is read from the new database.
7. Intentionally misconfigure the port, password, and database in your dev environment to recognize each corresponding error category.

After completing this exercise, you should be able to explain why changing `spring.neo4j.uri` switches the application to another server, whereas changing `spring.data.neo4j.database` only switches the target database on the connected server. You should also know how to pass secrets securely and verify that the application is using the right database.

## Conclusion

`spring.neo4j` configures the Neo4j Driver connection, including URI and authentication credentials; `spring.data.neo4j.database` selects the database for Spring Data Neo4j. Configure both explicitly, separate values via profiles or environment variables, protect credentials, and choose a URI scheme matching your TLS and topology requirements. Verifying connectivity from the application itself helps catch host, permission, and target-database issues early before developing complex repositories and Cypher queries.
