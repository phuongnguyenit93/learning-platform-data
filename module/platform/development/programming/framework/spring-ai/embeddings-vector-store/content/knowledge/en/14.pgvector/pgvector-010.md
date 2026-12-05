# Managing Schema Changes and Separating Migrations from Application Startup

PGvector stores embeddings in PostgreSQL, so the Spring AI application depends on the schema, extensions, vector column type, and indexes being properly created. In development environments, `PgVectorStore` can automatically initialize the schema when the application starts. In shared or production environments, database structural changes should be managed as a versioned migration workflow that is reviewed and deployed in a controlled manner.

Spring AI requires explicitly enabling PGvector schema initialization; `initialize-schema` defaults to `false`. This lets development teams manage DDL using Flyway, Liquibase, or their organization's migration tooling, and have the application simply connect to and use the pre-existing table. Separating migrations from startup keeps DDL privileges out of the runtime account and prevents multiple instances from concurrently attempting schema changes on startup.

## 1. PGvector schema components to manage

A standard Spring AI PGvector setup requires PostgreSQL to have these extensions:

- `vector`: provides the vector data type and distance operations.
- `hstore`: extension required by Spring AI PGvector in standard schema setups.
- `uuid-ossp`: provides the default UUID generation function for document keys in the sample schema.

The default vector table typically contains these columns:

| Column | Type | Role |
|---|---|---|
| `id` | `uuid` | Document identifier, primary key |
| `content` | `text` | `Document` content |
| `metadata` | `json` | Metadata used for filtering and traceability |
| `embedding` | `vector(n)` | Embedding vector with dimensionality `n` |

Beyond the table, manage indexes for nearest-neighbor queries. HNSW and IVFFlat are two common options; index selection depends on data scale, latency targets, recall requirements, and database resources.

Sample schema using 1,536 dimensions and cosine distance:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS hstore;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

CREATE SCHEMA IF NOT EXISTS ai;

CREATE TABLE ai.vector_store (
    id uuid DEFAULT uuid_generate_v4() PRIMARY KEY,
    content text,
    metadata json,
    embedding vector(1536)
);

CREATE INDEX vector_store_embedding_hnsw_idx
    ON ai.vector_store
    USING hnsw (embedding vector_cosine_ops);
```

`1536` must match the active embedding model's dimensionality. This DDL illustrates a brand-new table; if the database already contains a table created by Spring AI, inspect the live schema and bring the database under migration management via a baseline or appropriate transition migration rather than blindly re-running initialization DDL.

## 2. Why separate schema migrations from the runtime application?

In Spring AI, `initialize-schema` lets `PgVectorStore` create required extensions, tables, and indexes. This is convenient for local development or an isolated sandbox. In production, letting every application instance initialize schemas can cause several problems:

- The application account must hold DDL or extension-installation privileges, exceeding what is needed to read/write documents.
- Multiple instances may start concurrently and race to inspect or modify database structures.
- Table or index changes become coupled to the application deployment lifecycle, making independent review, approval, and rollback difficult.
- Dimension or index changes can take significant time, lock resources, or require data backfills—unsuitable to run unexpectedly during startup.
- If the schema is not ready yet, instances may start inconsistently or fail depending on timing.

Separating migrations into a dedicated deployment step establishes clear boundaries of responsibility:

| Component | Responsibility | Typical database privileges |
|---|---|---|
| DBA or migration job | Install extensions, create schemas/tables/indexes, and apply structural upgrades | Required DDL privileges; extension-installation privilege if permitted |
| Spring AI application | Add, search, and delete documents per business logic | DML privileges on the vector table; no extension/schema creation privileges |
| Testing pipeline | Validate migrations against test databases | Equivalent to migration job privileges in test environments |

Migrations must complete before the application version needing the new schema receives traffic. When running multiple instances, coordinate migrations once in the pipeline or a dedicated migration job rather than racing inside every instance.

## 3. Disabling schema initialization in Spring AI

With Spring Boot auto-configuration, explicitly set `initialize-schema: false` in `application.yml`:

```yaml
spring:
  datasource:
    url: ${DB_URL}
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}
  ai:
    vectorstore:
      pgvector:
        schema-name: ai
        table-name: vector_store
        dimensions: 1536
        distance-type: COSINE_DISTANCE
        index-type: HNSW
        initialize-schema: false
        remove-existing-vector-store-table: false
        schema-validation: true
