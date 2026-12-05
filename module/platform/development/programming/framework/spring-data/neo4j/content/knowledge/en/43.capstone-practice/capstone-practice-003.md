# Setting Up the Database, Migrations, Constraints, and Seed Data

In a Spring Data Neo4j (SDN) application, Java entities only describe how to map the graph; they do not create the database, replace a schema management process, or guarantee that seed data is loaded in the proper order. A complete project needs a Neo4j instance, connection configuration, versioned migrations, constraints protecting business keys, and sample data to verify repositories.

This capstone builds a course management graph. We run Neo4j with Docker, connect from Spring Boot via the Neo4j Java Driver, use Neo4j Migrations to apply Cypher migrations, create uniqueness constraints and indexes, seed sample nodes/relationships, and verify everything with an SDN repository and integration tests. This provides end-to-end practice for the `SPRING_DATA_NEO4J` module, where the graph data layer is built from entities, relationships, repositories, Cypher, and transactions.

## 1. Expected Outcomes

Upon completion, the project can:

1. Start a dedicated Neo4j database for the development environment.
2. Connect Spring Boot/SDN to Neo4j over Bolt.
3. Automatically apply migrations on application startup in the local environment.
4. Create uniqueness constraints to protect business keys and indexes for common queries.
5. Load sample data in order: nodes first, relationships second.
6. Add a new migration to introduce a property and backfill existing data.
7. Read migrated data using an SDN repository.
8. Test migrations, constraints, and mapping with Neo4j Testcontainers.

The final graph has three node types and two relationship types:

```mermaid
flowchart LR
    L1[ Learner<br/>email ]
    L2[ Learner<br/>email ]
    C1[ Course<br/>code ]
    C2[ Course<br/>code ]
    T1[ Topic<br/>slug ]
    T2[ Topic<br/>slug ]
    L1 -->|ENROLLED_IN<br/>status, enrolledAt| C1
    L2 -->|ENROLLED_IN<br/>status, enrolledAt| C1
    L1 -->|ENROLLED_IN| C2
    C1 -->|COVERS<br/>position| T1
    C1 -->|COVERS<br/>position| T2
    C2 -->|COVERS| T2
```

| Component | Business key | Typical properties |
|---|---|---|
| `Learner` | `email` | `displayName`, `active`, `createdAt` |
| `Course` | `code` | `title`, `createdAt`, `level` |
| `Topic` | `slug` | `name` |
| `ENROLLED_IN` | A learner enrolls in a course | `enrollmentId`, `status`, `enrolledAt` |
| `COVERS` | A course covers a topic | `position` |

The business key is chosen as `@Id` in the example so the repository can look up nodes by business identifier. Database constraints protect that key's uniqueness even when data is written by Cypher scripts, import jobs, or other applications.

## 2. Project Structure

The files related to this practice are organized as follows:

```text
neo4j-learning-app/
├── compose.yaml
├── pom.xml
└── src/
    ├── main/
    │   ├── java/com/example/learning/
    │   │   ├── domain/
    │   │   │   └── Course.java
    │   │   └── repository/
    │   │       └── CourseRepository.java
    │   └── resources/
    │       ├── application.yml
    │       └── neo4j/migrations/
    │           ├── V001__Create_constraints_and_indexes.cypher
    │           ├── V002__Seed_learning_graph.cypher
    │           └── V003__Add_course_level.cypher
    └── test/
        └── java/com/example/learning/
            └── DatabaseMigrationTest.java
```

The `src/main/resources/neo4j/migrations` directory is the default location scanned by Neo4j Migrations Spring Boot Starter for Cypher scripts. Migration filenames follow `V<version>__<description>.cypher`; a double underscore separates the version from the description. Versions are applied in order.

## 3. Preparing Dependencies

The application uses Spring Boot dependency management to manage Spring Data Neo4j and Neo4j Java Driver versions. Add the SDN starter and Neo4j Migrations Spring Boot Starter:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-neo4j</artifactId>
    </dependency>

    <dependency>
        <groupId>eu.michael-simons.neo4j</groupId>
        <artifactId>neo4j-migrations-spring-boot-starter</artifactId>
        <version>2.9.3</version>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>testcontainers-neo4j</artifactId>
        <version>2.0.5</version>
        <scope>test</scope>
    </dependency>

    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>testcontainers-junit-jupiter</artifactId>
        <version>2.0.5</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Neo4j Migrations is a Neo4j Labs migration tool that operates directly on top of the Neo4j Java Driver. Version 2.9.3 requires Java 17 or later and Neo4j Java Driver 5.2 or later. Check the compatibility matrix of the Spring Boot, SDN, Driver, and Neo4j versions your project uses; do not mix arbitrary versions when dependency management already supplies a compatible set.

