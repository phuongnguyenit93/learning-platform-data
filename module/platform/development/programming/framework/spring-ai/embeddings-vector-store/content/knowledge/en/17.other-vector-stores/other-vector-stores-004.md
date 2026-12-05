# Chroma for Development Environments and Corresponding Connection Configurations

Chroma is an open-source vector database that can run on a developer workstation, inside a container, or as a cloud service. In a Spring AI application, Chroma is connected via `ChromaVectorStore`: the application uses an `EmbeddingModel` to generate vectors, sends content along with metadata to Chroma, and then searches for `Document`s by similarity and filter criteria.

For local development, the most controllable setup is running a Chroma server in Docker with a persistent data volume and configuring Spring Boot to connect over HTTP. When moving to a shared environment or Chroma Cloud, you replace the host, authentication credentials, tenant/database, and collection accordingly. These settings must be kept out of source code so each environment uses its own endpoint and secrets.

This article walks through running Chroma for development, configuring the Spring AI connection, creating collections, adding and searching `Document`s, filtering metadata, managing persistence, troubleshooting connection errors, and migrating configuration from local to cloud. Examples follow Spring AI 2.1.0 and current Chroma 1.x documentation; check your project's actual BOM and image versions before deploying.

## 1. Chroma in Spring AI Architecture

Chroma stores embeddings, `Document` content, and metadata. Spring AI provides `ChromaVectorStore` so applications work with Chroma through the `VectorStore` abstraction.

Ingestion flow:

~~~text
Document Source
     |
     v
Reader / Parser
     |
     v
Document and metadata
     |
     v
EmbeddingModel in Spring application
     |
     v
Vector + content + metadata
     |
     v
ChromaVectorStore
     |
     v
Chroma Server / Cloud
     |
     v
Collection
~~~

Retrieval flow:

~~~text
User question
       |
       v
EmbeddingModel generates query vector
       |
       v
ChromaVectorStore.similaritySearch()
       |
       v
Chroma nearest-neighbor search
       |
       +--> Metadata filter
       |
       v
Top-k Document list
~~~

In this integration, Spring AI requires an `EmbeddingModel` bean. Chroma is responsible for storing vectors, content, and metadata, and executing searches. The embedding provider can be OpenAI, Ollama, or another implementation supported by Spring AI.

Chroma can also be used directly via its own SDK with a client-side embedding function. When an application uses Spring AI's `ChromaVectorStore`, keep a single consistently configured `EmbeddingModel` in the application to generate both document embeddings and query embeddings.

## 2. Chroma Execution Modes

There are three common deployment modes during development and integration.

| Mode | How It Works | When It Fits |
|---|---|---|
| Embedded/in-memory using the Chroma SDK | Client creates or accesses a local in-process instance, depending on the SDK | Standalone experiments with the SDK |
| Local server | Chroma runs as a process or container; Spring connects over HTTP | Local development, integration tests, and demos |
| Managed Chroma Cloud | Application connects to a cloud endpoint with API key, tenant, and database | Shared environments or avoiding self-managed servers |

With Spring AI's `ChromaVectorStore`, the typical approach is connecting to a Chroma server over HTTP. A local server decouples the database lifecycle from the Spring Boot JVM: you can restart the application while data remains intact in Chroma's volume.

Do not confuse running locally with Chroma storing data in memory. A server container can persist data to a mounted directory; without persistence configured, removing the container or switching environments can lose data.

## 3. Preparing Local Chroma with Docker

### 3.1. Requirements

You need:

- A running Docker Desktop or Docker Engine.
- An available local port not used by another process, such as `8000`.
- Disk space for the data directory or Docker volume.
- Network reachability from the Spring Boot app to the Chroma endpoint.

The current Chroma Cookbook recommends using a pinned image version and mounting a host directory to `/data` so data persists across container replacements. The examples below use `chromadb/chroma:1.5.3` as a reference version. In your project, pin a version tested with your Spring AI client rather than using the `latest` tag.