```

Key properties:

- `schema-name` and `table-name` must point to the migration-managed schema/table.
- `dimensions` must be compatible with the embedding model and the table's vector type.
- `distance-type` must match the created index/operator class, e.g., cosine distance with `vector_cosine_ops`.
- `index-type` must match the index strategy expected by the application.
- `initialize-schema: false` prevents PgVectorStore from attempting schema initialization on startup.
- `remove-existing-vector-store-table: false` keeps existing tables safe; never enable table deletion in production configs.
- `schema-validation: true` instructs Spring AI to validate configured schema/table names and verify that those objects exist.

In manual Java configuration, likewise keep `initializeSchema(false)`:

```java
@Bean
VectorStore vectorStore(
        JdbcTemplate jdbcTemplate,
        EmbeddingModel embeddingModel) {
    return PgVectorStore.builder(jdbcTemplate, embeddingModel)
        .schemaName("ai")
        .vectorTableName("vector_store")
        .dimensions(1536)
        .distanceType(PgVectorStore.PgDistanceType.COSINE_DISTANCE)
        .indexType(PgVectorStore.PgIndexType.HNSW)
        .initializeSchema(false)
        .build();
}
```

Enum names and builder APIs must match your Spring AI version. When using auto-configuration, do not define this bean a second time.

`initialize-schema` defaults to `false` in current Spring AI lines. Even so, declare it explicitly in production configs so operators immediately see the application does not own DDL steps.

## 4. Managing migrations with Flyway

Flyway tracks applied migrations in the `flyway_schema_history` table. Each versioned migration has a version number and description, such as `V1__create_pgvector_schema.sql`. Flyway executes only migrations not yet recorded in history, in version order.

A common directory layout:

```text
src/main/resources/
└── db/
    └── migration/
        ├── V1__install_pgvector_extensions.sql
        ├── V2__create_vector_store_table.sql
        └── V3__create_vector_store_hnsw_index.sql
```

Splitting migrations by responsibility clarifies which step requires extension privileges, which creates tables, and which builds indexes. In organizations where DBAs manage extensions, the extension migration can run beforehand via a privileged account, while schema/table migrations follow the standard release workflow.

Example `V1__install_pgvector_extensions.sql` migration:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS hstore;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
```

Example `V2__create_vector_store_table.sql` migration:

```sql
CREATE SCHEMA IF NOT EXISTS ai;

CREATE TABLE ai.vector_store (
    id uuid DEFAULT uuid_generate_v4() PRIMARY KEY,
    content text,
    metadata json,
    embedding vector(1536)
);
```

Example `V3__create_vector_store_hnsw_index.sql` migration:

```sql
CREATE INDEX vector_store_embedding_hnsw_idx
    ON ai.vector_store
    USING hnsw (embedding vector_cosine_ops);
```

Table names and structures must align with `PgVectorStore` properties. When using a schema other than `public`, ensure migrations create the table in that schema and the application configures the exact same name.

### Flyway dependencies

If the pipeline runs Flyway via Maven or Spring Boot, dependencies must align with the project's managed Spring Boot and Flyway versions. From Flyway 10 onward, PostgreSQL database support lives in a dedicated module:

```xml
<dependencies>
    <dependency>
        <groupId>org.flywaydb</groupId>
        <artifactId>flyway-core</artifactId>
    </dependency>
    <dependency>
        <groupId>org.flywaydb</groupId>
        <artifactId>flyway-database-postgresql</artifactId>
    </dependency>
</dependencies>
```

If migrations run solely via the Flyway CLI or a standalone job, the runtime application does not necessarily need to bundle Flyway dependencies. Ensure the migration pipeline and application reference the same version-controlled migration artifacts or directory.

## 5. Running migrations as a separate step in the deployment pipeline

You can structure the pipeline in sequence:

```mermaid
flowchart TD
    A["Build application artifact"] --> B["Test migration on test database"]
    B --> C["Review and approve schema changes"]
    C --> D["Migration job runs Flyway migrate"]
    D --> E["Verify schema, table, and index"]
    E --> F["Deploy application with initialize-schema=false"]
    F --> G["Health check and retrieval smoke test"]
```