Testcontainers 2.x moved the container class package to `org.testcontainers.neo4j` and uses artifacts prefixed with `testcontainers-`. If your project still uses Testcontainers 1.x, imports and dependencies may differ.

## 4. Setting Up Neo4j with Docker Compose

Create `compose.yaml` at the project root:

```yaml
services:
  neo4j:
    image: neo4j:5.26-community
    container_name: learning-neo4j
    environment:
      NEO4J_AUTH: neo4j/dev-password
    ports:
      - "7474:7474"
      - "7687:7687"
    volumes:
      - neo4j_data:/data
      - neo4j_logs:/logs
      - ./import:/var/lib/neo4j/import:ro

volumes:
  neo4j_data:
  neo4j_logs:
```

Start the database:

```bash
docker compose up -d
```

Neo4j Browser can be opened at `http://localhost:7474`; the Java application connects over Bolt at `bolt://localhost:7687`. The sample account is `neo4j` with password `dev-password`.

The `neo4j_data` volume preserves the database across container restarts. The `./import` directory is mounted read-only to demonstrate CSV loading later. The password in compose is for local development only; shared or production environments must retrieve secrets from a secret manager and never commit real passwords to source control.

If you want to recreate the database from scratch, run `docker compose down -v` only when you are sure this volume contains disposable development data. The `-v` option deletes the volume and the entire graph stored inside it.

## 5. Configuring Spring Boot and Neo4j Migrations

Create `src/main/resources/application.yml`:

```yaml
spring:
  neo4j:
    uri: ${NEO4J_URI:bolt://localhost:7687}
    authentication:
      username: ${NEO4J_USERNAME:neo4j}
      password: ${NEO4J_PASSWORD:dev-password}

org:
  neo4j:
    migrations:
      enabled: true
      validate-on-migrate: true
      locations-to-scan:
        - classpath:neo4j/migrations
```

Meaning of these properties:

- `spring.neo4j.uri` specifies the Bolt endpoint. When running the application inside the same Docker Compose network, use `bolt://neo4j:7687` instead of `localhost`.
- `spring.neo4j.authentication.*` holds the credentials used by the Neo4j Java Driver.
- `org.neo4j.migrations.enabled` enables automatic migration execution on Spring Boot startup.
- `org.neo4j.migrations.locations-to-scan` specifies where scripts live. This is also the starter's default location.
- `org.neo4j.migrations.validate-on-migrate` enables version and checksum validation for applied migrations.

Neo4j Migrations stores migration history in the database's graph metadata. The starter searches for scripts in `classpath:neo4j/migrations`; if the default folder does not exist, application startup can fail. Create at least one migration before enabling the starter.

## 6. Migration V001 — Creating Constraints and Indexes

Create `V001__Create_constraints_and_indexes.cypher`:

```cypher
CREATE CONSTRAINT learner_email_unique IF NOT EXISTS
FOR (l:Learner)
REQUIRE l.email IS UNIQUE;

CREATE CONSTRAINT course_code_unique IF NOT EXISTS
FOR (c:Course)
REQUIRE c.code IS UNIQUE;

CREATE CONSTRAINT topic_slug_unique IF NOT EXISTS
FOR (t:Topic)
REQUIRE t.slug IS UNIQUE;

CREATE RANGE INDEX course_title_idx IF NOT EXISTS
FOR (c:Course)
ON (c.title);
```

Three uniqueness constraints protect the business keys for the three node types. `MERGE` in later migrations can rely on these keys to match existing nodes and avoid duplicates when data is re-loaded.

`CREATE RANGE INDEX` creates an index for queries filtering or searching by `Course.title`. Uniqueness constraints are also backed by a range index in Neo4j; do not create a separate standalone index on a label/property pair that already has a uniqueness constraint, as it duplicates the constraint-owned index.

`IF NOT EXISTS` prevents the statement from failing if an equivalent constraint/index already exists. It does not fix violating data and does not make two conflicting constraints compatible. Index and constraint names must be unique within the database.

### Checking Data Before Adding Constraints to an Existing Graph

