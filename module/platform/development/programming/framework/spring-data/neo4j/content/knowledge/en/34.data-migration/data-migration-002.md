# Choosing the Right Migration Tool Instead of Expecting SDN to Create the Schema Automatically

Spring Data Neo4j (SDN) maps Java entities to nodes, relationships, and properties in Neo4j. That responsibility is different from managing the database's schema and data lifecycle. When the application needs to create indexes, constraints, change graph structure, or transform legacy data, manage those changes with versioned and auditable migrations.

Neo4j is often described as a schema-optional database: you can create nodes and relationships without declaring a fixed set of tables/columns in advance. Even so, production still requires data rules, uniqueness constraints, indexes, property normalization, and a data transformation plan. Modern SDN does not automatically infer all of these requirements from entities and apply the schema to the database on its own. Choosing the right migration tool gives graph changes history, ordering, and consistent deployment across environments.

## 1. Distinguishing Mapping, Schema, and Data Migration

Three tasks are often confused:

| Task | Question to Answer | Example |
|---|---|---|
| Object mapping | How are Java objects read/written as a graph? | `@Node`, `@Relationship`, `@Property`, repository |
| Schema migration | Which indexes or constraints does the database need? | Unique constraint on `Person.personKey`, index on `Person.email` |
| Data migration | How should existing data be transformed? | Normalize emails, rename property `fullName` to `name`, change relationship types |

SDN focuses on mapping and data access. An entity having `@Id` does not mean Neo4j already has a uniqueness constraint on the corresponding property. Similarly, declaring a property in Java does not automatically create an index to optimize queries.

In modern SDN generations, Neo4j-OGM's automatic index manager mechanism has been removed. Legacy annotations such as `@Index`, `@CompositeIndex`, and `@Required` are no longer supported as a replacement mechanism for automatic schema creation. Therefore, manage the schema through intentional migrations. [Spring Data Neo4j reference – Automatic creation of constraints and indexes](https://docs.spring.io/spring-data/data-graph/docs/7.1.x/reference/html/).

## 2. Neo4j Is Schema-Optional, Yet Schema Management Is Still Needed

Neo4j does not require every property to be declared upfront like columns in a relational table. However, indexes and constraints help protect domain invariants and improve performance:

- Unique constraints prevent multiple nodes with the same label from sharing the same business key.
- Existence constraints or key constraints can enforce mandatory properties, depending on version and edition.
- Property type constraints help restrict data types when the model requires it.
- Indexes help the query planner find starting points more efficiently.
- Constraints on relationships help enforce rules related to relationship properties.

For example, the application looks up `Person` by `personKey` across many use cases. If `personKey` must be unique, express that rule with a constraint:

~~~cypher
CREATE CONSTRAINT person_person_key_unique IF NOT EXISTS
FOR (p:Person)
REQUIRE p.personKey IS UNIQUE;
~~~

If queries frequently filter by email but email is not unique, you can create an index:

~~~cypher
CREATE INDEX person_email_idx IF NOT EXISTS
FOR (p:Person)
ON (p.email);
~~~

`IF NOT EXISTS` makes the statement repeatable in certain situations, but it does not replace migration version management. Nor does it guarantee that an existing constraint already matches the intended definition; you still need to verify the schema after deployment.

Neo4j's documentation explains how to use indexes and constraints in an open schema at [Neo4j – Defining a schema](https://neo4j.com/docs/getting-started/cypher/schema/).

## 3. Why Each Application Instance Should Not Modify the Schema on Its Own

If multiple application versions run concurrently during a rolling deployment, each instance may start at a different time and expect a different schema. If each instance creates or validates the schema based on its own model, this can cause:

- Multiple processes attempting to apply the same change simultaneously.
- Older versions failing once the new schema has been applied.
- A destructive change being executed before all instances stop using the old structure.
- Difficulty determining which migration version the database has reached.
- No clear history showing who deployed a change or which changes succeeded.

Centralized migrations establish the order of changes and database state upfront. The application can focus on mapping and business logic, while schema/data migrations run in a controlled deployment step.

## 4. Migration Tool Options

No single tool fits every project. Choose based on how the development team writes Cypher, your existing CI/CD workflow, rollback requirements, and the complexity of graph transformations.

