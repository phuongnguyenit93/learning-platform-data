# Health Checks and Access Permissions When the Default Database Differs from the Application Database

A Spring Data Neo4j (SDN) application can use the `appdb` database while the Neo4j account's default database is `neo4j`. This is a valid configuration, yet it can create a discrepancy between health checks and business operations: a health check that opens a session without specifying a database may inspect the default database, whereas the application's repositories access `appdb`.

In that situation, the health endpoint might report DOWN even though the application can read and write the target database; or the health check might report UP because the default database is reachable while the application database lacks permissions or is unavailable. To diagnose accurately, determine which database each session uses, check permissions on the right database, and design readiness probes around the application's actual dependency.

## 1. Default Database and Application Database Are Separate Concepts

Neo4j can host multiple databases within the same DBMS. Each user has a default database configured on the Neo4j side; the driver can open a session to a different database if the session explicitly specifies the database and the user has access privileges.

In a Spring Boot application, the database SDN uses is configured via `spring.data.neo4j.database`:

~~~yaml
spring:
  neo4j:
    uri: neo4j://neo4j-router.internal:7687
    authentication:
      username: app_user
      password: ${NEO4J_PASSWORD}
  data:
    neo4j:
      database: appdb
~~~

`spring.data.neo4j.database` specifies which database configured Spring Data Neo4j components will select when creating a session. This value does not alter the user's default database in Neo4j. An administration tool, health check, or piece of code opening a Driver session directly without specifying a database can still use the user's default database.

| Concept | Determined By | Effect |
|---|---|---|
| User's default database | User configuration in Neo4j | Database selected when a session does not specify a database |
| SDN application database | `spring.data.neo4j.database` or database selection configuration | Database targeted by SDN repositories/templates |
| Database of a Driver session | `SessionConfig.withDatabase(...)` | Specific database for that session |
| Database in Cypher `USE` | Cypher clause and corresponding privileges | Switches query context within permitted scope |

Do not infer the application database solely from the account's default database. Configure and verify the target database explicitly.

## 2. Why Can a Health Check Inspect the Wrong Database?

Spring Boot Actuator auto-configures a Neo4j health contributor when the appropriate dependencies and auto-configuration conditions are met. Per the current Spring Data Neo4j FAQ, Spring Boot's default Neo4j health indicator targets the user's default database. The Driver is configured independently of SDN, so the default health indicator does not automatically pick up the database selection that SDN uses.

If a health check simply calls `driver.session()` without passing a `SessionConfig` with a database, Neo4j selects the user's default database. This differs from SDN repositories using `spring.data.neo4j.database`.

Example:

- User `app_user` has default database `neo4j`.
- The application is configured with `spring.data.neo4j.database: appdb`.
- `appdb` is online and `app_user` has access privileges.
- The `neo4j` database is not granted to `app_user`.
- Repositories access `appdb` successfully, yet a health check opening a default session can fail.

The reverse can also happen: the health check accesses `neo4j` successfully while `appdb` is offline, unprovisioned, or missing required read privileges. Therefore, a generic connectivity check does not necessarily reflect the health of the dependency that business logic actually uses.