The migration job uses credentials with appropriate DDL privileges. The runtime application uses separate credentials holding only data manipulation privileges. If the migration fails, the pipeline halts before deploying an application version dependent on the new schema.

Two common deployment patterns exist:

1. **Dedicated migration job:** uses the Flyway CLI, a migration container, or a CI/CD pipeline job. This cleanly separates DDL from service startup.
2. **Flyway running on application startup:** suits small systems or tightly controlled environments, though migrations still live inside startup. When strict separation is required, run migrations from the pipeline/job and prevent individual instances from running Flyway automatically.

If the application includes Flyway on the classpath while an external pipeline owns migrations, disable auto-migration in the runtime profile:

```yaml
spring:
  flyway:
    enabled: false
```

This property is only needed when Flyway auto-configuration is present in the application. With a standalone migration job, the job must verify exit codes, migration history, and database state before permitting deployment to proceed.

## 6. Separating migration privileges from runtime privileges

The migration account may need permission to create schemas, tables, indexes, and install extensions. The runtime account typically only needs database connection, schema usage, and read/write access on the vector table.

Example granting DML privileges to the application role:

```sql
GRANT CONNECT ON DATABASE knowledge TO rag_app;
GRANT USAGE ON SCHEMA ai TO rag_app;
GRANT SELECT, INSERT, UPDATE, DELETE
    ON TABLE ai.vector_store TO rag_app;
```

The `rag_app` role should not own the schema/table, nor receive `CREATE` on the schema or extension-admin privileges. Create roles and manage credentials per PostgreSQL identity policies; never embed passwords directly in committed migrations.

If future migrations add tables or sequences, grant corresponding privileges via migrations or administrator-configured default privileges. Avoid granting `ALL PRIVILEGES` across the entire database merely so the application can write vectors.

PostgreSQL extensions may require higher privileges than a standard migration user holds. `CREATE EXTENSION` should only run under a DBA-approved role; if the pipeline cannot be granted that privilege, have a DBA install extensions first and keep remaining migrations focused on schemas, tables, and indexes.

## 7. Verifying the schema after migration

Once migrations finish, confirm that extensions, schema, vector column, and indexes match application configuration.

Check extensions:

```sql
SELECT extname, extversion
FROM pg_extension
WHERE extname IN ('vector', 'hstore', 'uuid-ossp')
ORDER BY extname;
```

Check table columns:

```sql
SELECT column_name, data_type, udt_name
FROM information_schema.columns
WHERE table_schema = 'ai'
  AND table_name = 'vector_store'
ORDER BY ordinal_position;
```

Check indexes:

```sql
SELECT indexname, indexdef
FROM pg_indexes
WHERE schemaname = 'ai'
  AND tablename = 'vector_store';
```

Check stored vector dimensions:

```sql
SELECT vector_dims(embedding) AS dimensions, count(*) AS rows
FROM ai.vector_store
GROUP BY vector_dims(embedding);
```

This last check runs only when the table contains data and vectors have compatible types. If empty/null vectors or unbackfilled rows exist, add appropriate filter predicates.

After DDL checks, run an application smoke test using runtime credentials: create a test document, add it to the vector store, query for it, and delete that test document. This confirms DML permissions, the embedding model, and schema/table configuration all work together.

## 8. Changing schemas using versioned migration principles

Once a schema is deployed, never edit a versioned migration that has already executed in shared environments. New changes require a new sequential migration version, for example:

```text
V1__create_vector_store_table.sql
V2__create_vector_store_hnsw_index.sql
V3__add_source_version_metadata.sql
V4__prepare_new_embedding_table.sql
```

Flyway records a checksum for each migration. Editing an already-applied migration causes checksum mismatches and fails pipeline validation. The proper remedy is writing a new migration to transition the schema from the old state to the new state; never tamper with applied history merely to silence checksum errors.

Keep each migration small in scope, clearly named, and tested on databases holding representative data. Changes impacting large volumes of data need pre/post verification steps and a recovery plan.

## 9. Changing dimensions or embedding models

