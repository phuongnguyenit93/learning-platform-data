# Running Vector Stores and Model Services Locally or Remotely

A Spring AI RAG application must connect to at least one embedding service, one answer-generation model, and one vector store. These components can run on a development machine, inside Docker, or on provider-managed infrastructure. Your deployment topology affects connection configuration, latency, cost, data security, and application operations.

In Spring AI, `EmbeddingModel` converts text into vectors; `ChatModel` generates answers; `VectorStore` stores and retrieves `Document` instances. These three roles are architecturally independent. For instance, an application can use local Ollama for embeddings, a remote API for answer generation, and PostgreSQL with pgvector as the vector store. The key is configuring each service with the right endpoint, credentials, and data format.

## 1. Choosing an Environment Layout

Before installing anything, decide which service runs where. Development environments typically prioritize reproducibility and minimal reliance on external accounts. Deployment environments may use managed services to reduce operational overhead, or keep models and data stores inside a private network when data requirements demand it.

| Component | Local Execution | Remote or Managed Execution |
|---|---|---|
| Vector store | PostgreSQL + pgvector or Qdrant in Docker | PostgreSQL/pgvector, Qdrant, or a managed vector service over a private network or secured endpoint |
| Embedding model | Ollama or a model runtime on an internal server | Model provider's embedding API |
| Chat model | Ollama or an internal inference server | Model provider's chat/completion API |
| Connection settings | `localhost` when the app runs on the host; service name when on the same Docker network | Provider-supplied DNS or endpoint, TLS, and credentials |

All three components do not have to live in the same place. You can keep the vector store in a private network and call a remote model; or run local models while storing vectors in a managed service. Evaluate data residency, data processing regulations, network latency, budget, and operational capacity before choosing.

## 2. Preparing Spring AI Versions and Dependencies

Spring AI provides starters to auto-configure `ChatModel`, `EmbeddingModel`, and `VectorStore`. Use a Spring AI version compatible with your project's Spring Boot version, manage versions via the Spring AI BOM, and avoid mixing starters from different release lines.

Maven example for a local setup using Ollama and pgvector:

```xml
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
        <artifactId>spring-ai-starter-model-ollama</artifactId>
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
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
</dependencies>
```

Declare `spring-ai.version` in the POM's `properties` section using a version compatible with your Spring Boot version. When using the OpenAI API for remote models, replace the Ollama starter with `spring-ai-starter-model-openai`. If choosing another vector store, replace the pgvector starter with the starter for that implementation. Artifact names and settings can vary across Spring AI versions; check the documentation for the exact version your project manages.

Separate the two configuration sets using Spring Profiles, such as `local` and `remote`. This allows switching endpoints and credentials per environment without editing source code. Avoid letting two configurations both create ambiguous `ChatModel` or `EmbeddingModel` beans; if you need multiple providers simultaneously, declare and inject beans with explicit names or qualifiers.

## 3. Running PostgreSQL with pgvector Using Docker

pgvector is a PostgreSQL extension for storing vectors and running similarity search. It is a convenient option when the application already uses PostgreSQL or needs to store metadata and business data in the same database system.

Create a `compose.yaml` file in your development environment folder:

```yaml
services:
  postgres:
    image: pgvector/pgvector:pg16
    environment:
      POSTGRES_DB: rag
      POSTGRES_USER: rag
      POSTGRES_PASSWORD: ${RAG_DB_PASSWORD:-rag-local-only}
    ports:
      - "5432:5432"
    volumes:
      - rag-postgres-data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U rag -d rag"]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  rag-postgres-data:
```

Start the service:

```bash
docker compose up -d postgres
docker compose ps
docker compose exec postgres pg_isready -U rag -d rag
```

The `pg_isready` command confirms PostgreSQL is ready to accept connections. The `rag-postgres-data` volume preserves data across container recreations. During testing, you can remove the volume for a clean slate, though that deletes all data inside the volume; do not treat volume deletion as a routine startup step.

If running the application directly on the host machine, the JDBC URL typically points to `localhost:5432`. If the application also runs inside Docker Compose, use the service name `postgres` as the hostname, e.g., `jdbc:postgresql://postgres:5432/rag`. Inside a container, `localhost` refers to the application container itself, not the host machine or the PostgreSQL container.

Spring AI can initialize the extension and vector table in development environments. The example configuration below assumes an embedding model producing 768-dimensional vectors:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/rag
    username: rag
    password: ${RAG_DB_PASSWORD:rag-local-only}
  ai:
    vectorstore:
      pgvector:
        initialize-schema: true
        dimensions: 768
        index-type: HNSW
        distance-type: COSINE_DISTANCE
```

`initialize-schema: true` is convenient when setting up a test environment. For shared or production environments, manage extensions, tables, and indexes via controlled migrations; application configuration should not alter schemas automatically at startup. Table names, schemas, index types, and distance metrics can be adjusted per Spring AI version and query requirements.

## 4. Running Local Models with Ollama

Ollama provides an HTTP API to run models on a development machine or internal server. Install Ollama for your OS, start the service, and pull the chat model and embedding model separately. The two models serve different tasks: the chat model generates answers, while the embedding model encodes documents and questions into vectors.

Example pulling two commonly used models:

```bash
ollama pull llama3.2
ollama pull nomic-embed-text
ollama list
```

If Ollama runs on the host machine, the default endpoint is typically `http://localhost:11434`. You can inspect the API and model list using:

```bash
curl http://localhost:11434/api/tags
```

If you want to run Ollama in Docker alongside PostgreSQL, add the following service under `services` in `compose.yaml`:

```yaml
  ollama:
    image: ollama/ollama:latest
    ports:
      - "11434:11434"
    volumes:
      - rag-ollama-data:/root/.ollama
```

Also add `rag-ollama-data:` to the `volumes` block declared at the bottom of the Compose file.

After startup, pull the models inside the container:

```bash
docker compose up -d ollama
docker compose exec ollama ollama pull llama3.2
docker compose exec ollama ollama pull nomic-embed-text
docker compose exec ollama ollama list
```

If the application runs on the host, configure Ollama with `localhost`. If the application runs on the same Docker network, use `http://ollama:11434`. Do not use the host's `localhost` address inside container settings unless host access from containers has been explicitly configured.

Example `application-local.yml` connecting Spring AI to Ollama and pgvector:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/rag
    username: rag
    password: ${RAG_DB_PASSWORD:rag-local-only}
  ai:
    ollama:
      base-url: ${OLLAMA_BASE_URL:http://localhost:11434}
      chat:
        options:
          model: ${OLLAMA_CHAT_MODEL:llama3.2}
      embedding:
        options:
          model: ${OLLAMA_EMBEDDING_MODEL:nomic-embed-text}
    vectorstore:
      pgvector:
        initialize-schema: true
        dimensions: 768
        index-type: HNSW
        distance-type: COSINE_DISTANCE
```

In this example, `nomic-embed-text` typically produces 768-dimensional embeddings. Confirm the model's dimensions and actual settings before initializing the table. Locally run models may require downloading several gigabytes of data and consume significant RAM, VRAM, or CPU. Response speed also depends on model size, concurrent users, and hardware specs; succeeding on a single test request does not mean the server can handle production load.

## 5. Connecting to Remote Models

When using a remote model service, Spring AI sends requests over HTTPS to the provider's API. The example below uses the OpenAI starter and an embedding model with a default vector size of 1536 dimensions:

```yaml
spring:
  datasource:
    url: ${RAG_DATABASE_URL}
    username: ${RAG_DATABASE_USERNAME}
    password: ${RAG_DATABASE_PASSWORD}
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      chat:
        options:
          model: ${OPENAI_CHAT_MODEL}
      embedding:
        options:
          model: ${OPENAI_EMBEDDING_MODEL:text-embedding-3-small}
    vectorstore:
      pgvector:
        initialize-schema: false
        dimensions: 1536
        index-type: HNSW
        distance-type: COSINE_DISTANCE
```

Variables such as `OPENAI_API_KEY`, `OPENAI_CHAT_MODEL`, `RAG_DATABASE_URL`, and database credentials must be supplied via the runtime environment, a secret manager, or the deployment platform's security configuration. Never write real API keys into Git, Docker images, logs, or documentation. Grant only the necessary permissions and quotas to each environment's credentials.

For remote APIs, clearly identify the endpoint, model deployment or model ID, data processing region, rate limits, timeouts, and the provider's data retention policy. If using an organization-hosted OpenAI-compatible endpoint, configure `base-url` and provider-specific options according to the starter documentation.

## 6. Combining Local and Remote Services

Models and vector stores can be combined in various ways. For example, use Ollama for local embeddings paired with a remote chat model for higher generation quality; or use a remote embedding API while keeping PostgreSQL inside a private network. Each approach carries trade-offs:

| Combination | Benefits | Things to Verify |
|---|---|---|
| Local embeddings, remote chat | Content sent for embedding stays inside internal infrastructure; chat model leverages external service capabilities | Questions and retrieved chunks may still be sent to the chat provider; assess outbound data policies |
| Remote embeddings, local chat | Leverages embedding API while keeping answer generation on private infrastructure | Document text and questions are sent to the embedding provider; evaluate data transmission permissions |
| Remote vector store, local models | Reduces vector store operations while keeping inference inside the internal network | Connection security, data residency, latency, and store query costs |
| Fully local | Stronger network and data control; no external API dependency once models are pulled | Must manage hardware, capacity, model updates, backups, and concurrency yourself |

Do not change embedding models between ingestion and querying within the same collection. Document vectors and query vectors must be produced in the same compatible embedding space. When changing models or dimensions, re-embed existing data or create a new collection, verify results, and then switch queries to the new index.

If the application intentionally configures multiple providers, explicitly specify which `EmbeddingModel` is used by `VectorStore` and which `ChatModel` handles answer generation. Merely putting multiple starters on the classpath does not convey the application's intent; duplicate bean types can cause startup failures or connect to the wrong service.

## 7. Running the Application with Spring Profiles

Place local configuration in `application-local.yml` and remote service configuration in `application-remote.yml`, then activate the appropriate profile when starting the application. Example on PowerShell:

```powershell
$env:SPRING_PROFILES_ACTIVE = "local"
$env:RAG_DB_PASSWORD = "rag-local-only"
.\mvnw.cmd spring-boot:run
```

On Linux or macOS:

```bash
export SPRING_PROFILES_ACTIVE=local
export RAG_DB_PASSWORD=rag-local-only
./mvnw spring-boot:run
```

When running the `remote` profile, supply the corresponding environment variables for remote endpoints and credentials. The default password in the example is strictly for an isolated development machine; replace it with a proper secret and do not reuse it in shared environments. If the application runs inside Docker Compose, declare `SPRING_PROFILES_ACTIVE` and required variables in the deployment configuration, and use service names as hostnames for services sharing the network.

## 8. Verifying Connections from the Application

Check containers and external APIs before looking for bugs in source code:

```bash
docker compose ps
docker compose exec postgres pg_isready -U rag -d rag
docker compose exec ollama ollama list
curl http://localhost:11434/api/tags
```

Then start Spring Boot with the corresponding profile and inspect startup logs. With Actuator, you can enable the health endpoint to check the application and configured health indicators:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    health:
      show-details: never
```

A generic health endpoint does not prove the entire RAG pipeline works properly. Maintain an integration test running in a test environment to write a `Document`, search for it, and invoke the chat model. Vector store check example:

```java
@SpringBootTest
class VectorStoreConnectionTest {

    @Autowired
    private VectorStore vectorStore;

    @Test
    void canWriteAndSearchDocument() {
        Document document = new Document(
            "The refund process requires verifying the order ID.",
            Map.of("source_id", "environment-smoke-test")
        );

        vectorStore.add(List.of(document));

        List<Document> results = vectorStore.similaritySearch(
            SearchRequest.builder()
                .query("What information needs to be verified for a refund?")
                .topK(1)
                .build()
        );

        assertThat(results).isNotEmpty();
    }
}
```

This test simultaneously confirms the application can invoke the embedding model, write vectors to the store, and retrieve results. Use a dedicated test collection or database to avoid polluting shared data; clean up test records afterward if the environment must remain clean. You can add a separate smoke test for `ChatModel` to confirm credentials, endpoints, and the chat model work.

## 9. Troubleshooting Common Connection Errors

| Symptom | Possible Cause | How to Check and Resolve |
|---|---|---|
| Connection refused to PostgreSQL | Container not running, wrong port, or wrong hostname | Check `docker compose ps`, healthcheck, port mapping, and JDBC URL |
| App inside Docker cannot reach `localhost` | `localhost` refers to the app container itself | Use service hostnames such as `postgres` or `ollama` on the same network |
| Ollama reports model does not exist | Model not pulled or wrong model name in configuration | Run `ollama list`, pull the model, and check the exact configured name |
| Remote model API returns 401 or 403 | Invalid or expired API key, or insufficient permissions | Check the secret passed to the process, model permissions, and provider settings |
| Remote API returns 429 or timeout | Rate limit exceeded, service busy, or timeout too short | Limit concurrency, add backoff retries, and configure appropriate timeouts |
| Vector dimension mismatch error | pgvector configuration differs from embedding model dimensions | Confirm dimensions, use a compatible schema/collection, and re-embed if needed |
| Extension or vector table not found | Schema not initialized or migrations not run | Check database permissions, `vector` extension, and applied migrations |
| Poor retrieval quality after switching models | Document vectors and query vectors generated by different models | Align embedding models and re-index data |

When retrying, only auto-retry transient errors such as timeouts or rate limits according to the provider's policy. Do not infinitely retry authentication errors, misconfigurations, or invalid requests. Cap retry attempts, use backoff with jitter, and monitor error rates to avoid amplifying load during service incidents.

## 10. Preparing a Stable Deployment Environment

Docker Compose is well suited for reproducing development and testing environments. When deploying, manage the lifecycles of databases and model services separately: durable storage, backups and restores for vector data; controlled image updates; monitoring CPU, RAM, GPU, disk space, and connection counts; and configuring readiness probes, timeouts, and concurrency limits.

For remote vector stores, allow connections only from authorized application networks, enforce TLS, use per-environment authentication, and restrict access permissions. For remote models, clearly define allowed data types, endpoints and processing regions, provider log retention policies, cost budgets, and fallback handling when the service is unavailable. For local models, track model versions, checksums or download sources, hardware resources, and upgrade plans.

Do not enable automatic schema initialization or arbitrary schema alterations in production. Use reviewable migrations executed before releasing the application. Never include document contents, API keys, or credentials in diagnostic logs. Operational logs should identify which service failed, which model was called, response times, and request correlation IDs without exposing user data.

A development-ready Spring AI RAG environment must be able to start the vector store and model service, connect successfully from the application, write and retrieve a test document, and call the chat model. When transitioning to remote or production environments, re-verify endpoints, access controls, embedding dimensions, data policies, and operational limits against the exact target deployment configuration.