The capstone starts with an empty database, but if you apply V001 to an existing graph, check for duplicates and missing properties first.

Find learners missing an email:

```cypher
MATCH (l:Learner)
WHERE l.email IS NULL
RETURN l;
```

Find duplicate emails:

```cypher
MATCH (l:Learner)
WITH l.email AS email, count(*) AS total
WHERE email IS NOT NULL AND total > 1
RETURN email, total
ORDER BY total DESC;
```

Repeat similar checks for `Course.code` and `Topic.slug`. A uniqueness constraint does not require every node to possess the property; it only guarantees that existing values do not duplicate. If the domain requires a mandatory property, validate at the application layer or use property existence/key constraints when your Neo4j edition supports them.

Creating a constraint is an atomic operation, and Neo4j must scan existing data before the constraint becomes ready. On large graphs, budget deployment time and remediate any violating data before running the migration.

## 7. Migration V002 — Seeding Sample Nodes and Relationships

Create `V002__Seed_learning_graph.cypher`. The seed script uses `UNWIND` to turn a list of maps into rows and `MERGE` on business keys.

```cypher
UNWIND [
    {email: 'linh@example.test', displayName: 'Linh Nguyen'},
    {email: 'minh@example.test', displayName: 'Minh Tran'}
] AS row
MERGE (l:Learner {email: row.email})
ON CREATE SET
    l.displayName = row.displayName,
    l.active = true,
    l.createdAt = datetime('2026-01-10T00:00:00Z');

UNWIND [
    {code: 'SDN-101', title: 'Spring Data Neo4j Fundamentals'},
    {code: 'CYPHER-201', title: 'Cypher Query Design'}
] AS row
MERGE (c:Course {code: row.code})
ON CREATE SET
    c.title = row.title,
    c.createdAt = datetime('2026-01-11T00:00:00Z');

UNWIND [
    {slug: 'mapping', name: 'Entity and Graph Mapping'},
    {slug: 'query-design', name: 'Cypher Query Design'},
    {slug: 'transactions', name: 'Transactions'}
] AS row
MERGE (t:Topic {slug: row.slug})
ON CREATE SET t.name = row.name;

MATCH (c:Course {code: 'SDN-101'}), (t:Topic {slug: 'mapping'})
MERGE (c)-[r:COVERS]->(t)
ON CREATE SET r.position = 1;

MATCH (c:Course {code: 'SDN-101'}), (t:Topic {slug: 'transactions'})
MERGE (c)-[r:COVERS]->(t)
ON CREATE SET r.position = 2;

MATCH (c:Course {code: 'CYPHER-201'}), (t:Topic {slug: 'query-design'})
MERGE (c)-[r:COVERS]->(t)
ON CREATE SET r.position = 1;

MATCH (l:Learner {email: 'linh@example.test'}),
      (c:Course {code: 'SDN-101'})
MERGE (l)-[e:ENROLLED_IN]->(c)
ON CREATE SET
    e.enrollmentId = 'ENR-001',
    e.status = 'ACTIVE',
    e.enrolledAt = date('2026-01-15');

MATCH (l:Learner {email: 'minh@example.test'}),
      (c:Course {code: 'SDN-101'})
MERGE (l)-[e:ENROLLED_IN]->(c)
ON CREATE SET
    e.enrollmentId = 'ENR-002',
    e.status = 'ACTIVE',
    e.enrolledAt = date('2026-01-16');

MATCH (l:Learner {email: 'linh@example.test'}),
      (c:Course {code: 'CYPHER-201'})
MERGE (l)-[e:ENROLLED_IN]->(c)
ON CREATE SET
    e.enrollmentId = 'ENR-003',
    e.status = 'ACTIVE',
    e.enrolledAt = date('2026-01-17');
```

The ordering in the script is intentional:

1. Create learners, courses, and topics first.
2. Create `COVERS` after courses and topics exist.
3. Create `ENROLLED_IN` after learners and courses exist.

`MERGE` combined with uniqueness constraints protects nodes by business key. `ON CREATE SET` sets defaults only when the node or relationship is newly created; if a seed script is re-run manually, existing data is not arbitrarily overwritten. Even so, versioned migrations are managed by the migration tool and should not be re-run manually against a production database.

Each versioned Cypher file is applied once according to migration history. In Neo4j Migrations, statements within a script run by default inside a single transaction for that migration. Therefore V002—the entire seed script—either commits together or rolls back if any statement fails.