### 3.2. Running a Container Quickly

~~~bash
docker volume create chroma-dev-data
docker run -d --name chromadb-dev -p 127.0.0.1:8000:8000 -v chroma-dev-data:/data chromadb/chroma:1.5.3
~~~

Details:

- `--name chromadb-dev` gives the container an easily recognizable name.
- `-p 127.0.0.1:8000:8000` binds the port only on the development machine's loopback interface.
- `-v chroma-dev-data:/data` persists data in a Docker named volume so the container can be replaced without losing data.
- `chromadb/chroma:1.5.3` pins the image version so upgrades are intentional.

Named volumes behave consistently across Windows, macOS, and Linux. To inspect the volume, run `docker volume inspect chroma-dev-data`. The Docker Compose example in the next section uses a bind mount so data lives inside the project directory.

Chroma 1.x uses `/data` as the data mount path in current images. Legacy environment variables such as `IS_PERSISTENT` and `PERSIST_DIRECTORY` belong to older configurations; do not copy them into default Chroma 1.x Docker setups unless required by your running version's docs.

If you prefer using a locally installed CLI, you can run:

~~~bash
chroma run --host localhost --port 8000 --path ./my_chroma_data
~~~

The `--path` flag specifies where Chroma stores data. If the server needs to accept connections from other machines on the network, configure host binding and firewalls intentionally; never expose an unprotected local server on a public port.

### 3.3. Using Docker Compose

Create a `compose.yaml` file in your development environment directory:

~~~yaml
services:
  chromadb:
    image: chromadb/chroma:1.5.3
    container_name: chromadb-dev
    ports:
      - "127.0.0.1:8000:8000"
    volumes:
      - ./chroma-data:/data
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/api/v2/heartbeat"]
      interval: 30s
      timeout: 10s
      retries: 3
~~~

Start and verify:

~~~bash
docker compose up -d
docker compose ps
docker compose logs -f chromadb
curl http://localhost:8000/api/v2/heartbeat
~~~

The `/api/v2/heartbeat` endpoint checks that Chroma 1.x is responding. Do not rely on older API endpoints if your server version has moved to the newer API version.

Stop the container:

~~~bash
docker compose down
~~~

This stops and removes the container while keeping the `./chroma-data` directory. If you use a named volume in Compose and pass `-v`, Compose deletes declared named volumes; with the bind mount in this example, data resides in the host directory and is only lost if that directory is deleted.

### 3.4. Running the Spring App Together in Docker Compose

If the Spring Boot app also runs inside Compose, the connection hostname must be the service name `chromadb`, not `localhost`. Inside the Spring container, `localhost` refers to the Spring container itself.

Example:

~~~yaml
services:
  chromadb:
    image: chromadb/chroma:1.5.3
    volumes:
      - ./chroma-data:/data
    expose:
      - "8000"
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:8000/api/v2/heartbeat"]
      interval: 30s
      timeout: 10s
      retries: 3

  app:
    build: .
    environment:
      SPRING_AI_VECTORSTORE_CHROMA_CLIENT_HOST: http://chromadb
      SPRING_AI_VECTORSTORE_CHROMA_CLIENT_PORT: "8000"
    depends_on:
      chromadb:
        condition: service_healthy
~~~

In this setup, the `app` service connects to `http://chromadb:8000` over Compose's internal network. If you need to reach Chroma from the host machine for debugging, add a loopback port mapping; avoid publishing the port across all network interfaces unnecessarily.

## 4. Verifying the Server Before Configuring Spring

After starting the container, verify these items:

1. The container is in the `running` state.
2. The health endpoint responds successfully.
3. Port `8000` is bound to the expected interface.
4. Whether the Spring app runs on the host or inside a container is clearly established.
5. If using a volume, the data directory is mounted correctly.
6. The Chroma server and Spring AI client versions are compatible.

