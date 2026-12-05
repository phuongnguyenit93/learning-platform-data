# Preparing PostgreSQL and Required Extensions for Integration

To use PGvector as an embedding store in Spring AI, PostgreSQL must have the pgvector extension installed on the server and enabled in the exact database that the application connects to. In addition to the vector extension, the Spring AI PGvector integration guide requires the hstore and uuid-ossp extensions. After preparing the extensions, the application needs the appropriate schema, access permissions, vector dimensionality matching EmbeddingModel, and JDBC connection configuration.

The preparation process has two distinct layers: installing the extension files onto the PostgreSQL server, and then running CREATE EXTENSION inside each target database. Merely installing a package or running a Docker image with pgvector does not automatically enable the extension in a database. Distinguishing between these two layers helps prevent “extension is not available” or “type vector does not exist” errors on application startup.

## 1. Where does PGvector fit in the architecture?

PGvector is a PostgreSQL extension that adds the vector data type, distance metrics, and indexes supporting vector search. Spring AI provides PgVectorStore to coordinate EmbeddingModel with PostgreSQL, storing content, metadata, and vectors, and then performing similarity search.

~~~mermaid
flowchart TD
    A[Spring AI Application] --> B[PgVectorStore]
    B --> C[EmbeddingModel]
    C --> D[Vector embedding]
    B --> E[JDBC / PostgreSQL]
    E --> F[Database with extensions enabled]
    F --> G[pgvector: vector type and operators]
    F --> H[hstore and uuid-ossp]
    F --> I[Schema and vector_store table]
    I --> J[Vector column and index]
~~~

Each component has a distinct role:

| Component | Role |
|---|---|
| PostgreSQL server | Provides the database engine, connections, transactions, permissions, and storage |
| pgvector | Adds the vector type, distance operators, and vector indexes |
| hstore | Adds PostgreSQL's key-value data type; part of the extensions Spring AI requires for PGvector |
| uuid-ossp | Provides UUID generation functions, such as uuid_generate_v4() |
| PgVectorStore | Spring AI adapter interacting with the vector table and EmbeddingModel |
| EmbeddingModel | Converts content into vectors of a specific dimensionality |

PGvector is not a standalone database server. It runs inside PostgreSQL and uses PostgreSQL's administration, backup, transaction, authorization, and connection mechanisms.

## 2. Two mandatory steps to use extensions

### 2.1. Install the extension on the PostgreSQL server

PostgreSQL requires the extension's control, SQL, and shared library binary files in the installation directory corresponding to the server version. This step is typically done via an OS package, a Docker image with the extension pre-installed, or building/installing from source.

Installing the package does not automatically enable the extension for all databases. It only gives the PostgreSQL server the capability to create the extension inside a database.

### 2.2. Enable the extension in the target database

Connect to the exact database the application will use, then run:

~~~sql
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS hstore;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
~~~

Extensions are enabled per database. If a PostgreSQL server hosts multiple databases, creating an extension in database A does not automatically make those types and functions available in database B.

For example, if the application connects to the knowledge database, you must run these commands inside knowledge. Do not just check the default postgres database and assume the application database is ready.

## 3. Verifying PostgreSQL and extensions before integration

### 3.1. Check the version and connected database

After connecting via psql or a SQL admin tool, run:

~~~sql
SELECT
    current_database() AS database_name,
    current_user AS database_user,
    version() AS server_version;
~~~

This query confirms that the application or DBA is operating on the right database and user. Cross-check the PostgreSQL version against the supported pgvector/package version.

### 3.2. Check available extensions on the server

~~~sql
SELECT
    name,
    default_version,
    installed_version
FROM pg_available_extensions
WHERE name IN ('vector', 'hstore', 'uuid-ossp')
ORDER BY name;
~~~

pg_available_extensions shows whether an extension can be installed in the current database and the default version provided by the server. If there is no vector row, the pgvector package is usually not installed properly for the running PostgreSQL instance, or the image/server does not contain the extension.

### 3.3. Check extensions enabled in the current database

~~~sql
SELECT
    extname,
    extversion
FROM pg_extension
WHERE extname IN ('vector', 'hstore', 'uuid-ossp')
ORDER BY extname;
~~~