## 8. Migration V003 — Adding a Property and Backfilling Existing Data

Suppose the next version of the application needs to classify course difficulty levels. Add `V003__Add_course_level.cypher`:

```cypher
MATCH (c:Course)
WHERE c.level IS NULL
SET c.level = 'BEGINNER';

CREATE RANGE INDEX course_level_idx IF NOT EXISTS
FOR (c:Course)
ON (c.level);
```

This combines a data migration and a schema migration in the same version:

- `MATCH` finds all existing courses.
- `WHERE c.level IS NULL` backfills only nodes missing a level.
- `SET` assigns the default value.
- The new index supports queries filtering by level.

When adding a new property to a live graph, determine an appropriate backfill value for existing data. If the new value must be derived from other properties, run the transformation before the new application depends on it. If multiple steps or an extended rollout window are needed, consider an expand–migrate–contract strategy so old and new application versions can coexist during the transition.

Do not edit V001 or V002 after they have been applied. If you discover a missing constraint or need to change seed data, create a new migration version, such as `V004__...cypher`. Neo4j Migrations stores a checksum for each migration; altering an already applied file causes validation to fail.

## 9. Running Migrations and Verifying History

When Spring Boot starts, Neo4j Migrations Spring Boot Starter:

1. Opens a connection using the Neo4j Java Driver configured via `spring.neo4j.*`.
2. Discovers migration scripts in the classpath location.
3. Reads the history of applied versions and verifies checksums.
4. Applies pending migrations in order.
5. Records migration state so future startups know which versions have already completed.

Start the local application:

```bash
mvn spring-boot:run
```

Watch the startup logs to confirm V001, V002, and V003 were applied. If the application cannot find the migrations directory, check the file path under `src/main/resources/neo4j/migrations` and the `locations-to-scan` setting.

Neo4j Migrations provides common management operations:

| Operation | Purpose |
|---|---|
| `info` | Inspect database, applied migrations, and pending migrations |
| `migrate` / `apply` | Apply pending migrations |
| `validate` | Compare database history against local file versions, order, and checksums |
| `clean` | Remove migration metadata; destructive operation, do not use casually in production |

Locally, you can use the Neo4j Migrations CLI to inspect `info` or run `validate` independently of the application. In production, run validation in the deployment pipeline to catch modified or missing migration files before release.

## 10. Verifying Constraints, Indexes, and Graph After Migration

Open Neo4j Browser or use Cypher Shell against the `neo4j` database.

List constraints:

```cypher
SHOW CONSTRAINTS;
```

The output should include:

- `learner_email_unique`
- `course_code_unique`
- `topic_slug_unique`

List indexes:

```cypher
SHOW INDEXES;
```

Check `course_title_idx` and `course_level_idx`. New indexes may take time to populate; inspect `state` and `populationPercent` in the `SHOW INDEXES` output, and rely on an index for performance evaluation only once it is online.

Count nodes by label:

```cypher
MATCH (l:Learner)
RETURN count(l) AS learners;

MATCH (c:Course)
RETURN count(c) AS courses;

MATCH (t:Topic)
RETURN count(t) AS topics;
```

With the current seed data, the expected counts are 2 learners, 2 courses, and 3 topics.

Inspect enrollments and topics:

```cypher
MATCH (l:Learner)-[e:ENROLLED_IN]->(c:Course)
RETURN l.email AS learner,
       c.code AS course,
       e.enrollmentId AS enrollmentId,
       e.status AS status
ORDER BY learner, course;
```

```cypher
MATCH (c:Course)-[r:COVERS]->(t:Topic)
RETURN c.code AS course,
       r.position AS position,
       t.slug AS topic
ORDER BY course, position;
```

Verify courses were backfilled:

```cypher
MATCH (c:Course)
RETURN c.code, c.title, c.level
ORDER BY c.code;
```

Both courses should have `level = 'BEGINNER'` after V003.

## 11. Mapping Data with Spring Data Neo4j

Once the database has its schema and seed data, create the `Course` entity:

```java
package com.example.learning.domain;

import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Course")
public class Course {

    @Id
    private String code;

    private String title;
    private String level;

    protected Course() {
    }

    public String getCode() {
        return code;
    }

    public String getTitle() {
        return title;
    }

    public String getLevel() {
        return level;
    }
}
```