Embedding dimensionality is bound to the `vector(n)` column type at table creation. Spring AI can infer dimensions from `EmbeddingModel` if unspecified; however, changing dimensions requires recreating the vector table or transitioning to a new compatible structure.

You cannot merely change `spring.ai.vectorstore.pgvector.dimensions` and continue querying old vectors as if they shared the same embedding space. When the model or dimensions change:

1. Identify the new model, dimensions, and distance metric.
2. Create a new table or collection/schema with the properly sized vector column.
3. Retain source documents and metadata required to regenerate embeddings.
4. Run a batch job to generate new embeddings and populate the new table.
5. Evaluate recall, ranking, filters, and latency on the backfilled data.
6. Switch application reads to the new table after verifying results.
7. Retain the old table through the rollback window; drop it only after reconciliation completes and the retention period expires.

Never mix vectors from two different models in the same index merely because they share the same dimensionality. Embedding spaces differ even when dimension counts match.

Example migration preparing a new table:

```sql
CREATE TABLE ai.vector_store_v2 (
    id uuid PRIMARY KEY,
    content text,
    metadata json,
    embedding vector(3072)
);
```

The application can configure a new `PgVectorStore` pointing to `table-name: vector_store_v2` during backfill. Cut over traffic only after data and indexes are ready. The old table continues serving the prior application version during the transition.

## 10. Changing indexes without unnecessary disruption

HNSW and IVFFlat have distinct operational profiles. Switching index types or parameters can require building a new index, consuming CPU, memory, and I/O. On large tables, plan timing, resources, and query impact carefully.

PostgreSQL supports `CREATE INDEX CONCURRENTLY` to minimize write blocking during index builds. This statement cannot run inside a transaction block; when using Flyway, configure the migration not to execute in a transaction according to your Flyway version's mechanism. Never place it in a standard transactional migration assuming PostgreSQL will accept it.

Example creating a new HNSW index with a distinct name:

```sql
CREATE INDEX CONCURRENTLY vector_store_embedding_hnsw_v2_idx
    ON ai.vector_store
    USING hnsw (embedding vector_cosine_ops);
```

Drop the old index in a separate migration only after confirming the new index is valid and query plans use it. Check `pg_index.indisvalid` or `pg_indexes` after running; a failed concurrent index build can leave behind an invalid index that must be cleaned up before retrying.

If the table is still small or the environment permits pausing writes during a maintenance window, standard index creation may be simpler. Base the choice on data size and actual SLAs.

## 11. Expand-contract for safe deployments

For incompatible changes, use an expand-contract strategy so old and new application versions can coexist during transition.

**Expand:** add the new table/column/index without removing the old structure. Deploy applications capable of writing compatibly or dual-writing during backfill.

**Migrate:** backfill data and embeddings in batches, reconciling record counts, errors, and retrieval quality. Maintain progress logs to resume cleanly after failures.

**Switch:** route reads to the new structure via configuration or feature flags. Monitor error rates, latency, recall, and result differences.

**Contract:** once the rollback window closes and no older version reads the old table, drop the old structure in a dedicated migration.

```mermaid
flowchart LR
    A["Old schema actively serving"] --> B["Expand: create new schema/index"]
    B --> C["Backfill and reconcile"]
    C --> D["Switch: read from new structure"]
    D --> E["Monitor and retain rollback window"]
    E --> F["Contract: remove old structure"]
```

Never combine creating a new table, migrating all data, and dropping the old table in a single deployment. When a large data migration fails, you must be able to resume or roll back without losing source documents.

## 12. Rollback and recovery

Not every DDL change can be safely rolled back once the application has written data into the new schema. Flyway supports versioned migrations and offers undo scripts in certain editions/setups, yet production workflows generally favor forward-fixing migrations (roll-forward) via a new corrective migration.

Before major changes:

- Take a database backup or snapshot aligned with RPO/RTO.
- Test restoring backups in an isolated environment rather than merely checking that backup files exist.
- Record current schema, extension, and embedding model versions.
- Retain old tables/indexes during transition when storage permits.
- Define clear stop conditions, traffic rollback steps, and data reconciliation procedures.