The output should contain all three extensions required by the integration. If an extension appears in pg_available_extensions but not in pg_extension, the extension is available on the server but has not yet been created in the current database.

### 3.4. Check basic data types and functions

After enabling the extensions, you can run a quick check:

~~~sql
SELECT '[1,2,3]'::vector AS sample_vector;
SELECT 'department => platform'::hstore AS sample_metadata;
SELECT uuid_generate_v4() AS generated_id;
~~~

If these queries succeed, PostgreSQL recognizes the vector type, hstore, and the UUID function in the current database. This is a baseline check; you still need to verify the schema, permissions, and application connection configuration.

## 4. Choosing how to provision PostgreSQL with pgvector

There are three common approaches:

1. Using a Docker image bundled with PostgreSQL and pgvector for local, CI, or development environments.
2. Installing the pgvector package matching the PostgreSQL version on a self-managed server.
3. Using a managed PostgreSQL service that supports pgvector and allows enabling extensions.

### 4.1. Running locally with Docker Compose

The following example uses an image packaged with PostgreSQL 18 and pgvector 0.8.7. Choose a tag matching the PostgreSQL version and base OS of your actual environment; avoid using a floating latest tag.

~~~yaml
services:
  postgres:
    image: pgvector/pgvector:0.8.7-pg18-bookworm
    container_name: spring-ai-pgvector
    environment:
      POSTGRES_DB: knowledge
      POSTGRES_USER: app_admin
      POSTGRES_PASSWORD: change-me-local
    ports:
      - "5432:5432"
    volumes:
      - pgvector_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app_admin -d knowledge"]
      interval: 10s
      timeout: 5s
      retries: 5

volumes:
  pgvector_data:
~~~

Start the container:

~~~bash
docker compose up -d
~~~

Connect to the knowledge database:

~~~bash
docker exec -it spring-ai-pgvector psql -U app_admin -d knowledge
~~~

Then enable the extensions inside the database:

~~~sql
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS hstore;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
~~~

The pgvector_data volume persists PostgreSQL data across container recreations. Deleting the volume deletes the database data inside it; do not delete volumes as a routine restart step.

The image above is for local illustration. Production requires pinning image versions, managing secrets outside the compose file, and configuring backups, storage, TLS, network policies, and PostgreSQL monitoring.

### 4.2. Installing on Linux

On Debian/Ubuntu using the corresponding PostgreSQL repository, pgvector can be installed via the package built for your PostgreSQL major version. For example, with PostgreSQL 18:

~~~bash
sudo apt install postgresql-18-pgvector
~~~

The package name must match the PostgreSQL server major version. Do not install a package built for PostgreSQL 17 and expect PostgreSQL 18 to load that library automatically. If the package is not in your current repository, configure the appropriate repository according to the distributor's instructions or build the extension from source.

When building from source on Linux/macOS, install the build tools and corresponding PostgreSQL development headers:

~~~bash
git clone --branch v0.8.7 https://github.com/pgvector/pgvector.git
cd pgvector
make
make install
~~~

make install may require administrative privileges because it writes into PostgreSQL's extension directory. If the machine has multiple PostgreSQL instances, specify the pg_config for the right version before building to avoid installing the extension into a different server.

After installing the package or building from source, restart PostgreSQL if required by the installation process, connect to the target database, and run CREATE EXTENSION.

### 4.3. Using managed PostgreSQL

With managed services, users typically do not have filesystem access or permission to install server libraries. Check the provider's documentation:

- Does the service support the vector/pgvector extension?
- Which extension version is provided?
- Does vector need to be added to an extension allowlist?
- Which database role has permission to run CREATE EXTENSION?
- Are there limits on HNSW, IVFFlat, dimensions, or index size?
- Are hstore and uuid-ossp supported?
- Do backup/restore and replication preserve extension metadata properly?

If the provider requires enabling extensions via a portal or admin role, complete that step before configuring Spring AI. You cannot install pgvector merely by adding a Maven dependency if the database server does not provide the extension.

## 5. Required permissions for creating extensions and schemas

Creating extensions, tables, and indexes are DDL operations. The application's database user does not necessarily need permission to perform all of these operations.