Here `code` is a business ID that already exists in the graph. Do not use `@GeneratedValue` because codes are assigned by the domain and seeded in the migration.

Repository:

```java
package com.example.learning.repository;

import org.springframework.data.neo4j.repository.Neo4jRepository;
import com.example.learning.domain.Course;

public interface CourseRepository extends Neo4jRepository<Course, String> {
}
```

The repository can immediately read data created by migrations:

```java
import org.springframework.stereotype.Service;
import com.example.learning.domain.Course;
import com.example.learning.repository.CourseRepository;

@Service
public class CourseCatalogService {

    private final CourseRepository courses;

    public CourseCatalogService(CourseRepository courses) {
        this.courses = courses;
    }

    public Course getCourse(String code) {
        return courses.findById(code).orElseThrow();
    }
}
```

Migrations manage the graph's structure and initial data; SDN mapping governs how Java reads and writes that graph. `@Node` does not create uniqueness constraints automatically, and `@Id` does not replace schema migrations. Both layers must agree on labels, property keys, and business keys.

## 12. Testing Migrations and Repositories with Testcontainers

Integration tests need a real Neo4j instance because they execute Cypher DDL, create constraints, run migrations, and verify SDN mapping. Testcontainers spins up a temporary database; `@DataNeo4jTest` configures SDN repositories and clients.

When using Neo4j Migrations Spring Boot Starter alongside `@DataNeo4jTest`, import the migration auto-configuration because the test slice does not enable all application auto-configurations:

```java
package com.example.learning;

import static org.assertj.core.api.Assertions.assertThat;

import ac.simons.neo4j.migrations.springframework.boot.autoconfigure.MigrationsAutoConfiguration;
import com.example.learning.domain.Course;
import com.example.learning.repository.CourseRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.autoconfigure.ImportAutoConfiguration;
import org.springframework.boot.test.autoconfigure.data.neo4j.DataNeo4jTest;
import org.springframework.data.neo4j.core.Neo4jClient;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.neo4j.Neo4jContainer;

@DataNeo4jTest
@Testcontainers
@ImportAutoConfiguration(MigrationsAutoConfiguration.class)
class DatabaseMigrationTest {

    private static final String PASSWORD = "test-password";

    @Container
    static final Neo4jContainer neo4j =
        new Neo4jContainer("neo4j:5.26-community")
            .withAdminPassword(PASSWORD);

    @DynamicPropertySource
    static void neo4jProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.neo4j.uri", neo4j::getBoltUrl);
        registry.add("spring.neo4j.authentication.username", () -> "neo4j");
        registry.add("spring.neo4j.authentication.password", neo4j::getAdminPassword);
    }

    @Autowired
    CourseRepository courses;

    @Autowired
    Neo4jClient neo4jClient;

    @Test
    void migrationsCreateConstraintsAndSeedCourses() {
        Course course = courses.findById("SDN-101").orElseThrow();

        assertThat(course.getTitle())
            .isEqualTo("Spring Data Neo4j Fundamentals");
        assertThat(course.getLevel()).isEqualTo("BEGINNER");

        Long constraintCount = neo4jClient.query("""
                SHOW CONSTRAINTS YIELD name
                WHERE name IN [
                    'learner_email_unique',
                    'course_code_unique',
                    'topic_slug_unique'
                ]
                RETURN count(*) AS total
                """)
            .fetchAs(Long.class)
            .mappedBy((typeSystem, record) -> record.get("total").asLong())
            .one()
            .orElseThrow();

        assertThat(constraintCount).isEqualTo(3L);
    }
}
```

When the Spring test context initializes, the Neo4j container starts and connection properties are registered dynamically. Migration auto-configuration applies V001–V003 before the test queries the repository. The test verifies all at once:

- V001 created all three uniqueness constraints.
- V002 seeded course nodes.
- V003 backfilled `level`.
- The SDN repository hydrates the entity from the graph.

If you use `@SpringBootTest` instead of `@DataNeo4jTest`, the migration starter is already part of application auto-configuration, so manual import is typically unnecessary. Choose a test slice when testing only the data layer; choose the full context when verifying the entire application.

## 13. Loading Large Datasets from CSV

Seeding with `UNWIND` works well for small, stable datasets that ship with the application version. For large datasets, you can use `LOAD CSV` from the import directory mounted into the container.

Example `import/learners.csv`:

```csv
email,displayName
hoa@example.test,Hoa Le
nam@example.test,Nam Pham
```