If the server is unresponsive, inspect container logs before changing Spring configuration. If the health endpoint works but Spring fails to connect, check host, port, protocol, network, and authentication.

Never run a reset or delete-collection command just to test connectivity. Those operations can wipe existing data.

## 5. Adding the Chroma Dependency for Spring AI

For Spring AI 2.1.x, the current auto-configuration dependency is `spring-ai-starter-vector-store-chroma`.

Gradle example:

~~~kotlin
dependencies {
    implementation("org.springframework.ai:spring-ai-starter-vector-store-chroma")

    // Choose an EmbeddingModel provider suitable for the project.
    implementation("org.springframework.ai:spring-ai-starter-model-openai")
}
~~~

Maven example:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-vector-store-chroma</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-starter-model-openai</artifactId>
    </dependency>
</dependencies>
~~~

Use the Spring AI BOM to manage artifact versions consistently. Do not pin individual versions on starters when the project already imports the BOM. If using Ollama or another provider, swap in the corresponding `EmbeddingModel` dependency; the Chroma starter does not supply an embedding model on its own.

Older versions used different artifact names or packages. Follow the documentation for your exact Spring AI release rather than mixing a new starter with manual configuration instructions from an older version.

## 6. Configuring the Local Connection in application.yml

Minimal configuration:

~~~yaml
spring:
  ai:
    vectorstore:
      chroma:
        client:
          host: http://localhost
          port: 8000
        collection-name: spring-ai-dev
        initialize-schema: true
~~~

Key properties:

| Property | Meaning | Current Default Value |
|---|---|---|
| `spring.ai.vectorstore.chroma.client.host` | Chroma server host | `http://localhost` |
| `spring.ai.vectorstore.chroma.client.port` | HTTP port | `8000` |
| `spring.ai.vectorstore.chroma.client.key-token` | Access token if required by the server | None |
| `spring.ai.vectorstore.chroma.client.username` | Username if the corresponding auth mechanism is configured | None |
| `spring.ai.vectorstore.chroma.client.password` | Password if the corresponding auth mechanism is configured | None |
| `spring.ai.vectorstore.chroma.tenant-name` | Tenant | `SpringAiTenant` |
| `spring.ai.vectorstore.chroma.database-name` | Database | `SpringAiDatabase` |
| `spring.ai.vectorstore.chroma.collection-name` | Collection | `SpringAiCollection` |
| `spring.ai.vectorstore.chroma.initialize-schema` | Allows creating missing tenant/database/collection | `false` |

In the local example, `initialize-schema: true` allows Spring AI to create the collection if it does not yet exist. The default value is `false`; when `false`, the collection must be provisioned beforehand. This is an intentional change in recent Spring AI releases: schemas are no longer initialized automatically on startup by default.

If Spring Boot runs in Docker Compose alongside Chroma, replace `host` with `http://chromadb`. If the app runs directly on the host machine, use `http://localhost`.

## 7. Configuring EmbeddingModel

`ChromaVectorStore` needs an `EmbeddingModel` bean to generate vectors for `Document`s and queries. The provider is chosen independently of Chroma.

Example configuring the OpenAI provider in Spring Boot:

~~~yaml
spring:
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
~~~

Pass the API key via an environment variable or secret manager. Never write real keys into committed `application.yml`, `Dockerfile`, Compose files, or logs.

If using local Ollama, configure the Ollama starter and endpoint per provider documentation. Running Chroma locally does not mean `EmbeddingModel` must also run locally; the two components can live in different environments as long as the application can reach both.

A critical requirement is that document embeddings and query embeddings must use the same model, same dimensions, and compatible settings. Never switch models mid-stream and keep writing to an existing collection if vector dimensions or embedding spaces change.

## 8. Collections and initialize-schema

Chroma organizes data by tenant, database, and collection. In Spring AI, the tenant/database/collection properties identify where `Document`s are stored.