Permissions to review:

| Operation | Permission/scope to check |
|---|---|
| Connect to database | CONNECT on the database |
| CREATE EXTENSION | Appropriate database privilege and extension/provider policy; some extensions require superuser or an admin role |
| Create schema | CREATE on the database |
| Create table in schema | CREATE on the schema |
| Read/write vector table | SELECT, INSERT, UPDATE, DELETE as needed |
| Create index | Table ownership or appropriate DDL privileges |
| Run migrations | Migration role with required DDL privileges |

Do not grant superuser to the runtime application just so it can create extensions itself. A safer deployment model:

1. A DBA or higher-privileged migration role installs packages and creates extensions.
2. The migration role creates schemas, tables, and indexes and grants necessary permissions.
3. The runtime role receives only connection and data manipulation privileges needed by the application.
4. The application runs with the runtime role during normal operation.

Example granting data permissions after the DBA has created the schema and table:

~~~sql
GRANT CONNECT ON DATABASE knowledge TO spring_ai_app;
GRANT USAGE ON SCHEMA public TO spring_ai_app;
GRANT SELECT, INSERT, UPDATE, DELETE
ON TABLE public.vector_store
TO spring_ai_app;
~~~

If the table uses sequences or other objects, grant the corresponding privileges as well. Exact permissions depend on the schema and ID generation strategy. The example above does not grant CREATE EXTENSION or DDL privileges to the runtime role.

## 6. Preparing the schema and vector dimensions

### 6.1. The vector type needs the right dimensionality

pgvector provides the vector type with an explicit dimension count:

~~~sql
CREATE TABLE vector_items (
    id bigserial PRIMARY KEY,
    embedding vector(3)
);
~~~

In the example, the vector has exactly three elements. In a Spring AI application, actual dimensions must match the EmbeddingModel output and PgVectorStore configuration. Do not pick 1536 simply because it is a common example in documentation.

Before creating the table, determine:

- The embedding model and model version.
- The vector dimensionality returned by the model.
- Whether a dimensions option is used to reduce or change dimensionality.
- Which vector(n) the current table was created with.
- Which vector type and metric the index is created for.

If you change the embedding model or dimensions, old and new vectors may not share the same representation space. Design an appropriate re-embedding and migration process; do not simply edit a property and keep writing into a column with the old dimensions.

### 6.2. Default Spring AI illustrative table

Spring AI documentation describes a default vector_store table structure with fields for identifier, content, metadata, and embedding. Abbreviated example:

~~~sql
CREATE TABLE IF NOT EXISTS vector_store (
    id uuid DEFAULT uuid_generate_v4() PRIMARY KEY,
    content text,
    metadata json,
    embedding vector(1536)
);
~~~

1536 is only an illustrative dimension count. Replace it with the actual dimensions of the embedding model in use. When self-managing the schema, verify the DDL against your Spring AI version and PgVectorStore schema, table, and column name configuration. Do not arbitrarily rename columns or change column types without configuring the adapter accordingly.

### 6.3. Creating a vector index

Example creating an HNSW index for cosine distance:

~~~sql
CREATE INDEX IF NOT EXISTS vector_store_embedding_hnsw
ON vector_store
USING hnsw (embedding vector_cosine_ops);
~~~

The operator class must match the distance type used by the application. If configuring Euclidean or inner product, the operator class will be different. HNSW and IVFFlat are approximate nearest neighbor options; if no index is created yet, PostgreSQL can still perform exact search, though cost may grow when vector counts become large.

You do not need to decide the optimal index during the extension installation step. First verify that the extension, schema, and dimensions work properly; then benchmark indexes against real data and workloads.

## 7. Configuring Spring AI PgVectorStore

### 7.1. Adding dependencies

With Spring AI 2.1.x using Spring Boot starters, the vector store dependency is:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-pgvector</artifactId>
</dependency>
~~~

The application also needs a starter providing an EmbeddingModel, for example:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-openai</artifactId>
</dependency>
~~~

Spring AI dependencies should be managed by a compatible BOM version. Do not mix starters from different releases. If configuring manually instead of using Spring Boot starters, include the JDBC, PostgreSQL driver, and PgVectorStore artifacts matching that release.

