# Managing Versioned Cypher Migrations and Execution History

As a Spring Data Neo4j (SDN) application evolves, the graph structure and data often need to change across versions: adding constraints, creating indexes, renaming properties, normalizing data, or transforming relationships. If you only run Cypher statements manually, it is very difficult to know which environments have been updated, which statements have already been executed, and whether migration contents were modified after deployment.

Cypher migrations solve that problem by storing database changes as versioned scripts, managing them in source control, and executing them in a deterministic order. A migration tool also records the applied history in Neo4j, verifies script checksums, and detects environments with drifted versions.

In the Neo4j ecosystem, **Neo4j-Migrations** is a dedicated choice for this job. The tool uses the Neo4j Java Driver and supports Cypher scripts, a CLI, a Maven plugin, a Core API, and a Spring Boot starter. SDN continues to handle entity mapping and data access in the application; Neo4j-Migrations manages schema and data changes by version.

## 1. Why Are Versioned Migrations Needed?

Suppose an application manages `Person` and `Team`. The initial version stores a user's name in the `name` property. Later, the system needs to:

1. Ensure every person has a unique `code`.
2. Add `normalizedName` for case-insensitive search.
3. Create an index for the new property.
4. Record shared search configuration.

If executed manually, the local environment might already have the index while staging does not. One team member might run a script twice and create duplicate data; another might edit an old script so production no longer matches the source code.

Versioned migrations create an auditable history:

```text
Fresh database
    |
    v
V001 - Create constraint for Person.code
    |
    v
V002 - Add and normalize normalizedName
    |
    v
V003 - Create index for normalizedName
    |
    v
R010 - Synchronize search configuration
```

Each environment can be brought to the same state by applying the missing migrations. The tool stores information about already-executed migrations so that the next run only processes unapplied migrations or repeatable migrations that have changed.

## 2. Distinguishing Responsibilities of SDN and Neo4j-Migrations

SDN and the migration tool perform two related but distinct jobs:

| Component | Responsibility |
|---|---|
| `@Node`, `@Relationship`, entity mapping | Describes how Java objects map to nodes and relationships |
| `Neo4jRepository`, `Neo4jTemplate`, `Neo4jClient` | Reads and writes data while the application is running |
| Neo4j-Migrations | Manages schema and data changes by version, verifies execution history |
| Neo4j constraints and indexes | Enforces rules and speeds up queries at the database layer |

For example, changing an entity from:

```java
@Node("Person")
public class Person {
    @Id
    private String code;

    private String name;
}
```

to an entity that also has `normalizedName` does not automatically guarantee that the property already exists or has been backfilled for all existing nodes. A migration must perform the required data changes. After the migration is deployed, the new entity mapping can read and write that property.

Callbacks such as `BeforeBindCallback` also do not replace migrations. Callbacks run within the application's entity lifecycle; migrations run to transition the current database to a new schema/data state.

## 3. Migration Directory Structure

By default, Neo4j-Migrations looks for Cypher scripts in `classpath:neo4j/migrations` when using the Core API, Spring Boot starter, or Maven plugin.

In a Spring Boot application, you can organize it as follows:

```text
src/main/resources/
└── neo4j/
    └── migrations/
        ├── V001__Create_person_constraints.cypher
        ├── V002__Add_normalized_name.cypher
        ├── V003__Create_person_name_index.cypher
        └── R010__Maintain_search_configuration.cypher
```

Scripts are stored alongside the source code so that every change can be reviewed via Git. Do not store migration scripts solely on a personal machine or only run them directly in Neo4j Browser without committing them to source control.

## 4. Migration Naming Conventions

Neo4j-Migrations recognizes Cypher migrations according to the following convention:

```text
V1_2_3__Add_last_name_index.cypher
```

The file name consists of the following parts:

| Part | Meaning | Example |
|---|---|---|
| `V` | Versioned migration | `V` |
| `R` | Repeatable migration | `R` |
| Version | Version identifier; underscores can be used to separate segments | `001`, `1_2_3` |
| `__` | Separator between version and description | Two underscores |
| Description | Short description of the change | `Create_person_constraints` |
| `.cypher` | Script file extension | `.cypher` |

Valid examples:

```text
V001__Create_person_constraints.cypher
V002__Add_normalized_name.cypher
V010__Create_relationship_indexes.cypher
R010__Maintain_search_configuration.cypher
```

The `V` prefix is used for versioned changes that are applied only once in the migration sequence. The `R` prefix is used for changes that can be reapplied when their contents change, such as synchronizing configuration or structures designed to be idempotent.

Versions are sorted lexicographically by default in the current Neo4j-Migrations configuration. Therefore, you should use zero-padded numbers such as `V001`, `V002`, `V010`, `V100` instead of mixing `V1`, `V10`, `V2`; this naming style makes the order easier to read and avoids surprises during string comparison. Keep one consistent versioning convention across the project.

## 5. Versioned Migrations: Keep Applied Changes Immutable

A versioned migration is considered immutable once it has been executed successfully. Neo4j-Migrations computes a checksum of the script and records it along with the migration history. If the content of an already-applied `V` migration is modified, the next validate or migrate run can detect a checksum mismatch and report an error.

Example `V001__Create_person_constraints.cypher`:

```cypher
CREATE CONSTRAINT person_code_unique IF NOT EXISTS
FOR (p:Person)
REQUIRE p.code IS UNIQUE;
```

After this migration has been applied in the first environment, do not edit `V001` to add another constraint. Create a new file instead:

```text
V004__Create_person_email_constraint.cypher
```

```cypher
CREATE CONSTRAINT person_email_unique IF NOT EXISTS
FOR (p:Person)
REQUIRE p.email IS UNIQUE;
```

This rule keeps the history meaningful: `V001` always represents the exact original change, and `V002` represents the subsequent change. Someone newly checking out the repository can still rebuild the database using the exact same sequence of scripts.

`IF NOT EXISTS` makes DDL statements safer when an object already exists, but it does not replace version and checksum management. Nor does it mean that every change to an index/constraint definition will be updated automatically just because the name already exists.

## 6. Repeatable Migrations: Reapplied When the Checksum Changes

Repeatable migrations use the `R` prefix. The tool can re-run them when the script's checksum differs from the previous execution. Therefore, their contents must be designed to run multiple times without creating duplicate data or causing unintended changes.

Example `R010__Maintain_search_configuration.cypher`:

```cypher
MERGE (config:SearchConfiguration {key: 'person-search'})
SET config.fields = ['name', 'normalizedName'],
    config.minimumQueryLength = 2;
```

`MERGE` ensures there is only one configuration node for the chosen key; `SET` synchronizes the desired values. If `email` is added to the field list and the script is updated, the checksum changes and the repeatable migration can be re-executed to update the configuration.

Do not use repeatable migrations for non-idempotent cumulative operations, for example:

```cypher
MATCH (p:Person)
SET p.loginCount = p.loginCount + 1;
```

If the script above is run again, `loginCount` increases again. For a one-time data transformation that must run exactly once, use a versioned migration `V`.

| Requirement | Appropriate Migration Type |
|---|---|
| Add a new constraint | `V` |
| One-time property backfill | `V` |
| One-time relationship structure change | `V` |
| Synchronize configuration using idempotent `MERGE`/`SET` | `R` |
| Re-run a script whenever its contents change and the operation is designed safely | `R` |

## 7. Example Migration Sequence for Person

Suppose the system already has `Person` nodes with a `name` property. We need to normalize names for search.

### V001 — Create Constraint

`V001__Create_person_constraints.cypher`:

The DDL examples in this article use Neo4j 5+ syntax. If the application supports multiple server versions, you need to choose appropriate syntax or use preconditions and version-specific alternative migrations.