| Option | Best Fit When | Strengths | Considerations |
|---|---|---|---|
| Neo4j-Migrations | Java/Spring projects wanting Cypher-based migration management | Offers Core API, CLI, Maven plugin, and Spring Boot starter; stores migration history in the database | Must follow file naming conventions, checksums, and version compatibility |
| Liquibase Neo4j plugin | The organization already uses Liquibase for other databases | Changelogs, changesets, preconditions, and rollback; supports Cypher alongside other changelog formats | Must match the extension version with Liquibase core and check feature support per Neo4j version |
| Self-managed Cypher scripts | Prototypes or small, narrow-scope operational tasks | Minimal dependencies, easy to read and run directly | Team must manage ordering, history, checksums, execution locking, and error handling themselves |

### Neo4j-Migrations

Neo4j-Migrations is built specifically for Neo4j and centers around Cypher scripts. The tool provides ways to run migrations via a Java API, CLI, Maven plugin, and Spring Boot starter. The starter can reuse the Driver configured by Spring Boot and automatically scan migration scripts in the default location `classpath:neo4j/migrations`.

Example of a versioned migration:

~~~text
src/main/resources/
└── neo4j/
    └── migrations/
        ├── V001__Create_person_constraints.cypher
        └── V002__Normalize_person_email.cypher
~~~

Contents of `V001__Create_person_constraints.cypher`:

~~~cypher
CREATE CONSTRAINT person_person_key_unique IF NOT EXISTS
FOR (p:Person)
REQUIRE p.personKey IS UNIQUE;

CREATE INDEX person_email_idx IF NOT EXISTS
FOR (p:Person)
ON (p.email);
~~~

Contents of `V002__Normalize_person_email.cypher`:

~~~cypher
MATCH (p:Person)
WHERE p.email IS NOT NULL
  AND p.emailNormalized IS NULL
SET p.emailNormalized = toLower(trim(p.email));
~~~

Migration filenames use the `V` prefix for versioned migrations, a version segment, two underscores, and a description. Neo4j-Migrations also supports repeatable migrations with the `R` prefix; use this type only for scripts that are safe when reapplied.

Versioned migrations that have already run must be treated as immutable. Neo4j-Migrations records history and checksums; if an already-applied file is edited, the validate step can detect that the checksum no longer matches. Create a new migration to fix mistakes or add changes instead of rewriting deployed history.