- Tenant partitions data management scopes.
- Database resides within a tenant.
- Collection holds embeddings, document content, and metadata.
- Collection names should reflect purpose or environment, such as `knowledge-dev` or `support-faq-local`.

Spring AI currently defaults to tenant `SpringAiTenant`, database `SpringAiDatabase`, and collection `SpringAiCollection`. For applications with multiple storage purposes, set explicit collection names instead of letting unrelated data streams share the default collection.

### 8.1. When to Enable initialize-schema?

| Scenario | Configuration |
|---|---|
| Local demo, wanting Spring to create the collection if missing | `initialize-schema: true` |
| Collection already created by a provisioning script | `initialize-schema: false` |
| Production using separate migration/provisioning | Typically `false`, managing collections outside app lifecycle |
| Chroma Cloud, collection does not exist yet | Can set `true` to create the collection; Cloud tenant/database must already exist in the account |

Only enable schema initialization when the application is permitted to create collections and the target name has been verified. When multiple instances start concurrently, prevent unintended competing provisioning operations.

### 8.2. Collections as a Dimension Boundary

Chroma fixes a collection's vector dimension from the first embedding written or queried. Subsequent vectors with a different dimension are rejected.

Therefore:

- Verify model and dimensions before the first write.
- Never share a single collection across embedding models with different dimensions.
- When changing models or dimensions, create a new collection and re-embed the data.
- Record the model ID/version in management metadata or an application catalog.
- Test with one document and one query before ingesting a large corpus.

This is an easy mistake to hit when switching providers or models during experimentation.

## 9. Creating and Using ChromaVectorStore

Once auto-configuration has Chroma properties and an `EmbeddingModel` bean, you can inject the `VectorStore` interface:

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class ChromaKnowledgeService {

    private final VectorStore vectorStore;

    public ChromaKnowledgeService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void indexSample() {
        List<Document> documents = List.of(
            new Document(
                "Spring AI uses EmbeddingModel to convert text into vectors.",
                Map.of(
                    "category", "embedding",
                    "language", "vi",
                    "source", "embedding-guide"
                )
            ),
            new Document(
                "Chroma stores embeddings, Document content, and metadata.",
                Map.of(
                    "category", "vector-store",
                    "language", "vi",
                    "source", "chroma-guide"
                )
            )
        );

        vectorStore.add(documents);
    }

    public List<Document> search(String query) {
        SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(5)
            .build();

        return vectorStore.similaritySearch(request);
    }
}
~~~

When `add` is called, Spring AI uses `EmbeddingModel` to generate vectors and sends the `Document`s to Chroma. When searching, the query is also embedded with the configured model.

If the application has multiple `VectorStore` beans, inject the intended bean using `@Qualifier`. Do not let a service accidentally pick up a different vector store merely because multiple providers are on the classpath.

## 10. Searching with Top-K, Thresholds, and Metadata Filters

`ChromaVectorStore` supports `SearchRequest` with Spring AI's portable options such as query, top-k, similarity threshold, and metadata filter.

Example filtering by `category` and `language`:

~~~java
SearchRequest request = SearchRequest.builder()
    .query("How do you generate embeddings?")
    .topK(5)
    .filterExpression(
        "category == 'embedding' && language == 'vi'"
    )
    .build();

List<Document> results = vectorStore.similaritySearch(request);
~~~

Spring AI converts portable filter expressions into Chroma's native `where` syntax. For example:

~~~text
category == 'embedding' && language == 'vi'
~~~

is translated into an equivalent structure:

~~~json
{
  "$and": [
    { "category": { "$eq": "embedding" } },
    { "language": { "$eq": "vi" } }
  ]
}
~~~

You can use comparisons, value sets, and combined expressions supported by the provider. Check metadata data types and filter translation capabilities for your Spring AI version.

### 10.1. Filtering by Tenant

In multi-tenant applications, filters must be built from the security context or server-side policy. Never trust a tenant ID supplied directly by a client.