```cypher
CREATE CONSTRAINT person_code_unique IF NOT EXISTS
FOR (p:Person)
REQUIRE p.code IS UNIQUE;
```

Before applying the constraint, you need to verify that existing data already has `code` and no duplicate values. If the data is invalid, the migration may fail when creating the constraint.

### V002 — Add Property and Backfill Data

`V002__Add_normalized_name.cypher`:

```cypher
MATCH (p:Person)
WHERE p.name IS NOT NULL
SET p.normalizedName = toLower(trim(p.name));
```

This is a versioned one-time data transformation. After running, existing nodes have `normalizedName` computed from `name`.

For very large graphs, you should not default to backfilling all data in a single long-running transaction. Measure data volume, write time, and lock contention in a test environment. You can split the work into phased migrations or a backfill job with checkpoints, batch sizing, and safe resumption. If using `CALL { ... } IN TRANSACTIONS`, you must check the transaction mode and how the tool executes it because this syntax requires appropriate transaction semantics and cannot be arbitrarily nested inside an explicit transaction.

### V003 — Create Index

`V003__Create_person_name_index.cypher`:

```cypher
CREATE INDEX person_normalized_name IF NOT EXISTS
FOR (p:Person)
ON (p.normalizedName);
```

Indexes should be created after the property and data have been prepared according to plan. The application can switch search queries to `normalizedName` once the migration completes and the index is ready.

### R010 — Synchronize Search Configuration

`R010__Maintain_search_configuration.cypher`:

```cypher
MERGE (config:SearchConfiguration {key: 'person-search'})
SET config.fields = ['name', 'normalizedName'],
    config.minimumQueryLength = 2;
```

This example shows that `V` manages one-time historical changes, while `R` manages a configuration that can be resynchronized whenever its definition changes.

## 8. Migrations Can Change Both Schema and Graph Data

In Neo4j, migrations do not only create indexes or constraints. They can also change the graph structure and transform data.

For example, converting the `departmentName` property on `Person` into a relationship to a `Department` node:

```cypher
MATCH (p:Person)
WHERE p.departmentName IS NOT NULL
MERGE (d:Department {name: p.departmentName})
MERGE (p)-[:WORKS_IN]->(d);
```

This is an example of data transformation. Before running in production, clearly determine:

- Whether multiple `Person` nodes are allowed to share the same `Department`.
- Whether `Department.name` needs a unique constraint.
- Whether the data contains whitespace, casing differences, or aliases.
- Whether the old property should be retained during a transition period or deleted immediately.
- Whether older application versions still read `departmentName`.

Do not delete the old property immediately if running application instances still read it. A safe expand-and-contract process typically consists of:

1. Add the new structure while keeping the old structure.
2. Backfill data into the new structure.
3. Deploy the application reading/writing the new structure, optionally supporting both temporarily.
4. Verify the data and shift all traffic to the new structure.
5. In a later migration, remove the old property or relationship when no consumers use it anymore.

## 9. Migration History Is Stored as a Subgraph

Neo4j-Migrations stores execution history in the database as a subgraph. History nodes carry the `__Neo4jMigration` label and are connected to one another by `MIGRATED_TO` relationships, forming a chain of applied migrations.

```text
(:__Neo4jMigration { ... })
        -[:MIGRATED_TO {by: ...}]->
(:__Neo4jMigration { ... })
        -[:MIGRATED_TO {by: ...}]->
(:__Neo4jMigration { ... })
```

Migration metadata is stored along the history chain so the tool can compare it with scripts found locally. The `by` property on the relationship can record the installer via the `org.neo4j.migrations.installed-by` configuration.

Key points:

- History is managed by Neo4j-Migrations, not a SQL table.
- Do not manually edit, delete, or rewire `__Neo4jMigration` nodes using application Cypher.
- Do not delete `MIGRATED_TO` relationships to force the tool to re-run scripts.
- Use the `info`, `validate`, `repair`, `delete`, or `clean` commands for their intended purposes.