Import Cypher:

```cypher
LOAD CSV WITH HEADERS FROM 'file:///learners.csv' AS row
MERGE (l:Learner {email: row.email})
ON CREATE SET
    l.displayName = row.displayName,
    l.active = true;
```

If the dataset is very large, you can batch with `CALL { ... } IN TRANSACTIONS OF 500 ROWS`. However, that clause requires running inside an implicit transaction. Neo4j Migrations executes each migration file in a single explicit transaction by default, so do not put `CALL ... IN TRANSACTIONS` inside a default versioned script. Run bulk imports through a dedicated job or suitable ingestion tool with retry, checkpointing, and idempotency controls.

For CSV imports, still ensure you:

- Create uniqueness constraints before importing.
- Normalize emails, codes, and slugs before `MERGE`.
- Check for rows missing keys or having invalid data types.
- Record counts of rows read, created, updated, and rejected.
- Run reconciliation queries after import.

## 14. Production Migration Deployment Workflow

In local development, letting the starter run migrations automatically on startup is fast for hands-on iteration. In production with multiple replicas, make migrations a separate step in the deployment pipeline:

1. Build the application artifact containing reviewed migration scripts.
2. Back up the database per operational policy before migrations that perform significant data changes.
3. Run `validate` to verify history and checksums.
4. Run migrations via a deployment job or migration runner exactly once.
5. Verify constraints, index state, node/relationship counts, and backfilled data.
6. Deploy the application version compatible with the new schema.
7. Only after confirming no old replicas depend on the old schema, run a contract migration to remove obsolete structures.

When migrations run in a separate job, set `org.neo4j.migrations.enabled=false` in the application runtime so each replica does not attempt to run migrations at startup. The migration job needs a user with privileges to create constraints/indexes and write data; the application runtime user should only hold the graph read/write privileges needed by the business logic. Never use the Neo4j admin account as the default account for every application request.

When the application and migration job share Spring Boot config, migration job credentials can be provided via separate environment variables in the deploy step. Never bake schema-privileged credentials into images or repositories.

## 15. Rollback, Remediation, and Immutability Principles

Versioned migrations are an audit log of database changes. Once a migration has been applied:

- Do not edit old files for a "quick fix." The checksum will no longer match the stored history.
- Do not manually delete migration metadata nodes/relationships from the database via Cypher.
- Do not use `clean` in production to start over. It is destructive and not a standard rollback.
- If a migration fails, identify which step the database committed through, inspect history and logs, and then create a new forward migration to repair the state.
- For destructive changes, prepare a tested backup/restore or recovery plan before deployment.

Neo4j Migrations supports `validate` to detect missing versions, out-of-order scripts, or mismatched checksums. Use repair operations only once history and graph state are clearly understood; never use repair to conceal edits to a released migration.

## 16. Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| Spring Boot fails to start due to migration location | Missing `src/main/resources/neo4j/migrations` or misconfigured path | Create the folder and at least one validly named script; verify `locations-to-scan` |
| Migration is not detected | Wrong filename prefix, version, separator, or extension | Use the `V001__Description.cypher` format |
| Constraint creation fails | Existing graph has duplicates or missing properties for property-requiring constraints | Run preflight queries, clean data, then create the constraint |
| `IF NOT EXISTS` used yet constraint is not created | Conflicting constraint/index on the same schema or name | Read notifications and `SHOW CONSTRAINTS`/`SHOW INDEXES` before renaming |
| Migration validation reports checksum mismatch | Already-applied versioned file was modified | Restore the original file and create a new migration version for the change |
| Duplicate nodes created during import | Missing uniqueness constraint or `MERGE` not using a stable business key | Create constraints first and `MERGE` on normalized keys |
| Relationships not created | Start/end nodes do not exist so `MATCH` returns no rows | Verify seeding order and count nodes before creating relationships |
| Duplicate relationships | Using `CREATE` in seed script instead of `MERGE` on endpoints and type | Use `MERGE` for relationships; consider a business key if multiple edges per pair are valid |
| App connects but migration fails with permission error | Runtime user lacks `CREATE CONSTRAINT`, `CREATE INDEX`, or write privileges | Run migrations with a schema-privileged user; keep runtime user least-privilege |
| Test does not see seeded data | Test slice did not import migration auto-configuration | Add `@ImportAutoConfiguration(MigrationsAutoConfiguration.class)` |
| Test container fails to start | Docker daemon unavailable or nonexistent image tag | Check Docker runtime and pin a valid Neo4j image |
| Index is not used immediately | Index is still populating | Check `SHOW INDEXES` and wait for `ONLINE` state |
| Bulk import fails with `CALL IN TRANSACTIONS` | Running inside a migration's explicit transaction | Move bulk import to an implicit transaction/dedicated job |
| Every replica tries to run migrations at startup | Migration tied to app startup in multi-instance deployment | Run migrations in a pipeline job and disable auto-run in app runtime |