If a migration fails mid-way, inspect `flyway_schema_history`, transaction state, and live database objects before repairing. Never delete migration history or blindly run `repair` to mask an inconsistent schema.

## 13. Testing migrations in CI/CD

Test migrations on a PostgreSQL instance running the same pgvector version as production. You can use Testcontainers with a pgvector image to:

1. Initialize an empty database.
2. Run all migrations from V1 through the current version.
3. Verify extensions, schema, table, columns, and indexes.
4. Initialize `PgVectorStore` with `initialize-schema=false`.
5. Write documents and run test searches via `VectorStore`.
6. Restore a database from an older version containing data, then run upgrade migrations.
7. Verify migration user and runtime user permissions separately.

Do not test only from an empty database. Many bugs surface only when upgrading a populated schema—such as an old column with different dimensions, differently named indexes, extensions installed in another schema, or metadata columns with differing types.

Automated checks to include:

| Check | What to verify |
|---|---|
| Clean migration | Empty database upgrades cleanly to latest schema |
| Upgrade migration | Older database preserves required data |
| Schema validation | Configured `schema-name`, `table-name`, and columns match |
| Vector dimensions | Vector column and model share the same dimensionality |
| Index validity | Index exists, is valid, and uses the right operator class |
| Runtime privileges | App can read/write but cannot create or drop schemas/tables |
| Rollback/restore | Recovery works following documented procedures |

## 14. Common issues

| Symptom | Common cause | Resolution |
|---|---|---|
| App starts up but cannot find table | Migrations did not run or schema/table config is wrong | Check migration pipeline and `schema-name`/`table-name` |
| `CREATE EXTENSION` gets permission denied | Migration user lacks extension privilege | Have DBA install extensions or grant approved privileges |
| `initialize-schema=false` yet app still tries creating table | Another bean/configuration enables schema init | Check active profiles and PgVectorStore builder configs |
| Dimension mismatch error on insert/search | Model, dimensions property, and vector column disagree | Align model and schema; backfill to a properly sized table |
| Flyway reports checksum mismatch | Already-applied migration was edited | Restore original migration content and add a new versioned migration |
| Index build takes too long or impacts queries | Large table, resource-heavy build, or write locks | Plan a maintenance window or build the index concurrently |
| App cannot write after separating roles | Runtime role lacks DML or schema USAGE privileges | Grant least-privilege access on the exact schema/table |
| Schema validation fails | Wrong schema/table name or object does not exist yet | Run migrations first, verify names, and keep schema validation enabled |

## 15. Recommended deployment workflow

1. Lock in schema/table, dimensions, metadata column, and index type based on the embedding model and query requirements.
2. Author versioned migrations for extensions, schema, table, and index; review DDL before rollout.
3. Run migrations in a dedicated job with DDL credentials; handle DBA-level extensions via governance processes.
4. Verify schema, vector column, indexes, and permissions after migration.
5. Configure Spring AI with `initialize-schema=false`, `remove-existing-vector-store-table=false`, and `schema-validation=true` at runtime.
6. Grant the runtime application only the privileges needed to read/write the vector table.
7. Deploy the application after migrations succeed, then run health checks and retrieval smoke tests.
8. When changing dimensions or embedding models, create new structures, backfill, and shift traffic via expand-contract.
9. Remove old structures only after reconciliation finishes and the rollback window expires.

Managing PGvector schemas through versioned migrations keeps database changes reviewable, testable, and deployable independently of the application lifecycle. Combining `initialize-schema=false`, least-privilege runtime access, and expand-contract rollouts lets Spring AI services boot against a pre-built schema while DDL evolves under strict control.

## References

- [Spring AI 2.1.0 – PGvector Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html)
- [Spring AI 2.1.0 – Vector Store Schema Initialization](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Flyway – Versioned Migrations](https://documentation.red-gate.com/flyway/flyway-concepts/migrations/versioned-migrations)
- [Flyway – PostgreSQL Database Support](https://documentation.red-gate.com/flyway/reference/database-driver-reference/postgresql-database)
- [PostgreSQL – CREATE INDEX](https://www.postgresql.org/docs/current/sql-createindex.html)
- [pgvector – Indexing and Querying](https://github.com/pgvector/pgvector)