When managing multiple databases, history can be stored in a separate schema database. When using a separate schema database, migration nodes can additionally carry `migrationTarget` to distinguish the target database. The separate schema database feature requires Neo4j Enterprise according to the version conditions specified in the tool's documentation; the history database must exist and the user needs write permissions.

## 10. Checksums Help Detect Modified Migrations

A checksum is a digest computed from the migration's contents. Once a versioned migration has run, its checksum is recorded in the history. When the tool detects the same version with changed local contents, it can refuse to proceed because the history no longer matches the script.

Example:

```text
Database recorded:
V002__Add_normalized_name.cypher
checksum = A

Current source code:
V002__Add_normalized_name.cypher
checksum = B
```

If `A` differs from `B`, the change must be investigated. The file may have been edited accidentally, the source code checked out at the wrong commit, or an environment may have run migrations from a different artifact version.

Working rules:

1. Do not edit a `V` migration that has already been applied in any shared environment.
2. Create a new version to fix logic or add changes.
3. Do not delete old migration files from the repository just to tidy up the directory.
4. Review a checksum mismatch as a release error requiring investigation, rather than ignoring it automatically.

For repeatable migrations, a changed checksum is the signal to reapply them by design. This does not mean versioned migrations are allowed to be edited.

## 11. Execution Order and Out-of-Order Migrations

Neo4j-Migrations applies migrations in version order. By default, the tool does not allow adding a migration with an older version after the database has already run newer versions.

For example, the database has already run up to `V005`. Later, a feature branch is merged adding `V003`. During validate or migrate, the tool can report an invalid migration chain because an older version appeared after newer applied versions.

To avoid this situation:

- Reserve version ranges for branches or coordinate versions before merging.
- Place new versions after the latest released version.
- Validate the migration chain in CI before deployment.
- Do not enable `out-of-order` merely to bypass ordering errors.

Neo4j-Migrations has an option to allow out-of-order migrations, but it is disabled by default. Enable it only when you understand the impact of inserting migrations into the history chain and have a clear control process.

## 12. Transactions When Running a Cypher Migration

By default, statements within a Cypher migration are executed in a single transaction (`PER_MIGRATION`). If one operation fails, the entire migration can roll back within that transaction scope.

Example script with two statements:

```cypher
CREATE CONSTRAINT person_code_unique IF NOT EXISTS
FOR (p:Person)
REQUIRE p.code IS UNIQUE;

CREATE INDEX person_name_index IF NOT EXISTS
FOR (p:Person)
ON (p.name);
```

By default, the tool executes the whole script as a single transaction unit. In some DDL cases, such as creating a database or operations that cannot be combined with DML in the same transaction, you need to choose `PER_STATEMENT` so each statement has its own transaction scope.

| Transaction mode | Behavior |
|---|---|
| `PER_MIGRATION` | All statements in a script run in one transaction; default and usually safer for standard migrations |
| `PER_STATEMENT` | Each statement runs in its own transaction; suitable for certain DDL statements requiring separate transactions |

Catalog-based migrations have their own transaction mechanism due to how indexes/constraints are created through a dedicated API. Do not assume every migration type shares the same transaction semantics.

A script with multiple statements is split by `;` according to the tool's parser rules, typically a semicolon followed by a newline. Keep script formatting clean to avoid accidentally merging multiple statements into one.

## 13. Preconditions: assert and assume

Neo4j-Migrations supports preconditions in Cypher scripts via single-line comments. There are two kinds:

- `// assert ...`: mandatory condition. If not met, the migration stops with an error.
- `// assume ...`: soft condition. If not met, the script is skipped and not added to the migration chain.

Example asserting a minimum version:

```cypher
// assert that version is ge 5.0
CREATE CONSTRAINT person_code_unique IF NOT EXISTS
FOR (p:Person)
REQUIRE p.code IS UNIQUE;
```

Example restricting by Neo4j version:

```cypher
// assume that version is ge 5.0
CREATE INDEX person_name_index IF NOT EXISTS
FOR (p:Person)
ON (p.name);
```

Preconditions are useful when a migration is only appropriate for a specific version or edition. If the condition can change over time, you must design alternative scripts with the same version and mutually exclusive preconditions according to the tool's documentation; otherwise, an applied migration could be replaced by another script and cause a checksum mismatch.

## 14. Configuring Neo4j-Migrations in Spring Boot

Neo4j-Migrations provides a Spring Boot starter that uses the Neo4j Driver managed by Spring Boot. The starter automatically looks for migrations in `classpath:neo4j/migrations` and runs pending migrations on application startup, if migrations are enabled.

Maven dependency:

```xml
<dependency>
    <groupId>eu.michael-simons.neo4j</groupId>
    <artifactId>neo4j-migrations-spring-boot-starter</artifactId>
    <version>${neo4j-migrations.version}</version>
</dependency>
```

Choose a starter version compatible with the project's Spring Boot, Neo4j Java Driver, and Neo4j server versions. Do not blindly pick the latest version while ignoring the compatibility matrix.

Example `application.yml`:

```yaml
spring:
  neo4j:
    uri: ${NEO4J_URI:bolt://localhost:7687}
    authentication:
      username: ${NEO4J_USERNAME:neo4j}
      password: ${NEO4J_PASSWORD}

org:
  neo4j:
    migrations:
      enabled: true
      locations-to-scan:
        - classpath:neo4j/migrations
      validate-on-migrate: true
      installed-by: ${MIGRATION_ACTOR:application-deployment}
      transaction-mode: PER_MIGRATION
```

Important properties:

| Property | Meaning |
|---|---|
| `org.neo4j.migrations.enabled` | Enables/disables automatic migrations |
| `org.neo4j.migrations.locations-to-scan` | List of locations for Cypher/XML migrations |
| `org.neo4j.migrations.packages-to-scan` | Packages containing Java-based migrations |
| `org.neo4j.migrations.validate-on-migrate` | Validates history before applying migrations; enabled by default |
| `org.neo4j.migrations.installed-by` | Person or process recorded in the migration history |
| `org.neo4j.migrations.transaction-mode` | `PER_MIGRATION` or `PER_STATEMENT` |
| `org.neo4j.migrations.database` | Target database to migrate |
| `org.neo4j.migrations.schema-database` | Database storing migration history when using a separate configuration |
| `org.neo4j.migrations.out-of-order` | Allows or rejects out-of-order migrations |

If you want to run migrations from a different location, update `locations-to-scan`. If `enabled` is disabled, the starter will not automatically apply migrations on startup; the application can still manage migrations via the CLI or a separate pipeline.

## 15. Executing Migrations with the CLI

In addition to running at Spring Boot startup, Neo4j-Migrations provides a CLI to inspect and apply migrations independently. This approach is useful when you want to decouple database deployment from starting application instances.

Common commands:

| Command | Purpose |
|---|---|
| `info` | View local migrations, applied migrations, and pending migrations |
| `validate` | Check version, order, and checksums of the history |
| `migrate` or `apply` | Apply missing migrations |
| `repair` | Fix migration chain metadata in recovery scenarios |
| `delete` | Remove a migration entry from the managed history |
| `clean` | Remove metadata created by Neo4j-Migrations in the schema database |
| `run` | Run a script without recording it in the migration history |

Example verification workflow:

```bash
neo4j-migrations info
neo4j-migrations validate
neo4j-migrations migrate
neo4j-migrations info
```

The CLI can use `.migration.properties` to store connection options and migration locations instead of passing them repeatedly on the command line. Credentials should be fetched from secrets or the deployment environment; never put production passwords into Git or logs.

`info` compares local and remote by default, helping detect missing migrations, extra migrations, or checksum mismatches. You can select local or remote mode to inspect one side individually.

## 16. Validate, Repair, and Clean Have Different Purposes

### Validate

