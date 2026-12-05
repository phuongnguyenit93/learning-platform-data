# Choose Starters for Embedding Models and Vector Stores

A semantic search application in Spring AI typically needs two groups of components: an embedding model and a place to store and retrieve vectors. Spring AI provides dedicated starters for each group so Spring Boot can auto-configure the required beans. Choosing the right starter helps the application start with a consistent configuration and makes it easy to swap providers as requirements evolve.

In the **SPRING_AI_EMBEDDINGS_VECTOR_STORE** module, the goal is to generate embeddings for content, store vectors alongside documents and metadata, and then search documents by semantic similarity. Therefore, you need to choose one starter for the embedding model and one starter for the vector store. The examples below use OpenAI as the embedding service and PostgreSQL with the PGvector extension as the vector store; if your system uses another provider, swap the corresponding model starter while keeping the same compatibility principles.

## 1. Understand the Role of Each Starter

Spring AI organizes integrations by responsibility. The model starter provides **EmbeddingModel** to convert text into vectors. The vector store starter provides **VectorStore** to add documents, store vectors, and find documents close to a query.

| Group | Role in the Application | Example Starter |
|---|---|---|
| Embedding model | Generates vectors from content and query strings | **spring-ai-starter-model-openai** |
| Local embedding model | Generates vectors using a local model service | **spring-ai-starter-model-ollama** |
| Vector store | Stores vectors, content, and metadata; performs similarity search | **spring-ai-starter-vector-store-pgvector** |

These two groups address distinct responsibilities. An embedding model does not provide durable vector storage on its own. Conversely, a vector store does not decide by itself which language model turns text into vectors; it needs a compatible **EmbeddingModel** to compute vectors for new data and for queries.

For a common setup using PostgreSQL, a solid starting choice is:

- **spring-ai-starter-model-openai** to generate embeddings via the OpenAI API.
- **spring-ai-starter-vector-store-pgvector** to store and search vectors in PostgreSQL through PGvector.

If your organization needs to run models on an internal network or private servers, consider the Ollama starter or another suitable provider. Verify the starter list in the exact Spring AI version your project uses; artifact names and configuration properties may change across release lines.

## 2. Choose the Embedding Model Before Choosing the Vector Configuration

The starter only provides the technical integration. Selecting a model must be driven by your data and application requirements.

### 2.1. Language and Data Type

Check whether the model handles the languages used by your users and documents well. If your knowledge base is primarily in Vietnamese, test Vietnamese queries with diacritics, abbreviations, product names, and domain terminology. A model that performs well on English data may not maintain the same quality on Vietnamese data.

Input format also affects the choice. Plain text documents, product descriptions, conversation transcripts, and text extracted from PDFs have different characteristics. Build a representative sample set before deciding on a model.

### 2.2. Quality, Latency, and Cost

Evaluate at least the following factors:

- Retrieval quality on real queries—for instance, whether the right document appears in the top-k results.
- Latency when generating an embedding for a single chunk and when processing batches.
- Rate limits, input size limits, and concurrency capabilities of the service.
- Cost per token, per request, or in server resources.
- Requirements around data residency, privacy, access control, and offline operation.

API-hosted models can reduce model infrastructure operations overhead, but they depend on network connectivity, service limits, and usage costs. Locally hosted models can give better control over the environment and data, but the organization must manage compute resources, model updates, monitoring, and capacity scaling.

### 2.3. Dimensions and Compatibility

Every embedding model produces vectors with a configured number of dimensions. The vector store must be configured to accept that exact dimension count. For example, **text-embedding-3-small** commonly produces 1536-dimensional vectors by default; verify the actual dimension count if your application overrides model options.

Do not mix vectors from two different models into the same search space merely because they share the same number of dimensions. Each model learns its own representation space. When changing the model or changing the dimension configuration, re-evaluate and typically re-generate embeddings for all stored data.

## 3. Choose the Right Vector Store

The vector store must satisfy how your application ingests data, filters metadata, runs searches, and operates in production.

| Criterion | Questions to Answer |
|---|---|
| Existing infrastructure | Is the application already running PostgreSQL, or does it require a new service? |
| Scale | How many documents and vectors are there, and what is the expected growth rate? |
| Search | Do you need approximate search, exact search, hybrid search, or multi-condition combinations? |
| Metadata | Do you need filtering by tenant, document type, language, timestamp, or access permissions? |
| Operations | Who manages backups, recovery, upgrades, indexing, and monitoring? |
| Cost | What is the total cost of storage, compute resources, queries, and operations? |