Illustrative example:

~~~java
SearchRequest request = SearchRequest.builder()
    .query(query)
    .topK(10)
    .filterExpression(
        "tenantId == 'tenant-a' && status == 'active'"
    )
    .build();
~~~

Metadata filters do not replace authorization. The application must check permissions prior to querying, enforce filters across every access path, and verify permissions when retrieving source content or citations.

## 11. Upserts, IDs, and Document Updates

Spring AI's `ChromaVectorStore` supports `upsert(List<EmbeddedDocument>)` for cases where the application already holds embeddings. Writing with the same ID replaces the existing record according to `ChromaVectorStore` upsert semantics.

For standard flows, use `VectorStore.add(List<Document>)` so the store computes embeddings. For safe ingestion retries, manage deterministic IDs based on source/version/chunk rather than generating random IDs on every run.

Example creating a `Document` with a deterministic ID:

~~~java
Document document = new Document(
    "guide-v3-chunk-001",
    "ChromaVectorStore connects Spring AI to a Chroma server.",
    Map.of(
        "sourceId", "guide-v3",
        "version", "3",
        "chunkIndex", 1
    )
);

vectorStore.add(List.of(document));
~~~

When a document changes, regenerate chunks and write them according to your chosen versioning strategy. Never assume adding the same content with a different ID automatically replaces the old copy.

Chroma has limitations when updating metadata: the store may need to read existing metadata to remove keys that are no longer present. If multiple writers upsert the same ID concurrently, manage contention and do not assume metadata merges will always produce the expected result. Assign a single owner per source/chunk or coordinate updates by version.

## 12. Deleting Documents

You can delete by ID:

~~~java
vectorStore.delete(List.of("guide-v3-chunk-001"));
~~~

If one source splits into multiple chunks, the application must maintain a mapping between the source ID and its chunk IDs. When deleting the source, look up the mapping to delete all associated chunks.

Do not delete an entire collection just to remove a few `Document`s. Deleting a collection wipes all data inside it. Database reset operations can also destroy multiple collections and are irreversible without a backup.

## 13. Configuring Chroma Cloud

When using Chroma Cloud, obtain your API key, tenant, and database from the dashboard. Per current Spring AI documentation, the configuration includes:

~~~yaml
spring:
  ai:
    vectorstore:
      chroma:
        client:
          host: api.trychroma.com
          port: 443
          key-token: ${CHROMA_API_KEY}
        tenant-name: ${CHROMA_TENANT}
        database-name: ${CHROMA_DATABASE}
        collection-name: knowledge-service
        initialize-schema: true
~~~

Key points to remember:

- Host is `api.trychroma.com`.
- Port is `443`.
- API key is passed via `key-token`.
- Tenant and database must match your Chroma Cloud account settings.
- `initialize-schema: true` can create the collection if missing; it does not recreate existing Cloud tenants or databases.

Never commit API keys. Use a secret manager, environment variables, or a protected configuration management system. Separate keys per environment and apply appropriate access controls.

## 14. Authentication for Self-Hosted Chroma

Default local Chroma containers usually run without authentication to simplify development. Never use that setup for an endpoint reachable from untrusted networks.

Authentication mechanisms depend on server version and deployment style:

- Spring AI provides client options such as `key-token` or basic authentication in corresponding configurations.
- The Chroma 1.x Cookbook describes placing an Envoy proxy in front of Chroma to validate bearer tokens or the `X-Chroma-Token` header.
- You can use a reverse proxy/API gateway, private networking, firewalls, and TLS to restrict access.
- Never expose a Chroma server directly to the public internet without authentication and network controls.

Before enabling auth, verify the exact headers and scheme required by your proxy/server, then configure Spring AI's Chroma client to match. Do not assume Spring AI's `username`/`password` properties automatically configure server-side authentication.

For local development, bind ports to `127.0.0.1` as shown in the Docker Compose example. For shared environments, use internal networks and explicit authentication.