## 17. Extension Exercises

After the core capstone runs successfully, complete the following extensions:

1. Add an `Instructor` node with business key `employeeCode` and a corresponding uniqueness constraint.
2. Add a `TEACHES` relationship between instructor and course with an `assignedAt` property.
3. Create V004 to add sample relationships using `MERGE`.
4. Add a `publishedAt` property to courses and backfill sensible values in V005.
5. Write a repository method to find courses by `level` and verify index usage with `EXPLAIN`.
6. Write an integration test verifying V004 creates the right number of relationships and V005 backfilling does not overwrite existing values.
7. Create a migration that intentionally violates a uniqueness constraint in a test database to observe the failure and record the error code.

## 18. Acceptance Criteria

- [ ] Neo4j starts with Docker Compose and data persists across container restarts.
- [ ] Spring Boot connects using `spring.neo4j.*` properties.
- [ ] Migration files reside in `classpath:neo4j/migrations` with valid versioned names.
- [ ] V001 creates three uniqueness constraints and one course title search index.
- [ ] V002 creates all sample learners, courses, topics, and relationships.
- [ ] V003 backfills `Course.level` and creates the corresponding index.
- [ ] `SHOW CONSTRAINTS` and `SHOW INDEXES` show the expected results.
- [ ] `CourseRepository` reads `SDN-101` with accurate title and level.
- [ ] Integration tests run on Neo4j Testcontainers and verify both migrations and mapping.
- [ ] Applied migrations are untouched; new changes are added in new versions.
- [ ] Production plan includes validation, backups where needed, a migration job, and least-privilege access.

## 19. Self-Check Questions

1. Why do `@Node` and `@Id` not replace schema migrations?
2. Which naming convention does Neo4j Migrations use to recognize versioned Cypher files?
3. Why should uniqueness constraints be created before seeding nodes with `MERGE`?
4. Does a uniqueness constraint require the property to exist on every node?
5. Why does a uniqueness constraint typically already have a backing range index?
6. Why should you not edit a migration file after it has been applied to a shared database?
7. How does `ON CREATE SET` keep seed data from overwriting existing data?
8. Why do nodes need to be created before relationships?
9. How does Neo4j Migrations manage transactions per script by default?
10. Why is `CALL { ... } IN TRANSACTIONS` unsuitable inside a default migration script?
11. Why does `@DataNeo4jTest` need to import migration auto-configuration when using Neo4j Migrations Starter?
12. At what stage should production run migrations when the application has multiple replicas?

An SDN database is reproducible when the Neo4j environment, schema, constraints, and initial data are all explicitly managed. Run Neo4j in containers, use versioned Cypher migrations for constraints/indexes and graph seeding, add new migrations for subsequent changes, and verify via SDN repositories and Testcontainers. In production, keep migrations immutable, validate checksums, run migrations in a controlled step, and separate schema privileges from application runtime privileges.

## References

- [Spring Data Neo4j 8.2 — Getting Started](https://docs.spring.io/spring-data/neo4j/reference/getting-started.html)
- [Spring Boot — Working with Neo4j](https://docs.spring.io/spring-boot/reference/data/nosql.html)
- [Neo4j Migrations 2.9.3 — Concepts and naming conventions](https://michael-simons.github.io/neo4j-migrations/2.9.3/)
- [Neo4j Migrations 2.9.3 — Spring Boot Starter and configuration](https://michael-simons.github.io/neo4j-migrations/2.9.3/)
- [Neo4j Cypher Manual — Create constraints](https://neo4j.com/docs/cypher-manual/current/schema/constraints/create-constraints/)
- [Neo4j Operations Manual — Docker configuration](https://neo4j.com/docs/operations-manual/current/docker/configuration/)
- [Testcontainers for Java — Neo4j module](https://java.testcontainers.org/modules/databases/neo4j/)