### 7.2. Configuring datasource and PgVectorStore

Example application.yml:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/knowledge
    username: spring_ai_app
    password: ${DB_PASSWORD}
  ai:
    vectorstore:
      pgvector:
        initialize-schema: false
        dimensions: 1536
        index-type: HNSW
        distance-type: COSINE_DISTANCE
        max-document-batch-size: 1000
~~~

Explanation:

| Property | Purpose |
|---|---|
| datasource.url | JDBC URL pointing to the database with extensions enabled |
| datasource.username/password | Connection credentials; password should come from a secret manager or environment variable |
| initialize-schema | Allows PgVectorStore to automatically initialize extensions/schema when enabled |
| dimensions | Embedding dimensionality; must match the model and vector column |
| index-type | Vector index type, such as HNSW or IVFFlat |
| distance-type | Metric used for searching, such as COSINE_DISTANCE |
| max-document-batch-size | Limits the number of documents processed in one adapter batch |

These values are illustrative for Spring AI 2.1.x. Verify the configuration properties of your exact release before deployment. If the model does not have 1536 dimensions, change dimensions or let the adapter determine it via the mechanism supported by your release.

### 7.3. Schema initialization is opt-in

In current Spring AI releases, vector store schema initialization is not enabled by default. For PGvector, it can be enabled via the initialize-schema property or the initializeSchema(true) builder option. When enabled, PgVectorStore may attempt to create the required extensions, the vector_store table, and the index if they do not exist.

Local configuration example:

~~~yaml
spring:
  ai:
    vectorstore:
      pgvector:
        initialize-schema: true
~~~

Enable this only when the database role has sufficient privileges and the environment permits the application to execute DDL. In production, it is generally better to manage extensions and schemas via controlled migrations, keeping initialize-schema set to false for the runtime application. This avoids granting broad DDL permissions to the application account and ensures schema changes are reviewed and versioned.

Do not enable remove-existing-vector-store-table in environments with real data unless you clearly understand the impact; this property can drop the existing vector table on application startup.

## 8. Verifying connectivity from the application