## 15. Persistence, Backups, and Data Lifecycle

When running Chroma in Docker, mount data to the host or a Docker volume. If the container is removed, a properly managed volume retains the data.

Core principles:

- Use a separate volume for each environment.
- Never let multiple Chroma servers write to the same data directory unless the architecture supports it.
- Do not delete the volume when you only intend to restart the container.
- Record the Chroma version and collection/index configuration.
- Maintain a tested backup and restore procedure.
- Before upgrading an image, check compatibility and release notes.
- Do not copy live data files as a consistent backup unless following Chroma's backup guidance.

For reproducible development data, deleting and recreating a collection is sometimes acceptable. For shared or important datasets, maintain backups, restores, and recovery tests before changing versions.

## 16. Verifying Connectivity from Spring Boot

Verify in order:

1. The Chroma server responds on its health endpoint.
2. Host and port in Spring configuration point to the right server.
3. Whether the Spring app runs on the host or inside a container is accounted for.
4. If authentication is enabled, the token/headers are configured properly.
5. The collection exists, or `initialize-schema` is enabled appropriately.
6. The `EmbeddingModel` bean initializes cleanly.
7. Test adding a small `Document`.
8. Search using a matching query.
9. Inspect returned results and metadata.

Do not verify solely by pinging the TCP port. An HTTP connection can succeed while authentication, tenant/database, or collection settings remain wrong.

## 17. Common Issues

### 17.1. Connection Refused

Common causes:

- Container is not running or is restarting.
- Wrong port.
- Spring app inside a container uses `localhost` instead of the service hostname.
- Chroma is bound only to a different interface.
- Firewall or network policy blocks the connection.

Check container status, logs, health endpoint, and Compose DNS/networking.

### 17.2. Collection Does Not Exist

If `initialize-schema` is `false`, Spring AI will not create missing collections automatically. Provision the collection beforehand or enable initialization in controlled development environments.

Do not enable initialization indiscriminately in every environment if the application should not hold permissions to create data structures.

### 17.3. Dimension Mismatch

A collection locks in the dimension of its first vector. If a new model outputs vectors of a different dimension, Chroma rejects the operation.

Check model ID, model version, embedding dimensions, and target collection. When changing dimensions, create a new collection and re-embed the corpus.

### 17.4. Authentication Failed

Check:

- Is the token for the right environment?
- Does the header require a `Bearer` prefix?
- Which proxy or auth mode is the server using?
- Does your Spring AI client release support that exact mechanism?
- Do the Cloud tenant and database match the API key?

Never log real tokens when debugging.

### 17.5. Metadata Filter Returns No Results

Check metadata key names, data types, and stored values. For example, the string `"2025"` differs from the number `2025`. Test a simple filter first before combining multiple conditions.

### 17.6. Data Disappears After Recreating the Container

Check the volume mount. If data lived only inside the container filesystem and the container was removed, data may be lost. Use the correct mount path for your current Chroma image version.

### 17.7. Two Applications Share a Collection with Different Embeddings

This is an architectural error. Use separate collections for different models/dimensions, or maintain explicit version mappings. Never mix incompatible vectors in the same collection.

### 17.8. Spring App and Chroma Use Incompatible Versions

Pin both the Chroma image and the Spring AI BOM. When upgrading, test heartbeat, collection create/get, add, query, filter, and delete in staging before changing shared environments.

## 18. Profile-Based Configuration

You can separate local and cloud settings using Spring profiles.

Example `application-local.yml`:

~~~yaml
spring:
  ai:
    vectorstore:
      chroma:
        client:
          host: http://localhost
          port: 8000
        tenant-name: SpringAiTenant
        database-name: SpringAiDatabase
        collection-name: knowledge-local
        initialize-schema: true
~~~

Example `application-cloud.yml`:

~~~yaml
spring:
  ai:
    vectorstore:
      chroma:
        client:
          host: api.trychroma.com
          port: 443
          key-token: ${CHROMA_API_KEY}
        tenant-name: ${CHROMA_TENANT}
        database-name: ${CHROMA_DATABASE}
        collection-name: knowledge-service
        initialize-schema: false
~~~

Activate a profile via environment variable:

~~~bash
SPRING_PROFILES_ACTIVE=local
~~~

In cloud environments, supply secrets through a secret manager and inject them only at runtime. Never mix a local profile with public endpoints or production credentials.

## 19. Checklist Before Using Chroma in Development

- [ ] Docker or Chroma CLI is installed and working.
- [ ] Chroma image version is pinned.
- [ ] Chroma server responds on its health endpoint.
- [ ] Local port is bound only to the required interface.
- [ ] Volume is mounted if data must persist across restarts.
- [ ] Spring app uses the right host for its runtime location: `localhost` or service name.
- [ ] Chroma VectorStore starter is added using the matching Spring AI BOM.
- [ ] An `EmbeddingModel` provider is configured.
- [ ] Embedding model and collection share compatible dimensions.
- [ ] Collection names are isolated per purpose and environment.
- [ ] Enabling or disabling `initialize-schema` is decided intentionally.
- [ ] Metadata filters are tested against sample data.
- [ ] Add, search, and delete by ID are verified.
- [ ] No API keys or tokens are committed.
- [ ] Chroma is not exposed to untrusted networks without auth/network protection.
- [ ] Separate configurations exist for local, staging, and cloud.
- [ ] Backup/restore is verified if data cannot be regenerated.
- [ ] Chroma and Spring AI upgrades are tested in an isolated environment.

## 20. Takeaways

- Chroma stores embeddings, `Document` content, and metadata; Spring AI connects via `ChromaVectorStore`.
- For Spring AI 2.1.x, the auto-configuration starter is `spring-ai-starter-vector-store-chroma`; an `EmbeddingModel` provider must be added separately.
- Local Chroma typically runs as an HTTP server on port `8000`; apps running inside Docker Compose must use the service hostname instead of `localhost`.
- Current Chroma 1.x Docker images mount data at `/data`; pin image versions and avoid legacy environment variables unless appropriate.
- Spring AI properties cover host, port, `key-token`, `username`/`password`, tenant, database, collection, and `initialize-schema`.
- `initialize-schema` defaults to `false`; enable it only when the application is allowed to create required tenants, databases, and collections.
- A Chroma collection takes its vector dimension from the first embedding; keep models and dimensions compatible.
- Use `VectorStore.add()`, `similaritySearch()`, metadata filters, and delete by ID for data operations.
- Use deterministic IDs and versioning for safe retries/upserts; guard against concurrent writers updating the same ID.
- Chroma Cloud uses host `api.trychroma.com`, port `443`, API key, tenant, and database.
- An unauthenticated local server should only run in isolated development environments; self-hosted deployments require network protection and version-appropriate authentication.
- Separate local and cloud configurations using profiles and secret injection, and test connectivity, persistence, filters, and backups before sharing an environment.

## References

- [Spring AI Reference – Chroma Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/chroma.html)
- [Spring AI Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)
- [Chroma Documentation](https://docs.trychroma.com/)
- [Chroma Cookbook – Running Chroma](https://cookbook.chromadb.dev/running/running-chroma/)
- [Chroma Cookbook – Configuration](https://cookbook.chromadb.dev/core/configuration/)
- [Chroma Cookbook – Authentication in Chroma v1.0.x](https://cookbook.chromadb.dev/security/auth-1.0.x/)
- [Chroma Cookbook – Storage Layout](https://cookbook.chromadb.dev/core/storage-layout/)

Starter names, properties, authentication support, API endpoints, and server configurations change across versions. Use a Spring AI BOM and Chroma image tested together, and verify endpoints and settings in the target environment before ingesting real data.
