# Configure Connections, Credentials, and Runtime Environments

A Spring AI application using EmbeddingModel and VectorStore typically depends on at least two external systems: an embedding service and a vector storage backend. When using PostgreSQL with pgvector, the application also needs a database connection, the vector extension, a schema, and appropriate permissions.

Proper setup means managing all connection details, credentials, and differences across local, development, staging, and production environments. This lesson explains how to organize Spring Boot configuration so the application runs reliably across environments, protects secrets, and catches integration issues early.

## 1. Components to Configure

A semantic search application typically consists of the following components:

~~~mermaid
flowchart LR
    A["Spring Boot Application"] --> B["EmbeddingModel"]
    B --> C["Embedding Service"]
    A --> D["VectorStore"]
    D --> E["PostgreSQL + pgvector"]
    A --> F["Environment-Specific Configuration"]
    F --> G["URL, database user, password"]
    F --> H["API key, model, embedding dimensions"]
    F --> I["Schema, index, metric"]
~~~

Configuration values fall into three groups:

| Group | Examples | Purpose |
|---|---|---|
| Connection | JDBC URL, hostname, port, TLS, timeout | Defines how the application reaches the service |
| Authentication | Database username/password, API key, token | Proves the application is authorized to use the service |
| Behavior | Model name, embedding dimensions, metric, schema, index | Ensures data and retrieval behavior are compatible |

Keep configuration separated by service. An embedding provider's API key is not a PostgreSQL credential. Likewise, the application database user should not be shared with a database administrator account.

## 2. Declare Dependencies and Auto-Configuration

Spring AI provides starters to integrate models and vector stores. The example below uses OpenAI as the embedding provider and PostgreSQL/pgvector as the vector store. Choose a single Spring AI release line compatible with your project's Spring Boot version and manage versions with the BOM.

Example Maven dependency configuration:

~~~xml
<properties>
    <spring-ai.version>REPLACE_WITH_COMPATIBLE_VERSION</spring-ai.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>${spring-ai.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>

<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-vector-store-pgvector</artifactId>
    </dependency>
    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
~~~

In this example, the version value is a placeholder to be replaced with the compatible Spring AI version chosen for your project. Starter names can change across version lines; use the artifact names and configuration guide matching the BOM you are using. Do not mix old and new starters or set different Spring AI versions per module.

When starters and properties are declared properly, Spring Boot can automatically create the EmbeddingModel and VectorStore beans through auto-configuration. This reduces manual Java configuration. If you declare custom replacement beans, check auto-configuration conditions to avoid creating two beans for the same role or accidentally bypassing starter configuration.

## 3. Configure PostgreSQL and pgvector Connections

The application needs to know the PostgreSQL host address, database, account, and connection options. In Spring Boot, datasource configuration typically lives under **spring.datasource**.

Example **application.yml**:

~~~yaml
spring:
  datasource:
    url: "${DB_URL:jdbc:postgresql://localhost:5432/knowledge}"
    username: "${DB_USERNAME:knowledge_app}"
    password: "${DB_PASSWORD}"

  ai:
    vectorstore:
      pgvector:
        initialize-schema: false
        dimensions: ${EMBEDDING_DIMENSIONS:1536}
        distance-type: COSINE_DISTANCE
        index-type: HNSW
        schema-name: public
        table-name: vector_store
~~~

This is an illustrative configuration for the **text-embedding-3-small** model with 1536-dimensional vectors. When switching models or configuring output dimensions, set **EMBEDDING_DIMENSIONS** to the actual embedding dimension count. Query vectors and document vectors in the same collection must have compatible dimensions.

Meaning of each property:

- **spring.datasource.url**: JDBC URL to connect to PostgreSQL.
- **spring.datasource.username** and **spring.datasource.password**: application database account.
- **initialize-schema**: controls pgvector schema initialization according to the starter version's capabilities. In a production example, set this to **false** so the schema is managed by a controlled migration process.
- **dimensions**: number of elements in each vector.
- **distance-type**: metric used when comparing vectors, such as **COSINE_DISTANCE**.
- **index-type**: vector index type, such as **HNSW**.
- **schema-name** and **table-name**: location where vector data is stored.

Property names and values may vary across Spring AI versions. Cross-check against the documentation for the exact starter in use and verify the active configuration on startup. Do not copy a configuration verbatim from another version without checking.

### Preparing PostgreSQL

PostgreSQL must have a pgvector extension compatible with the server version. In administrator-managed environments, the extension is usually installed at the server level first, then enabled inside the database with:

~~~sql
CREATE EXTENSION IF NOT EXISTS vector;
~~~

The application account needs permission to connect to the database and read/write permissions on the schema, table, sequence, or other objects it uses. If migrations create the extension, verify that the migration account has sufficient privileges; the application runtime account should normally have fewer privileges.

When using HNSW or IVFFlat, the index's operator class must match the query metric. Choose the metric in the VectorStore configuration and the index creation approach as a unified decision.

### TLS and Connection Limits

When PostgreSQL runs outside the local machine, use encrypted connections according to environment policy. With PostgreSQL JDBC, TLS parameters can be declared in the JDBC URL, such as **sslmode=require**; in production, also verify both certificates and hostnames according to the TLS configuration required by your infrastructure.

Also consider the connection pool, database connection limits, and timeouts. If many application instances each open a large pool, the total connection count can exceed PostgreSQL's limit. Size the pool based on instance count, load, and database limits.

## 4. Configure the Embedding Service

EmbeddingModel calls the provider to turn text into vectors. Beyond the API key, the application needs to select a model and may need to configure an endpoint, timeout, or provider-specific options.

Example OpenAI configuration in **application.yml**:

~~~yaml
spring:
  ai:
    openai:
      api-key: "${OPENAI_API_KEY}"
      embedding:
        options:
          model: "${OPENAI_EMBEDDING_MODEL:text-embedding-3-small}"
~~~

**OPENAI_API_KEY** is supplied from the runtime environment. Never write real API keys into YAML, source code, or committed configuration files. The model name is an operational choice; verify that the model is supported by your account and configure matching dimensions in VectorStore.

If switching to another embedding provider, replace the starter, connection properties, and credentials according to the corresponding adapter. Keep the document embedding model and query embedding model consistent. Vectors produced by different models do not automatically lie in the same representation space, even if they share the same number of dimensions.

### Details to Keep Synchronized

| Item | What to Check When Changed |
|---|---|
| Embedding provider | API key, endpoint, access permissions, and usage limits |
| Model name/version | Compatibility between old and new vectors |
| Output dimensions | Vector column definition and the dimensions property |
| Text preprocessing | Chunking pipeline, normalization, and re-embedding |
| Metric | Query configuration and index operator class |

If changing the model or dimensions, plan a controlled re-embedding and data migration. Do not write vectors from a new model into the same collection as old vectors just because the database accepts the data type.

## 5. Manage Credentials Securely

Credentials must be provisioned, stored, transmitted, and rotated appropriately for each environment.

**Do not commit secrets to Git.** Never place API keys, database passwords, access tokens, or private keys in **application.yml**, source code, Dockerfiles, sample files containing real values, or commit history. If a secret has been committed, deleting it from the current file is not enough: revoke or rotate the secret and handle repository history according to your organization's procedures.

**Use environment variables or a secret manager.** Spring Boot supports externalized configuration, allowing values to be read from environment variables, command-line arguments, external config files, or platform-provided configuration sources. For example:

~~~text
DB_URL=jdbc:postgresql://db.internal:5432/knowledge
DB_USERNAME=knowledge_app
DB_PASSWORD=<secret>
OPENAI_API_KEY=<secret>
OPENAI_EMBEDDING_MODEL=text-embedding-3-small
~~~

The **<secret>** strings are merely placeholders for illustration, not valid values. Provision variables in the runtime environment or secret store according to your deployment mechanism. Spring Boot does not automatically load all **.env** files; a dedicated tool or explicit configuration is needed if you want to use that format.

**Apply least privilege.** The application account should only have permissions required for runtime functionality. Separate the migration/schema administration account from the regular read/write account when architecture demands it. API keys should have scopes and quotas tailored to the application.

**Rotate and control access.** Have a process to rotate API keys, database passwords, and tokens without modifying source code. Restrict who can view secrets in CI/CD, logs, dashboards, and operations tools. Never log secret values when reporting connection errors.

## 6. Organize Configuration by Environment

A project typically has local, development, staging, and production environments. Each environment has its own endpoints, accounts, secrets, resource limits, and data policies.

You can organize configuration as follows:

~~~text
src/main/resources/
  application.yml
  application-local.yml
  application-dev.yml
  application-staging.yml
  application-prod.yml
~~~

**application.yml** holds shared configuration and placeholders. Profile files contain non-sensitive values that need overriding. Secrets are still injected via environment variables or a secret manager.

Example **application-local.yml**:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/knowledge_local
    username: knowledge_local
  ai:
    vectorstore:
      pgvector:
        schema-name: public
        table-name: vector_store_local
~~~

The local profile in the example still requires **DB_PASSWORD** in the runtime environment. If tests call a real embedding provider, the process also needs **OPENAI_API_KEY**; if using a mock or local model, provider settings must match that adapter.

Activate a profile via an environment variable:

~~~text
SPRING_PROFILES_ACTIVE=local
~~~

For production, the deployment platform sets the **prod** profile and supplies secrets and endpoints through a managed mechanism. Do not enable the **local** profile in production, and do not leave defaults pointing to a real database when environment variables are missing.

### Expected Differences Across Environments

| Component | Local | Development/Staging | Production |
|---|---|---|---|
| PostgreSQL | Container or developer machine | Shared database dedicated to the environment | Managed database with backups and monitoring |
| Credentials | Mock secrets or local accounts | Per-environment secrets | Secret manager, least privilege, rotation |
| Embedding API | Dev key, low quota | Dedicated key for test environment | Dedicated ops key, cost limits |
| Schema | May auto-initialize | Controlled migrations | Approved migrations with rollback plan |
| Logging | Can be more verbose | Correlation IDs and secret masking | Restricted sensitive data, operational alerts |
| Data | Sample data | Approved test data | Data governed by security and retention policies |

Each environment must use its own database and credentials. Avoid letting a development application write to a production vector store. When testing with production-like data is required, use approved data with appropriate anonymization mechanisms.

### Configuration Precedence

Spring Boot supports multiple configuration sources with defined precedence rules. Environment variables and command-line arguments are commonly used to override configuration packaged inside the application. This allows the same artifact to run across environments with different connection values.

However, do not rely on "being overridable" as an excuse to skip controls. Define which source owns each value, avoid setting conflicting values for the same property in multiple places, and verify the active profiles when the application starts.

## 7. Pass Configuration into Docker and Kubernetes

In Docker Compose, you can pass environment variables into containers. Abbreviated example:

~~~yaml
services:
  app:
    image: example/semantic-search:latest
    environment:
      SPRING_PROFILES_ACTIVE: local
      DB_URL: jdbc:postgresql://postgres:5432/knowledge
      DB_USERNAME: knowledge_app
      DB_PASSWORD: "${DB_PASSWORD}"
      OPENAI_API_KEY: "${OPENAI_API_KEY}"
      OPENAI_EMBEDDING_MODEL: text-embedding-3-small
    depends_on:
      - postgres
~~~

The example above illustrates passing variables; it does not create a secret store on its own. Password and API key values must be supplied from a secure runtime environment. Do not commit a Compose file populated with real secrets. In systems requiring secret management, prefer Docker secrets or the platform's secret injection mechanism.

With Kubernetes, create a Secret through your organization's approved governance process, then reference the Secret in the Pod:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: semantic-search
spec:
  selector:
    matchLabels:
      app: semantic-search
  template:
    metadata:
      labels:
        app: semantic-search
    spec:
      containers:
        - name: app
          image: example/semantic-search:latest
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: prod
            - name: DB_URL
              valueFrom:
                secretKeyRef:
                  name: semantic-search-secrets
                  key: db-url
            - name: DB_USERNAME
              valueFrom:
                secretKeyRef:
                  name: semantic-search-secrets
                  key: db-username
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: semantic-search-secrets
                  key: db-password
            - name: OPENAI_API_KEY
              valueFrom:
                secretKeyRef:
                  name: semantic-search-secrets
                  key: openai-api-key
~~~

The manifest only references the Secret name and key. Secret contents must be created and protected separately, never stored as sensitive plaintext directly in committed manifests. Restrict Secret read access by namespace and service account; enable encryption at rest for Secrets if the platform supports it and policy requires it.

## 8. Verify the Application After Configuration

A successful startup does not prove the entire embedding and retrieval pipeline works. Verify each integration boundary one by one:

1. **Check loaded configuration:** confirm the active profile, endpoint, and model name are right. When logging configuration, mask API keys, passwords, and tokens.
2. **Check database connectivity:** confirm the application can open connections to the right host, port, and database. Verify TLS if required by the environment.
3. **Check pgvector:** confirm the extension exists, the vector schema and table exist, and the account has required privileges.
4. **Check embedding:** send a test text through EmbeddingModel, verifying a non-empty vector is returned with dimensions matching storage configuration.
5. **Check writes and queries:** add a test Document to VectorStore, then search with a semantically similar question and verify relevant results return.
6. **Check metadata/filters:** test a representative filter and confirm data from another tenant or scope is not returned.
7. **Check error handling and resilience:** test an invalid API key, unavailable database, or timeout scenario in a test environment; confirm logs provide enough diagnostic detail without leaking secrets.

You can use a dedicated health check or smoke test for deployment environments. Do not automatically write junk documents into a production vector store every time the application starts. If write/read checks are necessary, use a dedicated test collection or data that can be cleaned up safely.

## 9. Troubleshooting Common Configuration Errors

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Application reports missing API key | Environment variable not passed or variable name incorrect | Check container configuration, CI/CD, and placeholder names |
| HTTP 401/403 from embedding provider | Wrong, expired, or unauthorized key | Check secret, permissions, and account status; rotate if needed |
| Cannot resolve database hostname | Wrong host, DNS, or network policy | Test DNS resolution from inside the application container/pod |
| Connection refused or timeout | Wrong port, database not ready, firewall, or exhausted pool | Check database status, network path, and connection limits |
| PostgreSQL reports missing `vector` type | pgvector extension not installed or enabled in the database | Verify the extension and extension creation privileges |
| Dimension mismatch error | Model output and vector column have different dimensions | Compare actual dimensions, `dimensions` setting, and schema |
| Queries return poor results | Document and query models mismatch, wrong metric, or bad data | Check model, embedding pipeline, metric, chunking, and data |
| Expected index is not used | Operator class does not match metric or query | Check index type and query operators |
| Works locally but fails in production | Missing secret, wrong profile, or network/TLS/permission differences | Compare loaded configuration and test each dependency from production runtime |

When diagnosing, record the error code, service name, timestamp, correlation ID, and active profile. Do not log full JDBC URLs if they contain credentials, do not log request headers containing API keys, and do not dump all container environment variables.

## 10. Pre-Production Checklist

- [ ] Spring AI and Spring Boot dependencies are compatible and consistently version-managed.
- [ ] The application uses the correct EmbeddingModel and endpoint for the environment.
- [ ] JDBC URL, TLS, database, and connection pool have been verified.
- [ ] pgvector extension, schema, table, dimensions, metric, and index are compatible.
- [ ] API keys and database passwords are supplied from a secret store or secure configuration source.
- [ ] The runtime account has least privilege; migration privileges are managed separately when needed.
- [ ] The production profile is properly activated and contains no local values.
- [ ] No secrets exist in Git, images, logs, or deployment manifests.
- [ ] Smoke tests confirm embedding, vector writes, queries, and metadata filters work.
- [ ] Monitoring is in place for provider errors, database errors, latency, connection pool, and embedding costs.

Good configuration enables the same Spring AI application to run reliably across multiple environments while keeping endpoints, credentials, and data policies separately controlled. When changing the embedding model, database, or metric, treat it as a data compatibility change: verify dimensions, indexes, collections, and your vector regeneration plan before deploying.
