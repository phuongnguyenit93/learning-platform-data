# Loading Sample Data and Separating Configuration by Environment

A Spring Data Neo4j application often needs sample data for development, testing, and demonstrations. At the same time, the application may run in multiple environments such as local workstations, integration testing, staging, and production. Each environment has its own Neo4j address, database, credentials, and data policies.

This lesson explains how to load sample data in a safely repeatable way, and how to organize configuration using Spring Boot profiles and environment variables. The goal is to start the graph data layer consistently, protect connection secrets, and prevent demo data from entering real systems.

## 1. Distinguishing Sample Data, Test Data, and Production Data

Before writing initialization code, clarify what data is loaded and in which environment:

| Data Type | Purpose | Where Used | How to Manage |
|---|---|---|---|
| Sample data (seed data) | Create a small, easy-to-understand graph for development or demos | Primarily `dev` environment | Controlled Cypher script or initializer |
| Test fixture data | Prepare deterministic state for each test | Unit/integration tests | Test setup, transactions, or dedicated database |
| Production data | Real business data | `prod` | Approved business workflows and data ingestion processes |

Do not use the same initialization approach for all three categories. Sample data can usually be recreated; test fixtures must be isolated so tests produce repeatable results; production data requires proper ingestion, validation, and auditing workflows.

Across the Spring Data Neo4j module, the running example uses two node types `Person` and `Movie`, connected by the `ACTED_IN` relationship:

```text
(Person {personId, name})-[:ACTED_IN]->(Movie {movieId, title})
```

The `personId` and `movieId` properties are stable business keys used to identify sample records. They allow the initializer to find the exact same nodes on subsequent application startups.

## 2. Preparing Constraints Before Loading Data

Seed data should have explicit identifying keys. If you only use `CREATE`, each application startup could create duplicate nodes. Using `MERGE` on a stable key makes the statement repeatable without creating duplicates.

To protect business keys when multiple processes initialize concurrently, create uniqueness constraints in Neo4j:

```cypher
CREATE CONSTRAINT person_person_id_unique IF NOT EXISTS
FOR (p:Person)
REQUIRE p.personId IS UNIQUE;

CREATE CONSTRAINT movie_movie_id_unique IF NOT EXISTS
FOR (m:Movie)
REQUIRE m.movieId IS UNIQUE;
```

These constraints ensure each `personId` belongs to only one `Person` node and each `movieId` belongs to only one `Movie` node. Constraint names should follow a consistent naming convention so they remain easy to manage as the schema evolves.

In real systems, schema constraints should be managed through migrations or a versioned schema deployment process. You can run the statements above in Neo4j Browser during learning, but production application instances should not arbitrarily alter schema on startup.

## 3. Loading Data via Cypher with MERGE

A single Cypher statement can create or match nodes by key, update sample properties, and create the relationship:

```cypher
MERGE (p:Person {personId: $personId})
SET p.name = $personName
MERGE (m:Movie {movieId: $movieId})
SET m.title = $movieTitle
MERGE (p)-[:ACTED_IN]->(m)
```

`MERGE` matches an existing pattern; if none exists, it creates the pattern. `SET` updates properties with the supplied values. Because the nodes are identified by stable keys, re-running the statement matches the exact existing nodes. The relationship is also merged by node pair and `ACTED_IN` type, avoiding duplicate relationships for the same node pair in this pattern.

Parameters `$personId`, `$personName`, `$movieId`, and `$movieTitle` are passed separately. Never concatenate data into Cypher strings using string concatenation; parameters keep queries safe and reusable.

Note: `SET` in the example above overwrites `name` and `title` with the seed values on every run. This behavior suits demo data with fixed values. For data that users might edit, consider `ON CREATE SET` to assign initial values only, or run seeding strictly against a dedicated development database.

## 4. Automatically Loading Data on Application Startup

Spring Boot provides `CommandLineRunner` and `ApplicationRunner` to run work after the application context is initialized. You can combine `CommandLineRunner` with `Neo4jClient` to execute Cypher statements when the development profile is active.

```java
import org.springframework.boot.CommandLineRunner;
import org.springframework.context.annotation.Profile;
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.stereotype.Component;

@Component
@Profile("dev")
public class DevelopmentDataInitializer implements CommandLineRunner {

    private final Neo4jClient neo4jClient;

    public DevelopmentDataInitializer(Neo4jClient neo4jClient) {
        this.neo4jClient = neo4jClient;
    }

    @Override
    public void run(String... args) {
        neo4jClient.query("""
            MERGE (p:Person {personId: $personId})
            SET p.name = $personName
            MERGE (m:Movie {movieId: $movieId})
            SET m.title = $movieTitle
            MERGE (p)-[:ACTED_IN]->(m)
            """)
            .bind("person-001").to("personId")
            .bind("An").to("personName")
            .bind("movie-001").to("movieId")
            .bind("Summer").to("movieTitle")
            .run();
    }
}
```