After configuring the datasource, extensions, schema, and embedding model, you can inject VectorStore and add a test document:

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class PgVectorSmokeTest {

    private final VectorStore vectorStore;

    public PgVectorSmokeTest(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> verify() {
        Document document = new Document(
                "PGvector is ready for semantic search.",
                Map.of("source", "smoke-test", "status", "ACTIVE")
        );

        vectorStore.add(List.of(document));

        return vectorStore.similaritySearch(
                SearchRequest.builder()
                        .query("Check vector search")
                        .topK(3)
                        .build()
        );
    }
}
~~~

This smoke test exercises the path from the Spring bean, datasource, and EmbeddingModel through write and search operations. Run it in a test database or local environment; do not leave test data mixed into a production corpus. If run repeatedly, use a deterministic test ID and clean up test data afterward.

## 9. Migrations and extension lifecycle management

### 9.1. Including extensions in migrations

If using Flyway or Liquibase, create a migration that enables extensions before the migration that creates tables:

~~~sql
-- V001__enable_pgvector_extensions.sql
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS hstore;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
~~~

Table and index creation migrations should run after the extensions already exist. In many organizations, DBAs run the extension migration with a higher-privileged role; application migrations then run with a role authorized to create tables and indexes within the schema.

Migration order should be controlled:

1. Verify the server has a compatible extension package.
2. Enable extensions in the target database.
3. Create the schema and table with the proper dimensions.
4. Create the index matching the chosen metric.
5. Grant permissions to the runtime role.
6. Start the application and run a smoke test.

### 9.2. Checking and upgrading the extension version

Check the version currently installed in the database:

~~~sql
SELECT extname, extversion
FROM pg_extension
WHERE extname = 'vector';
~~~

After installing a new pgvector version on the server, you may need to update the extension in each database:

~~~sql
ALTER EXTENSION vector UPDATE;
~~~

Only run the upgrade command after reviewing release notes, PostgreSQL compatibility, backups, and a maintenance plan. Upgrading the server package and upgrading the extension inside a database are two separate steps. Simply updating a Docker image does not automatically run ALTER EXTENSION on every existing database.

## 10. Common errors when preparing PostgreSQL and PGvector

| Error | Common cause | How to check or resolve |
|---|---|---|
| extension vector is not available | Server lacks the pgvector package or wrong PostgreSQL major version installed | Check pg_available_extensions and packages on the server |
| type vector does not exist | CREATE EXTENSION vector has not been run in the current database | Check pg_extension and enable the extension in the right database |
| permission denied to create extension | Role lacks privileges or provider requires admin action | Ask a DBA/provider to enable the extension using an appropriate role |
| function uuid_generate_v4 does not exist | uuid-ossp is not enabled in the database | CREATE EXTENSION "uuid-ossp" |
| type hstore does not exist | hstore is not enabled | CREATE EXTENSION hstore |
| vector dimensions do not match | EmbeddingModel output differs from vector(n) in the table | Check model dimensions, PgVectorStore configuration, and schema |
| relation vector_store does not exist | Schema/table not created or app points to wrong schema/database | Check current_database(), search_path, and migrations |
| unsuitable index operator class | Distance type and operator class do not match | Recreate the index with the operator class matching the metric |
| application cannot connect | Wrong JDBC URL, credentials, TLS, or network policy | Check datasource and test psql connectivity from the same network |
| schema initialization fails | initialize-schema is enabled but runtime role lacks DDL privileges | Create schema via migrations or grant appropriate least privileges |
| Docker restart loses data | No persistent volume attached or volume was deleted | Use a volume and backup/restore procedures |

When troubleshooting, check in order: connection to the right database, extension availability on the server, extension enabled in the database, DDL/DML privileges, schema/table, vector dimensions, and adapter configuration.

## 11. Checklist before connecting Spring AI

- [ ] PostgreSQL server is running and on a supported version.
- [ ] pgvector is installed matching the PostgreSQL major version.
- [ ] Target database has vector, hstore, and uuid-ossp enabled.
- [ ] extversion verified in pg_extension.
- [ ] Runtime role has CONNECT and required DML privileges.
- [ ] Migration role/DBA has permissions to create extensions, schemas, tables, and indexes when needed.
- [ ] Vector column uses dimensions matching EmbeddingModel.
- [ ] Distance type and index operator class are chosen consistently.
- [ ] JDBC URL points to the right database and schema.
- [ ] initialize-schema is set deliberately; default should remain false in production if schemas are managed by migrations.
- [ ] Secrets are not hard-coded in application.yml or source control.
- [ ] Docker uses a pinned image tag and persistent volume.
- [ ] Backup, migration, and extension upgrade procedures are in place.
- [ ] Smoke test for add and similaritySearch has been executed in a test environment.

## 12. Key Takeaways

- PGvector is an extension running inside PostgreSQL, not a separate database server.
- Install the extension onto the PostgreSQL server first, then run CREATE EXTENSION in each database that uses it.
- Spring AI PGvector integration requires the vector, hstore, and uuid-ossp extensions.
- Query pg_available_extensions to see if the server has the extension and pg_extension to see if the current database has enabled it.
- Creating extensions may require a DBA or admin role; do not grant superuser to the runtime application.
- The vector column must have dimensions matching the embedding model and PgVectorStore configuration.
- Spring AI schema initialization is opt-in; initialize-schema defaults to false in current releases.
- Production should manage extensions, schemas, indexes, and permissions via controlled migrations/DBA workflows.
- Pin PostgreSQL/pgvector versions, back up data, and test upgrades before deploying.

Once the PostgreSQL server has pgvector installed, the target database has all required extensions enabled, and the schema matches the embedding model, Spring AI PgVectorStore has a solid foundation for storing and searching vectors. Proper preparation from the start avoids startup failures, dimension mismatches, and permission risks when running semantic search in production.

## References

- Spring AI Reference – PGvector: https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html
- Spring AI Reference – Schema initialization: https://docs.spring.io/spring-ai/reference/rag/vector-store/batching.html
- pgvector README and installation guide: https://github.com/pgvector/pgvector
- pgvector changelog: https://github.com/pgvector/pgvector/blob/master/CHANGELOG.md