See [Neo4j-Migrations – documentation and modules](https://neo4j.com/labs/neo4j-migrations/) and [Neo4j-Migrations – current manual](https://michael-simons.github.io/neo4j-migrations/current/).

### Liquibase Neo4j Plugin

If the organization has standardized on Liquibase, the Neo4j plugin lets you manage graph databases using changelogs and changesets. The plugin supports Cypher changes, changelog formats such as XML, YAML, JSON, and Cypher, along with preconditions and rollbacks depending on each change's capabilities.

Example changelog in Cypher format:

~~~cypher
-- liquibase formatted cypher

-- changeset platform:001-create-person-constraint
CREATE CONSTRAINT person_person_key_unique IF NOT EXISTS
FOR (p:Person)
REQUIRE p.personKey IS UNIQUE;

-- changeset platform:002-create-person-email-index
CREATE INDEX person_email_idx IF NOT EXISTS
FOR (p:Person)
ON (p.email);
~~~

For data-modifying operations, define a rollback if exact restoration is possible:

~~~xml
<changeSet id="003-normalize-email" author="platform">
    <neo4j:cypher>
        MATCH (p:Person)
        WHERE p.email IS NOT NULL
        SET p.emailNormalized = toLower(trim(p.email))
    </neo4j:cypher>
    <rollback>
        MATCH (p:Person)
        REMOVE p.emailNormalized
    </rollback>
</changeSet>
~~~

The XML example only illustrates changeset structure; you need to declare the extension namespace and schema location according to the project's Liquibase Neo4j configuration. The rollback above is only valid if the `emailNormalized` property has not been used for other data and no values were written by another process. For real-world data migrations, rollbacks must be designed around business semantics.

The plugin documentation currently publishes separate versions and requires verifying the pairing between `liquibase-neo4j` and the corresponding Liquibase core version. The extension currently supports Neo4j Community and Enterprise, requiring at least Neo4j 4.4 per current documentation. Do not pick a version solely based on the latest Liquibase core number; check the release notes and compatibility matrix. [Neo4j Plugin for Liquibase – documentation](https://neo4j.com/labs/liquibase/docs/).

### Self-Managed Cypher Scripts

For a prototype or a one-off operational task, you can store Cypher scripts in the repository and run them via a CLI tool or deployment pipeline. However, if using this approach for production, the team must implement on its own:

- Sequence numbering and migration naming conventions.
- A table or graph storing executed history.
- A locking mechanism preventing two pipelines from running the same migration.
- Checksums to detect modified scripts.
- Rules for retries, resuming after failures, and verifying outcomes.
- Handling rollbacks or compensating migrations.

Once these requirements begin to appear, using a dedicated migration tool is usually easier to control than building a custom mini-framework.

### What About Flyway?

Neo4j-Migrations was inspired by Flyway, but they are two different tools. Do not assume a Flyway configuration meant for SQL/JDBC can execute Cypher on Neo4j merely because the migration naming convention looks similar. If the organization wants to keep Flyway in its workflow, explicitly verify driver/extension support for Neo4j in the version in use. For Neo4j-native projects, Neo4j-Migrations or the Liquibase Neo4j plugin are options with dedicated integration documentation.

## 5. Choosing a Tool Based on Project Requirements

You can use the following questions to make a decision:

1. Does the team primarily write Cypher and want to run migrations from Spring Boot, CLI, or CI/CD? If yes, evaluate Neo4j-Migrations first.
2. Does the team already have a Liquibase workflow and need multi-format changelogs, preconditions, and per-changeset rollbacks? Evaluate the Liquibase Neo4j plugin.
3. Is the change just a small script in a test environment, or does it need to be managed across multiple production environments? For production, versioning and durable history are required.
4. Does the migration need Java code to call APIs, read files, or perform special transformations? Neo4j-Migrations supports Java-written migrations; Liquibase has custom change extensions with its own model.
5. Is the tool compatible with the Neo4j version, Java version, Spring Boot version, and deployment topology? Check all of these before adding the dependency.

Do not choose a tool simply because it is already used for relational databases. What matters is that the tool understands how to connect to Neo4j, execute Cypher, store history, and handle failures properly for the graph model.

## 6. Categorizing Migrations by Purpose

A clear process usually separates groups of changes:

| Migration Group | Example | Goal |
|---|---|---|
| Schema/index | Create unique constraints, indexes, property constraints | Protect invariants and improve queries |
| Data backfill | Populate a new property from legacy data | Prepare data for the new model |
| Graph refactoring | Change labels, relationship types, or relationship directions | Change how the domain is represented |
| Data cleanup | Handle duplicates, malformed values, or orphan nodes | Bring the graph back to a valid state |
| Destructive cleanup | Remove old properties, old labels, or unused relationships | Complete removal of old structures after the transition period |

Do not lump everything into one giant migration. Splitting steps makes pre/post conditions clear, simplifies error checks, and supports phased rollouts.

## 7. The Expand–Migrate–Contract Deployment Workflow

When changing the graph structure while multiple application versions may run concurrently, deploy with backward compatibility:

~~~mermaid
flowchart TD
    A[Old version running] --> B[Expand: add new property/constraint]
    B --> C[Deploy code reading both old and new structures]
    C --> D[Backfill legacy data]
    D --> E[Verify and switch code to the new structure]
    E --> F[Deploy version using only the new structure]
    F --> G[Contract: remove old property/index/relationship]
~~~

Example of renaming `fullName` to `name`:

1. Release an application version that can read `name` and fall back to `fullName`.
2. Add the `name` property to existing nodes via a backfill migration.
3. Switch all write paths to update `name`; during the transition period you can write both properties if compatibility with old instances is needed.
4. Verify no nodes still need to rely on reading `fullName`.
5. Deploy a version that no longer references `fullName`.
6. Run a migration removing the old property after all old instances have stopped running.

Do not remove the old property in the same deployment as the new code if old instances may still read or write that property.

## 8. Validating Data Before Creating Constraints

A migration that creates a unique constraint can fail if existing data already violates the rule. Before creating a constraint for `Person.personKey`, check for duplicates:

~~~cypher
MATCH (p:Person)
WHERE p.personKey IS NOT NULL
WITH p.personKey AS personKey, count(*) AS total
WHERE total > 1
RETURN personKey, total
ORDER BY total DESC;
~~~

Check for missing properties:

~~~cypher
MATCH (p:Person)
WHERE p.personKey IS NULL
RETURN count(p) AS missingPersonKey;
~~~

If duplicates or missing values exist, decide how to merge, reassign keys, or remove invalid data before creating the constraint. Do not automatically delete duplicate nodes just to make the migration pass; determine how relationships and associated data must be merged.

Only after the data meets the requirements should you run the constraint creation statement. This approach turns the migration into an explainable and verifiable change.

## 9. Backfilling Large Volumes of Data

For small graphs, a single `MATCH ... SET` statement may suffice. For large graphs, backfilling in one long-running transaction can hold resources for too long, increase transaction memory, and impact active workloads.

Consider:

- Running backfills in batches with a limit on nodes per batch.
- Storing checkpoints or conditions to track which batches have completed.
- Designing idempotent statements so they can be re-run without corrupting data.
- Monitoring processed node counts, remaining node counts, and time per batch.
- Separating backfills from constraint creation if data does not yet satisfy the condition.
- Running within a maintenance window if the change significantly impacts production queries.

Example of a conditional backfill:

~~~cypher
MATCH (p:Person)
WHERE p.email IS NOT NULL
  AND p.emailNormalized IS NULL
SET p.emailNormalized = toLower(trim(p.email));
~~~

The condition `p.emailNormalized IS NULL` lets subsequent runs skip already-updated nodes. For very large datasets, implement pagination/batching or a checkpointed Java migration according to your chosen tool; do not assume a default script will automatically split transactions.

## 10. Migrations Must Have History and Immutability

A production migration should have:

- A unique version and a clear description.
- Reviewed contents stored in version control.
- Applied history recorded in the database or migration system.
- A checksum or mechanism to detect modified contents.
- Post-run verification evidence.

Once a migration has run in a shared environment, do not edit the old file to "fix it." Create the next migration to correct the database state. Modifying an already-applied file can cause checksum mismatches or leave different environments with incomparable histories.

With Neo4j-Migrations, versioned migrations are recorded in the migration chain with checksums; the tool provides a validate command to detect missing, out-of-order, or modified applied migrations. [Neo4j-Migrations – concepts, naming conventions and validation](https://michael-simons.github.io/neo4j-migrations/current/).

## 11. Rollback, Forward Fix, and Backup

Rollback is not always straightforward in a graph database. A migration that creates an index can have a corresponding drop operation; however, a migration that merges two nodes or deletes an old property can destroy information that cannot be reconstructed.

Distinguish between:

- **Technical rollback:** reversing a change when the original data still exists and the inverse operation is deterministic.
- **Forward fix:** creating a new migration to repair the current state when rollback is unsafe or impossible.
- **Restore backup:** restoring the database to a point before the migration when the incident has wide impact and a downtime/recovery plan is in place.

Before destructive changes, take an appropriate backup and test the restore procedure. Do not treat `IF EXISTS`, `IF NOT EXISTS`, or a rollback script as proof that a migration cannot cause data loss.

The Liquibase Neo4j plugin supports change rollbacks and custom rollbacks, though reversibility still depends on the change contents. For lossy graph transformations, preserve necessary data or choose a forward fix instead of writing a speculative rollback. [Liquibase Neo4j – Cypher and rollback changes](https://neo4j.com/labs/liquibase/docs/reference-features/).

## 12. Where Should Migrations Run in CI/CD?

A deployment pipeline can be divided into steps:

1. Check migration naming, version, and checksums in the pull request.
2. Run migrations on the database used for integration tests.
3. Verify indexes, constraints, and data invariants after the migration.
4. Back up or confirm backups before production deployment if the change carries risk.
5. Run migrations via a coordinated deployment step using a database account with the necessary privileges.
6. Wait for the migration to finish and verify status.
7. Deploy the application version compatible with the new schema.
8. Monitor query errors and database health after deployment.

With multiple application replicas, avoid letting multiple instances independently run an uncoordinated migration. Use a single migration job or release step if your deployment process allows. If you choose to have the Spring Boot starter run migrations automatically at startup, understand its behavior when multiple instances start simultaneously and verify the tool's coordination mechanism.

Do not run production migrations from a developer laptop with manual credentials without logs, review, and deployment history.

## 13. Post-Migration Verification

A migration finishing without errors is not enough to prove the graph is in the desired state. Verify both schema and data.

Check constraints:

~~~cypher
SHOW CONSTRAINTS;
~~~

Check indexes:

~~~cypher
SHOW INDEXES;
~~~

Check the count of nodes not yet backfilled:

~~~cypher
MATCH (p:Person)
WHERE p.email IS NOT NULL
  AND p.emailNormalized IS NULL
RETURN count(p) AS notNormalized;
~~~

Check duplicates after normalization:

~~~cypher
MATCH (p:Person)
WHERE p.emailNormalized IS NOT NULL
WITH p.emailNormalized AS email, count(*) AS total
WHERE total > 1
RETURN email, total;
~~~

Beyond these queries, check migration history, critical application queries, and execution times. For new indexes, verify that the index status is ready before relying on it in production workloads.

## 14. Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Expecting `@Node` entities to auto-create indexes or constraints | Database lacks the expected schema rules | Manage schema with Cypher migrations |
| Using Neo4j-OGM's legacy `@Index` annotation in modern SDN | The annotation is no longer SDN's schema management mechanism | Use a migration tool and Cypher |
| Creating a unique constraint before cleaning duplicates | Migration fails because data violates the constraint | Inspect and clean data first |
| Editing a migration that already ran in another environment | Checksums or histories across environments no longer match | Create a new migration to fix it |
| Using standalone scripts without history | Cannot tell which migrations an environment has run | Use a migration tool or maintain a ledger/checksum yourself |
| Letting every replica run migrations on startup | Risk of concurrent runs and deployment race conditions | Coordinate migrations as a single release step |
| Running a massive backfill in a single transaction | Holds resources too long and impacts workloads | Batch, checkpoint, and monitor progress |
| Deleting old properties immediately when deploying new code | Old instances may still need those properties | Use expand–migrate–contract |
| Writing a rollback assuming deleted data can be restored | Data loss or incorrect rollback | Back up, retain source data, or use a forward fix |
| Skipping post-migration verification | Schema/data may still fail requirements despite command completion | Verify history, schema, invariants, and actual queries |

## 15. Process for Selecting and Applying a Migration Tool

1. Determine whether the change is a schema migration, data migration, or graph refactoring.
2. Choose Neo4j-Migrations for Cypher-first workflows with Java/Spring Boot/CLI integration; choose Liquibase Neo4j if you need to preserve an organization-wide changelog workflow.
3. Verify compatibility across Neo4j, Java, Spring Boot, the migration tool, and the deployed edition.
4. Write migrations with clear versions, descriptions, and safe re-run conditions.
5. Check existing data before creating constraints or removing old structures.
6. Run on a test database with production-like data and verify the results.
7. Integrate migrations into CI/CD as a coordinated deployment step.
8. Deploy code using expand–migrate–contract if multi-version compatibility is needed.
9. Verify migration history, indexes, constraints, data, and critical queries.
10. Prepare backups, rollback, or forward-fix plans before applying destructive changes.

## 16. Self-Check

1. Why does SDN entity mapping not mean the database already has the corresponding indexes or constraints?
2. Does `schema-optional` in Neo4j mean no schema management is needed in production?
3. What kind of projects is Neo4j-Migrations suitable for, and how does it store migration history?
4. When should you consider the Liquibase Neo4j plugin instead of adopting a new migration tool?
5. Why should the contents of an already-applied versioned migration not be edited?
6. What checks are needed before creating a unique constraint?
7. What problems does expand–migrate–contract help avoid during rolling deployments?
8. Why should large data backfills use batching and checkpoints?
9. When is rollback unsuitable and when is a forward fix needed instead?
10. After a migration finishes, what should be verified besides the exit code?

SDN handles mapping and graph access; the migration tool handles schema and data change history. Choose Neo4j-Migrations or Liquibase Neo4j based on your team's workflow, store versioned migrations in source control, validate data before applying constraints, and verify results after deployment. This approach keeps the database evolving in a controlled manner as Java models, Cypher queries, and business requirements change over time.

References:

- [Spring Data Neo4j – Automatic creation of constraints and indexes](https://docs.spring.io/spring-data/data-graph/docs/7.1.x/reference/html/)
- [Neo4j – Defining a schema](https://neo4j.com/docs/getting-started/cypher/schema/)
- [Neo4j-Migrations – current manual](https://michael-simons.github.io/neo4j-migrations/current/)
- [Neo4j Plugin for Liquibase](https://neo4j.com/labs/liquibase/docs/)