`Neo4jClient` is Spring Data Neo4j's API for executing Cypher and handling results. The `bind(value).to("parameterName")` calls bind Java values to named parameters in the query. `@Profile("dev")` ensures this component is registered only when the `dev` profile is active.

Therefore, when running the application with the `dev` profile, sample data is loaded automatically. When running with the `prod` profile, the initializer is not created and demo data is not written to the production database.

If you need to load many nodes and relationships, you can group them into one or a few parameterized Cypher statements. For large datasets, do not stuff hundreds of thousands of operations into a `CommandLineRunner`; use import tools, controlled batching, or a dedicated data pipeline instead.

### MERGE, CREATE, and Safe Repeatability

| Statement | Behavior | When Appropriate |
|---|---|---|
| `CREATE` | Always creates a new node or relationship | When every execution must intentionally create a new entity |
| `MERGE` | Matches a pattern; creates only if the pattern does not exist | Repeatable seed data with stable keys |
| `SET` | Assigns or updates properties | Synchronizing properties to seed values |
| `ON CREATE SET` | Assigns properties only when `MERGE` creates a new pattern | Initializing default values without overwriting later edits |
| `ON MATCH SET` | Updates properties only when the pattern already exists | Adjusting existing records when re-running seed intentionally |

`MERGE` does not replace a uniqueness constraint. When multiple processes run concurrently, constraints protect uniqueness in the database. In addition, the pattern in `MERGE` must be designed carefully: if you include mutable properties inside the pattern, Neo4j may treat it as a different pattern and create extra nodes. Use only stable keys in the pattern, then update remaining properties with `SET`.

## 5. Separating Common Configuration and Profile Configuration

Spring Boot supports a shared configuration file `application.yml` and profile-specific files such as `application-dev.yml`, `application-test.yml`, or `application-prod.yml`. Profile configuration is loaded when the corresponding profile is activated and can override shared values.

Example layout:

```text
src/main/resources/
  application.yml
  application-dev.yml
  application-test.yml
  application-prod.yml
```

`application.yml` holds common application configuration:

```yaml
spring:
  application:
    name: graph-learning
  neo4j:
    authentication:
      username: ${NEO4J_USERNAME:neo4j}
      password: ${NEO4J_PASSWORD}
    database: ${NEO4J_DATABASE:neo4j}
```

The URI can be placed per profile to avoid pointing to the wrong environment's database address.

### The dev Profile

`application-dev.yml` is for development machines:

```yaml
spring:
  neo4j:
    uri: ${NEO4J_URI:bolt://localhost:7687}
```

The default points to local Neo4j. Username has a default for learning environments, while the password still must be provided via the `NEO4J_PASSWORD` environment variable.

### The test Profile

`application-test.yml` can point to a separate Neo4j instance for testing:

```yaml
spring:
  neo4j:
    uri: ${NEO4J_URI:bolt://localhost:7688}
```

In CI or integration tests, provision a temporary database via Testcontainers or an isolated test environment. Never run tests against a production database because fixtures may create, modify, or delete data.

### The prod Profile

`application-prod.yml` requires the URI to be provided by the deployment environment:

```yaml
spring:
  neo4j:
    uri: ${NEO4J_URI}
```

In production, `NEO4J_URI`, `NEO4J_USERNAME`, `NEO4J_PASSWORD`, and the database name should be supplied through deployment configuration or a secret manager. For Neo4j services supporting TLS connections, use the appropriate secure URI such as `neo4j+s://...` per provider guidance. Never commit passwords, tokens, or URIs containing credentials to Git.

## 6. Activating Profiles and Providing Environment Variables

A profile can be activated via the `SPRING_PROFILES_ACTIVE` environment variable or a command-line argument.

Example in PowerShell during local development:

```powershell
$env:SPRING_PROFILES_ACTIVE = "dev"
$env:NEO4J_URI = "bolt://localhost:7687"
$env:NEO4J_USERNAME = "neo4j"
$env:NEO4J_PASSWORD = "your-local-password"
$env:NEO4J_DATABASE = "neo4j"
./mvnw spring-boot:run
```

Example in Bash:

```bash
export SPRING_PROFILES_ACTIVE=dev
export NEO4J_URI=bolt://localhost:7687
export NEO4J_USERNAME=neo4j
export NEO4J_PASSWORD='your-local-password'
export NEO4J_DATABASE=neo4j
./mvnw spring-boot:run
```

Or pass the profile when running the application:

```bash
java -jar app.jar --spring.profiles.active=dev
```

Do not hardcode `spring.profiles.active: dev` in the shared `application.yml`. If that configuration is packaged into a deployment artifact, the application could accidentally enable the sample data initializer in another environment. Let the deployment pipeline specify the profile explicitly.

Environment variables also allow the same artifact to run across multiple environments without modifying config files inside the JAR. Keep Spring Boot's property precedence rules in mind: command-line arguments and environment variables can override values in configuration files. When debugging, verify which profile is actually active and which configuration source provided the connection values.