When the default database differs from the database SDN selects, the default health check can fail if the user lacks at least `ACCESS` privilege on the default database, even though repositories can still access the application database. Use a custom health contributor that accepts `DatabaseSelectionProvider` to probe the exact database SDN selects. See [Spring Data Neo4j FAQ – The Spring Boot Neo4j health indicator targets the default database](https://docs.spring.io/spring-data/neo4j/reference/faq.html).

## 3. Checking the Right Database with the Neo4j Java Driver

The Neo4j Java Driver lets you select a database per session via `SessionConfig.Builder.withDatabase(...)`. A simple probe can open a session to the right application database and run a lightweight query:

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;
import org.springframework.data.neo4j.core.DatabaseSelection;
import org.springframework.data.neo4j.core.DatabaseSelectionProvider;

public class Neo4jDatabaseProbe {

    private final Driver driver;
    private final DatabaseSelectionProvider databaseSelectionProvider;

    public Neo4jDatabaseProbe(
            Driver driver, DatabaseSelectionProvider databaseSelectionProvider) {
        this.driver = driver;
        this.databaseSelectionProvider = databaseSelectionProvider;
    }

    public void check() {
        var selection = databaseSelectionProvider.getDatabaseSelection();
        var sessionConfig = selection == null
                || selection == DatabaseSelection.undecided()
            ? SessionConfig.defaultConfig()
            : SessionConfig.builder()
                .withDatabase(selection.getValue())
                .build();

        try (var session = driver.session(sessionConfig)) {
            session.run("RETURN 1 AS probe").single();
        }
    }
}
~~~

`RETURN 1` verifies that the driver can open a session and execute a query on the selected database. It does not check all read/write permissions of the application, nor does it prove that labels, properties, or constraints required by business logic are present.

In real configurations, obtain the database selection from the same provider the application uses for SDN. This also works with dynamic database configuration. If an independent probe lives outside the Spring context, you can pass the database name explicitly and use `withDatabase(database)`.

## 4. Creating a Health Indicator That Checks the Application Database

If the default health indicator does not inspect the right target database or cannot be customized as needed, create a custom `HealthIndicator`. Imperative example:

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;
import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.data.neo4j.core.DatabaseSelection;
import org.springframework.data.neo4j.core.DatabaseSelectionProvider;
import org.springframework.stereotype.Component;

@Component("applicationNeo4j")
public class ApplicationNeo4jHealthIndicator implements HealthIndicator {

    private final Driver driver;
    private final DatabaseSelectionProvider databaseSelectionProvider;

    public ApplicationNeo4jHealthIndicator(
            Driver driver,
            DatabaseSelectionProvider databaseSelectionProvider) {
        this.driver = driver;
        this.databaseSelectionProvider = databaseSelectionProvider;
    }

    @Override
    public Health health() {
        var selection = databaseSelectionProvider.getDatabaseSelection();
        var sessionConfig = selection == null
                || selection == DatabaseSelection.undecided()
            ? SessionConfig.defaultConfig()
            : SessionConfig.builder()
                .withDatabase(selection.getValue())
                .build();

        String database = selection == null
                || selection == DatabaseSelection.undecided()
            ? "default"
            : selection.getValue();

        try (var session = driver.session(sessionConfig)) {
            int probe = session.run("RETURN 1 AS probe")
                .single()
                .get("probe")
                .asInt();

            return Health.up()
                .withDetail("database", database)
                .withDetail("probe", probe)
                .build();
        } catch (Exception exception) {
            return Health.down(exception)
                .withDetail("database", database)
                .build();
        }
    }
}
~~~

This bean uses SDN's actual database selection provider. With static configuration, the provider reads the value from `spring.data.neo4j.database`; with dynamic configuration, the provider can select the database per request or tenant. If the provider returns `DatabaseSelection.undecided()`, the session uses the user's default database.

The health contributor name `applicationNeo4j` is the bean ID in this example. When configuring health groups, use the exact ID exposed by Actuator. If you keep the default Neo4j health indicator as well, you can expose both contributors to distinguish general connectivity checks from application database checks.

For reactive applications, implement `ReactiveHealthIndicator` and use the reactive Driver/session API to return `Mono<Health>`. Never call `block()` inside a reactive health check to reuse an imperative implementation; doing so can block an event-loop thread.

## 5. What Should a Health Check Verify?

A health check should have a well-defined scope:

| Probe Type | What It Verifies | What It Does Not Prove |
|---|---|---|
| Driver connectivity | Can connect to the Neo4j endpoint | Application database is accessible |
| Database availability | A session to the target database can execute a lightweight query | User has sufficient privileges for all business queries |
| Read permission | Can run a representative read query on the target graph | Write privileges have been granted |
| Schema readiness | Required indexes, constraints, or seed data are ready | Every use case works |
| Write permission | Can perform a representative write operation | Suitable for continuous execution with real writes |

Do not execute a transaction that writes real data inside a health endpoint. Health endpoints can be polled frequently by orchestrators; continuous writes create side effects and add load. If write permissions must be verified, validate them during migration/deployment preflight or in a dedicated test using probe data that can be safely rolled back.

A `RETURN 1` probe is suitable for confirming the selected database can accept queries. If readiness needs to verify application read permissions, run a lightweight query against a dedicated health label or record that the role is allowed to access. Never run full-graph scan queries inside a health endpoint.

## 6. Granting Access Privileges on the Right Database

Neo4j RBAC separates database access privileges from graph operation privileges. A user must be permitted to access the target database and hold the necessary privileges for its queries.

For example, create an application role and grant database access:

~~~cypher
CREATE ROLE app_role IF NOT EXISTS;
GRANT ACCESS ON DATABASE appdb TO app_role;
~~~

If the application only reads nodes and relationships on the graph, grant appropriate read privileges:

~~~cypher
GRANT MATCH {*} ON GRAPH appdb NODE * TO app_role;
GRANT MATCH {*} ON GRAPH appdb RELATIONSHIP * TO app_role;
~~~

If the application needs to write, grant the exact privileges required for the labels, relationship types, and properties the application manages. Example:

~~~cypher
GRANT CREATE ON GRAPH appdb NODE Person TO app_role;
GRANT CREATE ON GRAPH appdb RELATIONSHIP * TO app_role;
GRANT SET PROPERTY {*} ON GRAPH appdb NODE Person TO app_role;
GRANT SET PROPERTY {*} ON GRAPH appdb RELATIONSHIP * TO app_role;
~~~

This illustrates the Neo4j 5 privilege model; verify exact syntax and available privileges against your deployed Neo4j version. Administrative commands `CREATE ROLE` and `GRANT` are executed against the `system` database by an account with appropriate administrative privileges. Scope permissions to the required graph, labels, relationship types, and properties instead of granting administrative or DBMS-wide permissions to the runtime account.

Once privileges are granted to the role, assign the role to the application user using an administrative account:

~~~cypher
GRANT ROLE app_role TO app_user;
~~~

Never use a Neo4j admin user for the application simply because a health check is failing. First identify which query requires which privilege and grant least-privilege permissions on the right database.

## 7. Distinguishing ACCESS, MATCH, and Write Privileges

Privilege groups generally need to be examined separately:

- `ACCESS ON DATABASE`: allows the user to access the database.
- `MATCH`: allows pattern matching, traversing, and reading specified properties on nodes/relationships within the privilege scope.
- `TRAVERSE`: allows traversing through nodes/relationships within the granted scope.
- `READ`: allows reading specified properties.
- `CREATE`: allows creating nodes or relationships within the granted scope.
- `SET PROPERTY`: allows setting or updating properties.
- `DELETE`: allows deleting nodes/relationships within the privilege scope.

A `RETURN 1` query does not read graph entities, so it can succeed even while `MATCH (p:Person) RETURN p.name` is denied for lacking graph privileges. Conversely, a user might hold graph read privileges while lacking `CREATE` or `SET PROPERTY`, causing repository write operations to fail.

Therefore, separate basic health probes from business-privilege validation. A simple health probe cannot represent all privileges an application needs.

## 8. Inspecting Databases, Users, and Privileges When Diagnosing

An administrative account can inspect existing databases and their status:

~~~cypher
SHOW DATABASES;
~~~

Check a user's roles:

~~~cypher
SHOW USERS;
SHOW ROLES WITH USERS;
~~~

Inspect privileges granted to a role:

~~~cypher
SHOW ROLE app_role PRIVILEGES AS COMMANDS;
~~~

Administrative commands such as `SHOW DATABASES`, `SHOW USERS`, and `SHOW ROLE ... PRIVILEGES` may require corresponding administrative privileges. Never grant these privileges to the runtime user just to make a health check pass. Run them using an appropriately privileged operational account.

When inspecting the application database directly, use a session targeting `appdb` or Cypher `USE appdb` if supported by your version and query context. Specifying the database in `SessionConfig` is usually clearer for a dedicated health probe.

## 9. Separating Runtime and Migration Privileges

Runtime applications and migration tools have different privilege needs:

| Account | Purpose | Typical Required Privileges |
|---|---|---|
| Runtime user | Read/write the graph when handling requests | `ACCESS` and `MATCH`/`CREATE`/`SET PROPERTY`/`DELETE` scoped to business needs |
| Migration user | Create constraints, indexes, alter schema, or backfill | Database/schema administrative privileges and data privileges needed for migrations |
| Monitoring user | Check connectivity/database or read observability metrics | `ACCESS` and minimal read privileges needed for probes |
| Admin user | Manage users, roles, databases, and privileges | Administrative privileges; used only for controlled operations |

Do not grant index creation, user management, or database alteration privileges to the runtime user if the application does not perform those tasks. Migration jobs should use separate credentials and run only inside controlled deployment pipelines.

If runtime and migrations share one account, compromising application credentials can allow schema changes or data management far beyond runtime needs.

## 10. Readiness and Liveness Have Different Goals

When Neo4j is a required dependency for serving requests, database state should affect readiness: an instance should only receive traffic when it can access the application database. However, a transient Neo4j error does not necessarily mean the application process needs to be restarted.

- **Liveness** answers whether the process is still alive. Do not tie every database failure to liveness, as the orchestrator may continuously restart the container while the database is still recovering.
- **Readiness** answers whether the instance is ready to accept requests. You can include the health contributor checking `appdb` in the readiness group.
- **Startup probe** is for slow-starting applications that are not yet ready to receive traffic.

Example Actuator health probe configuration:

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
      show-details: when_authorized
      group:
        readiness:
          include: readinessState,applicationNeo4j
~~~

`applicationNeo4j` is the bean name in the health indicator example above. If using a different contributor, substitute the actual ID. Verify endpoints and groups against Actuator configuration for your exact Spring Boot version.

If the application can still serve certain features when Neo4j is temporarily unavailable, the readiness policy may need to distinguish required and optional dependencies rather than marking the entire instance DOWN.

## 11. Protecting Health Endpoint Information

Health endpoints can leak database names, authentication errors, hostnames, cluster status, or infrastructure details. Do not expose these details publicly unless necessary.

Key principles:

- Expose only the health endpoints needed by load balancers or orchestrators.
- Set `show-details` to `when_authorized` or `never` per policy.
- Never return passwords, URIs containing credentials, or sensitive queries in health details.
- Use security rules to restrict who can view details.
- Separate internal probes from publicly observable endpoints if required by the environment.

For instance, `Health.down(exception)` can include error details; inspect how Actuator serializes details under your current configuration and avoid putting credentials into exception messages.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Health check opens a session without specifying a database | Inspects user's default database instead of SDN's database | Specify `SessionConfig.withDatabase(appdb)` |
| Assuming `spring.data.neo4j.database` changes the user's default database | Standalone Driver sessions may still pick a different default database | Distinguish SDN configuration from Neo4j user configuration |
| Assuming `RETURN 1` UP means the application has full privileges | Business queries may still lack `MATCH`/`CREATE`/`SET PROPERTY` | Verify privileges on the target database via representative queries or preflight checks |
| Granting admin privileges to fix health DOWN | Runtime user holds excessive permissions | Grant `ACCESS` and minimal privileges on the target graph |
| Falling back arbitrarily to the default `neo4j` database | Probe may inspect the wrong database | Read the database from explicit deployment configuration |
| Including the database in liveness | Orchestrator restart loop on transient DB errors | Put the dependency in readiness where appropriate |
| Sharing credentials between runtime and migrations | Larger blast radius if credentials leak | Separate accounts and privileges by purpose |
| Health endpoint runs heavy queries or writes data | Adds load and creates side effects on repeated probes | Use lightweight, read-only queries with bounded timeouts |
| Not checking default health indicator behavior for the Boot version | Misunderstanding which database the contributor inspects | Inspect the implementation and observe actual session databases |

## 13. Diagnostic Workflow When Health and Repositories Disagree

1. Confirm the `spring.data.neo4j.database` value or database selection provider in the running environment.
2. Identify the application user's default database in Neo4j.
3. Check which health contributor is active and which database its session selects.
4. Open a session with `SessionConfig.withDatabase(appdb)` to probe the exact application database.
5. Use an admin account to check `SHOW DATABASES` and database status.
6. Check the runtime user's roles and `ACCESS` privilege on the target database.
7. Check graph privileges required by repository read/write queries.
8. Separate runtime, monitoring, and migration privileges if their needs differ.
9. Include the application database probe in readiness if the database is a mandatory dependency.
10. Restrict health details and ensure endpoints do not leak credentials or internal details.

## 14. Self-Check

1. How does a user's default database differ from the database configured via `spring.data.neo4j.database`?
2. Why can a health check report DOWN while repositories are still working?
3. How does `SessionConfig.withDatabase(...)` solve the database selection issue?
4. What does a `RETURN 1` probe confirm, and what does it fail to confirm?
5. How does `ACCESS ON DATABASE` differ from `MATCH` or `CREATE` privileges on the graph?
6. Why should you not grant administrative privileges to the runtime user just to make a health check pass?
7. When should a Neo4j health contributor be placed in readiness instead of liveness?
8. Why should runtime users and migration users be kept separate?
9. Why is it important to check the default health indicator behavior for your Spring Boot version?

When a user's default database differs from the application database, health checks must inspect the exact dependency that repositories use. Specify the database explicitly for probes, grant `ACCESS` and least-privilege graph permissions on that database, and distinguish readiness from liveness. A passing connectivity health check is only the first step; required read/write permissions and schemas must be verified separately using appropriate checks.

References:

- [Spring Boot Actuator – Health Information](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
- [Neo4j Java Driver – Sessions and database selection](https://neo4j.com/docs/java-manual/current/transactions/)
- [Neo4j Operations Manual – Manage privileges](https://neo4j.com/docs/operations-manual/current/authentication-authorization/manage-privileges/)
- [Spring Data Neo4j FAQ – Multiple databases and database-aware health checks](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