PGvector is a reasonable choice when the system already uses PostgreSQL and wants to store vectors alongside relational data in one platform. PostgreSQL provides transactions, administrative tooling, and familiar filtering capabilities; the PGvector extension adds the vector data type, distance metrics, and index types supporting approximate nearest neighbor search.

If vector search load is very high, requires specialized distributed architecture, or needs operational capabilities that your current PostgreSQL setup cannot meet, evaluate dedicated vector stores as well. Base the decision on benchmarks and real operational requirements rather than just feature checklists in product documentation.

## 4. Manage Spring AI Versions and Dependencies

Spring AI dependencies need to share a single release line compatible with the project's Spring Boot version. Use the Spring AI BOM to manage artifact versions instead of assigning individual versions to each starter. The BOM prevents accidentally mixing Spring AI modules from different release lines.

### 4.1. Declaring with Maven

Add the BOM to **dependencyManagement**, replacing **SPRING_AI_VERSION** with the Spring AI version you selected that is compatible with Spring Boot in your project:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>SPRING_AI_VERSION</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Then declare the starters you need:

~~~xml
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
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-jdbc</artifactId>
    </dependency>

    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
~~~

**spring-boot-starter-jdbc** provides Spring Boot's JDBC infrastructure and **DataSource** configuration. The PostgreSQL JDBC driver allows the application to connect to the database. If the project already includes the JDBC or JPA starter and the PostgreSQL driver through another dependency, inspect existing dependencies before adding these to avoid unnecessary duplication.

### 4.2. Declaring with Gradle

With Gradle, you can import the same BOM and declare the starters:

~~~groovy
dependencies {
    implementation platform("org.springframework.ai:spring-ai-bom:$springAiVersion")

    implementation "org.springframework.ai:spring-ai-starter-model-openai"
    implementation "org.springframework.ai:spring-ai-starter-vector-store-pgvector"

    implementation "org.springframework.boot:spring-boot-starter-jdbc"
    runtimeOnly "org.postgresql:postgresql"
}
~~~

Declare the **springAiVersion** variable in your Gradle build configuration or version catalog according to project conventions. Use one unified version for the BOM and check the Spring Boot compatibility matrix before upgrading.

### 4.3. When Switching Embedding Providers

If using Ollama instead of OpenAI, replace the model starter with:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-model-ollama</artifactId>
</dependency>
~~~

Keep the PGvector starter if you still use PostgreSQL as the vector store. Also update connection settings and the model name for the new provider. Do not add multiple model starters if the application only uses a single embedding provider.

When you genuinely need multiple embedding models—for example, a dedicated model for Vietnamese and another model for a different kind of data—explicitly configure which bean serves each flow. Check bean auto-configuration and bean selection mechanisms in your Spring AI version to avoid errors caused by multiple matching **EmbeddingModel** beans.

## 5. Application Configuration

After adding dependencies, configure authentication credentials for the embedding provider, the PostgreSQL connection, and vector store parameters.

The example below uses OpenAI with PGvector:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/knowledge
    username: knowledge_app

  ai:
    openai:
      embedding:
        options:
          model: text-embedding-3-small

    vectorstore:
      pgvector:
        dimensions: 1536
        distance-type: COSINE_DISTANCE
        index-type: HNSW
        initialize-schema: true
~~~

Put the API key in the **SPRING_AI_OPENAI_APIKEY** environment variable; put the PostgreSQL password in **SPRING_DATASOURCE_PASSWORD**. The API key variable name follows Spring Boot's environment variable binding rules, where hyphens in property names are stripped. Never commit real API keys or passwords to Git, shared config files, or logs.

A few notes when reading the configuration:

- **spring.ai.openai.embedding.options.model** selects the OpenAI embedding model.
- **spring.ai.vectorstore.pgvector.dimensions** must match the actual vector dimension count produced by the model.
- **distance-type** selects the distance metric used during search. Choose a metric aligned with how the model was trained and whether vectors are normalized.
- **index-type** selects the vector index type. HNSW is a common choice for approximate search; benchmark performance and recall on real data before finalizing.
- **initialize-schema** instructs Spring AI to initialize the storage schema when the application starts. Enable this convenience setting only in development or testing environments if operational policy allows.

Property names and options can differ across Spring AI versions. Cross-check configuration against the documentation of the exact version managed by your BOM, especially during upgrades.

## 6. Prepare PostgreSQL and PGvector

The PGvector starter does not replace preparing the database infrastructure. The runtime environment requires:

1. A PostgreSQL server version compatible with the PGvector version in use.
2. The PGvector extension installed on the server and enabled in the target database.
3. A database and an application user with permissions to connect, create or use the schema, and perform necessary data operations.
4. A JDBC connection properly configured in Spring Boot.

In development environments, you can use Docker to run a PostgreSQL image that bundles PGvector. In shared or production environments, align with the database operations team on extension installation, schema management, privilege grants, backups, and recovery.

Do not rely on the application auto-creating table structures on every production deployment. Manage schema changes through migration tools and your project's deployment pipeline. Enabling **initialize-schema** in production should be carefully weighed against database permissions and change-management policies.

## 7. Verify Auto-Configured Beans

When starters and configuration are valid, Spring Boot can auto-configure **EmbeddingModel** and **VectorStore**. The application can inject these abstractions into a service:

~~~java
@Service
public class KnowledgeSearchService {

    private final EmbeddingModel embeddingModel;
    private final VectorStore vectorStore;

    public KnowledgeSearchService(
            EmbeddingModel embeddingModel,
            VectorStore vectorStore) {
        this.embeddingModel = embeddingModel;
        this.vectorStore = vectorStore;
    }

    public float[] createEmbedding(String text) {
        return embeddingModel.embed(text);
    }

    public List<Document> search(String question) {
        return vectorStore.similaritySearch(
            SearchRequest.builder()
                .query(question)
                .topK(5)
                .build()
        );
    }
}
~~~

The snippet illustrates injecting the abstractions; the project needs the corresponding imports and dependencies. In a real application, you do not necessarily have to call **EmbeddingModel** directly in every service. **VectorStore** can use the configured embedding model to compute vectors when adding documents and when searching. Keeping a single unified embedding generation flow prevents documents from being stored with one model while queries are encoded with another.

After the application starts, check in order:

- **EmbeddingModel** is created and can process a test string.
- **VectorStore** is created and can connect to the database.
- A test document can be added to the store.
- A query can retrieve the matching document.
- Metadata and filter conditions work as expected against test data.

Do not stop at verifying that the application starts successfully. Database connection errors or embedding API errors may only surface when the first operation runs.

## 8. Common Configuration Errors

| Symptom | Possible Cause | How to Check |
|---|---|---|
| No **EmbeddingModel** bean | Missing model starter, misconfiguration, or auto-configuration not activated | Check dependencies, configuration conditions, and startup logs |
| No **VectorStore** bean | Missing vector store starter or missing backend configuration | Check PGvector starter, DataSource, and vector store properties |
| Embedding API call rejected | Missing, invalid, or unauthorized API key | Check environment variables and key permissions; avoid logging secrets |
| Cannot connect to PostgreSQL | Incorrect URL, username, password, driver, or network issue | Check JDBC URL, driver, access permissions, and database status |
| Vector dimension mismatch error | `dimensions` setting does not match vectors returned by the model | Verify the model, `dimensions` option, and vector store schema |
| Cannot initialize PGvector structure | Extension not installed or user lacks privileges | Check extension, schema, and database privileges |
| Multiple embedding model beans found | Multiple model starters on classpath or multiple custom beans declared | Select a bean explicitly via appropriate configuration or restrict active providers |

When errors occur, determine whether the issue belongs to the model layer, storage layer, or connection layer before changing dependencies. Adding multiple starters at once increases active auto-configurations and makes the root cause harder to isolate.

## 9. Starter Selection Workflow for a New Project

You can follow this sequence:

1. Determine the embedding source: cloud service or locally hosted model; check language support, quality, latency, limits, and cost.
2. Determine the vector store: choose PGvector if PostgreSQL meets scale and operational requirements; otherwise evaluate other backends.
3. Choose exactly one model starter for the primary flow and one vector store starter for the chosen backend.
4. Import the Spring AI BOM compatible with Spring Boot and let the BOM manage starter versions.
5. Configure access keys, DataSource, vector dimensions, and similarity distance metric.
6. Set up the development environment, add sample documents, and run test queries.
7. Evaluate top-k quality, latency, metadata filtering, and cost before promoting the configuration to production.

For applications using OpenAI and PostgreSQL, the **spring-ai-starter-model-openai** and **spring-ai-starter-vector-store-pgvector** pair is a clear starting point. When changing embedding providers, replace the model starter and corresponding configuration; when changing vector stores, replace the vector store starter and backend configuration. In both cases, ensure document vectors and query vectors belong to the same embedding space, and re-verify retrieval quality after the change.