## 7. Protecting Secrets and Avoiding Environment Misconfiguration

Important principles when managing Neo4j configuration:

- Never store real passwords in `application.yml`, `application-dev.yml`, or any file committed to Git.
- Use environment variables, a secret manager, or your deployment platform's secret injection mechanism to supply credentials.
- Separate accounts and databases across dev, test, staging, and production whenever possible.
- Grant the minimum required privileges to each application; do not use an administrator account for routine application workloads.
- Never enable the sample data initializer in production. Use `@Profile("dev")` and optionally add `@ConditionalOnProperty` if an explicit on/off toggle is needed.
- Never log passwords or connection strings containing credentials during startup or error reporting.
- When changing a URI or credentials, update secrets in the right environment and verify connectivity before routing traffic to the new release.

If you need an extra toggle to control seed data, you can combine a profile with a property:

```java
@Component
@Profile("dev")
@ConditionalOnProperty(
    name = "app.neo4j.seed.enabled",
    havingValue = "true"
)
public class DevelopmentDataInitializer implements CommandLineRunner {
    // Seed data execution logic as in the example above.
}
```

And configure it in `application-dev.yml`:

```yaml
app:
  neo4j:
    seed:
      enabled: true
```

With this setup, the initializer runs only when the `dev` profile is active and the property is enabled. In tightly controlled environments, you can default it to `false` and enable it explicitly in local configuration files or launch commands.

## 8. Verifying Data and Configuration After Startup

After starting the application with the `dev` profile, you can use Neo4j Browser to verify the data:

```cypher
MATCH (p:Person {personId: 'person-001'})
OPTIONAL MATCH (p)-[r:ACTED_IN]->(m:Movie)
RETURN p, r, m
```

Check node counts by key:

```cypher
MATCH (p:Person)
RETURN count(p) AS people;

MATCH (m:Movie)
RETURN count(m) AS movies;
```

Start the application a second time and re-run the queries. If the seed is designed to be idempotent, nodes with the same `personId` and `movieId` will not increase across runs, and `ACTED_IN` relationships will not be duplicated for the same pattern.

When checking configuration, confirm that:

1. The intended profile is active, such as `dev` or `test`.
2. The URI points to the correct Neo4j server and port for the current environment.
3. Username, password, and database are properly set, not leftover values from another environment.
4. The application can connect and has permissions to execute the required queries.
5. The seed component is created only in allowed profiles and does not appear in production.

Do not assume data is correct solely because the application starts cleanly. Verify nodes, relationships, and record counts with concrete queries.

## 9. Common Issues

| Symptom | Possible Cause | How to Fix |
|---|---|---|
| Cannot connect to Neo4j | Wrong URI, server not running, port closed, or invalid credentials | Check URI, server status, username/password, and access permissions. |
| Password not loaded | `NEO4J_PASSWORD` variable not set or misspelled variable name | Check the application runtime environment and secret source. |
| Seed creates duplicate nodes | Used `CREATE`, merged on mutable properties, or missing constraints | Use stable business keys in `MERGE` and create uniqueness constraints. |
| Seed overwrites edited data | Used `SET` on every startup | Use `ON CREATE SET`, or seed only a dedicated demo database. |
| Seed runs in production | Dev profile activated by mistake or component not profile-restricted | Check `SPRING_PROFILES_ACTIVE`, use `@Profile("dev")`, and add a config toggle. |
| No data found after startup | Initializer not registered, wrong profile, or seed statement failed | Check startup logs, active profile, and run verification queries. |
| Tests pollute shared database | Fixtures run against a non-isolated database | Use a dedicated Neo4j for tests, Testcontainers, or clean up data in the test lifecycle. |

## 10. Recommended Project Workflow

1. Declare the `spring-boot-starter-data-neo4j` dependency and basic connection settings.
2. Create `dev`, `test`, and `prod` profiles with separate URIs and parameters.
3. Move credentials out to environment variables or a secret manager.
4. Define business keys for sample data and create corresponding uniqueness constraints.
5. Write seed Cypher using `MERGE` and named parameters so it can run repeatedly.
6. Guard the initializer with `@Profile("dev")`; keep test fixtures separate from demo data.
7. Start with the profile active, verify nodes and relationships via Cypher, then restart once more to verify idempotency.
8. In production, let the deployment pipeline supply the profile, URI, and secrets; never enable demo seeding.

## 11. Key Takeaways

Good sample data loading relies on stable identifying keys, using `MERGE` instead of `CREATE` when repeatable execution is desired, and protecting keys with uniqueness constraints. With Spring Data Neo4j, you can use `Neo4jClient` inside a `CommandLineRunner` to load seed data on startup while restricting the component with `@Profile("dev")` to avoid affecting real environments.

Spring Boot profiles separate configuration by environment, while environment variables and secret managers keep connection details outside source code. Combining these two mechanisms with Cypher verification ensures your application initializes development data consistently and connects to the right Neo4j database in every deployment environment.