`validate` compares locally discovered migrations against the chain recorded in the database. The database is valid when migrations are applied at the right versions, in the right order, and with matching checksums. You should run validate in CI before allowing deployment.

### Repair

`repair` is a history recovery operation when the chain no longer matches local files, such as when a script was edited or a migration file was deleted. The tool can fix checksums in metadata, remove entries that no longer have corresponding scripts, or add placeholder entries according to repair rules.

**Repair does not execute migrations.** It only adjusts chain metadata to align recorded history with local migrations. Therefore, do not use repair as a command to re-run missing Cypher changes. Perform it only after understanding the exact schema/data state and having an appropriate backup.

### Clean

`clean` deletes metadata managed by Neo4j-Migrations in the schema database, including the migration chain and related management components. This is a destructive operation for migration history. Once metadata is deleted, the next run may treat migrations as unapplied and execute them again.

Do not use `clean` as a rollback or a quick fix for checksum errors in production. If history recovery is needed, consider `repair` or `delete` as appropriate after inspecting the database state.

## 17. No Automatic Rollback for Graph Changes

Versioned migrations record applied changes, but they do not automatically generate a corresponding undo script. A `DROP CONSTRAINT`, `DELETE`, or data transformation statement may be irreversible if a copy of the old data is not kept.

When a bug is discovered after deployment:

1. Identify which migrations ran in each environment via `info` and history.
2. Assess the affected data and recoverability.
3. If it can be fixed forward, create a new migration version to resolve it.
4. If restoring a previous state is required, use backup/restore or a tested data recovery plan.
5. Do not edit an already-run versioned file to turn it into a different migration.

For example, if `V002` normalized names incorrectly, create `V005__Fix_normalized_name.cypher` to recompute the data using the correct rule. Keep `V002` intact so new and old databases share the same migration history.

## 18. Managing Migrations for Databases with Existing Data

When introducing a migration tool to an active Neo4j database, do not assume the database is empty. If the tool has no migration history yet while nodes, indexes, or constraints already exist, reapplying all migrations could cause conflicts or perform unintended data transformations.

Onboarding process for an existing database:

1. Back up the database and determine the current schema/data state.
2. List existing constraints, indexes, and data rules.
3. Identify which migrations accurately describe the existing state and which ones actually need to run.
4. Test the onboarding process on a copy of the database.
5. Update migration history only through the procedure supported by the exact tool version's documentation; do not manually create or edit `__Neo4jMigration` nodes using Cypher.
6. Run `info` and `validate` to confirm the history matches local scripts.

Do not confuse `repair` with baselining. `repair` modifies chain metadata and does not automatically verify that every actual schema/data change was executed properly. Without a tested onboarding process, stop before running migrate on production.

## 19. Integrating Migrations into CI/CD

Migrations are part of the database release process. A pipeline can be organized as follows:

```text
Commit source code and Cypher scripts
              |
              v
       Review migration
              |
              v
       Build and test app
              |
              v
  Create test Neo4j database
              |
              v
       info + validate
              |
              v
        migrate/apply
              |
              v
    Integration tests with SDN
              |
              v
      Validate after migrate
              |
              v
      Deploy application
```

Some deployment principles:

- Run migrations in a deployment job with schema write privileges, rather than granting those privileges broadly to all application instances unnecessarily.
- Choose one place responsible for applying migrations: a CLI/Maven job or Spring Boot startup. Avoid configuring two independent processes running concurrently for the same release.
- Use `validate` to detect checksum mismatches and missing migrations before deploying.
- Test migrations against a database with representative data, not only an empty database.
- Monitor logs of applied versions and archive artifacts containing the exact migration scripts for the release.
- Have backups and recovery plans before migrations that delete or heavily transform data.

Neo4j-Migrations has a locking mechanism when managing the chain, but the pipeline should still have a clear, observable migration step to avoid competing deployment systems.

## 20. Inspecting Migration Status with Cypher

Neo4j-Migrations allows querying the history subgraph, though this chain is owned by the tool and should not be modified manually. You can use a read query to inspect the metadata nodes:

```cypher
MATCH (migration:__Neo4jMigration)
RETURN properties(migration) AS migration;
```

Specific property names and chain structure may depend on the tool version and whether a separate schema database is used. In day-to-day operations, prefer the `info` command because the tool already knows how to interpret the chain, versions, target database, and pending/applied status.

Do not write Cypher to directly update migration nodes to fix checksums or mark a script as executed. Doing so can break consistency among checksums, order, and chain metadata.

## 21. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Migration not found | Wrong directory or file name does not follow convention | Check `locations-to-scan` and `V...__...cypher` naming |
| Migration re-runs unexpectedly | History was deleted or `run` was used without recording metadata | Inspect history; use `migrate/apply` for managed migrations |
| Checksum mismatch | A `V` script was modified after being applied | Restore the old script or create a new migration; do not arbitrarily edit history |
| Older version appears after newer version | Migration was merged out-of-order | Reorganize the release process; do not enable out-of-order to hide errors |
| Constraint creation fails | Existing data has duplicates or incompatible nulls | Inspect and clean data before the migration |
| Repeatable migration creates duplicate data | `R` script is not idempotent | Use `MERGE`, `SET`, or redesign it to run safely multiple times |
| Script with DDL and DML fails in one transaction | Some DDL statements require a separate transaction | Consider `PER_STATEMENT` and test on the target Neo4j version |
| Spring Boot cannot find migrations | Resources are not in the default classpath | Place under `src/main/resources/neo4j/migrations` or configure location |
| `repair` finishes but schema is still wrong | Repair only modifies migration chain metadata | Run the actual migration or fix schema/data with a new version |
| `clean` causes migrations to re-run | Chain metadata was deleted | Use clean intentionally only in permitted environments |

## 22. Workflow for Deploying a New Migration

1. Identify the schema or data change required by the application.
2. Choose the next version and the appropriate `V` or `R` type.
3. Create the Cypher script following the naming convention in the migration directory.
4. Design statements safely for the actual data state; check uniqueness, nulls, and legacy relationships.
5. If it is a repeatable migration, ensure the script is idempotent.
6. Run the migration on a test database with representative data.
7. Run `info`, `validate`, and integration tests with SDN entities/repositories.
8. Review transaction impact, index build, backfill duration, and backward compatibility with older application versions.
9. Release the migration alongside the application artifact or via a controlled migration job.
10. Check history after deployment and monitor logs.

## 23. Self-Check

1. Why does SDN entity mapping not replace versioned migrations?
2. What parts make up the name `V001__Create_person_constraints.cypher`?
3. Why must a versioned migration not be modified after it has been applied?
4. How does a repeatable migration `R` differ from a versioned migration `V`?
5. Why must a repeatable script be idempotent?
6. What structure does Neo4j-Migrations use to store execution history in the database?
7. What problem does a checksum help detect?
8. What is the difference between `validate`, `repair`, and `clean`?
9. When should `PER_MIGRATION` be chosen and when is `PER_STATEMENT` needed?
10. Why should `repair` not be used as a way to re-execute migrations?
11. What precautions are needed when applying a migration tool to a database with existing data?
12. How can validate and migrate be integrated into CI/CD?

## References

- [Neo4j-Migrations — Documentation](https://michael-simons.github.io/neo4j-migrations/current/)
- [Neo4j-Migrations — Concepts and naming conventions](https://neo4j.com/labs/neo4j-migrations/2.0/concepts/)
- [Neo4j-Migrations — Usage: migrate, info, validate and repair](https://neo4j.com/labs/neo4j-migrations/2.1/usage/)
- [Neo4j-Migrations — Spring Boot Starter](https://github.com/michael-simons/neo4j-migrations)
- [Spring Data Neo4j — Reference Documentation](https://docs.spring.io/spring-data/neo4j/reference/)
