# SQL Database and Cloud Service Integration Capabilities by Spring AI Version

Spring AI provides the `VectorStore` abstraction so applications can write `Document`s, search by similarity, and delete data without calling each provider's API directly. However, adapter capabilities are not identical. An SQL database can store vectors right alongside business data; a dedicated cloud service can provide its own vector indexes, filters, and scaling model.

When choosing where to store embeddings, consider three factors together: the Spring AI version, the database/service version or tier, and the features actually supported by the adapter. This article focuses on SQL and cloud service integrations in Spring AI 2.1.0, and outlines how to verify differences when a project uses another version.

## 1. How Does Spring AI Connect to Vector Stores?

Spring AI separates embedding generation from vector storage and retrieval:

- `EmbeddingModel` converts text into vectors.
- `Document` carries content, an identifier, and metadata.
- `VectorStore` writes, deletes, and searches `Document`s in the backend.
- `SearchRequest` holds query, `topK`, similarity threshold, and metadata filters.

`VectorStoreRetriever` is a read-only interface suitable for components that only retrieve data. `VectorStore` extends that interface and adds mutating operations. This separation helps restrict permissions per service.

~~~mermaid
flowchart TD
    A["DocumentReader / business source"] --> B["Document + metadata"]
    B --> C["EmbeddingModel"]
    C --> D["VectorStore"]
    D --> E["SQL database or cloud vector service"]
    F["Question"] --> G["EmbeddingModel"]
    G --> H["SearchRequest"]
    H --> D
    D --> I["Relevant Document list"]
~~~

Example using the common API:

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

public class KnowledgeSearchService {

    private final VectorStore vectorStore;

    public KnowledgeSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void index() {
        List<Document> documents = List.of(
                new Document(
                        "Database connection guide",
                        Map.of("category", "database", "language", "vi")),
                new Document(
                        "Application deployment process",
                        Map.of("category", "deployment", "language", "vi"))
        );

        vectorStore.add(documents);
    }

    public List<Document> search(String question) {
        SearchRequest request = SearchRequest.builder()
                .query(question)
                .topK(5)
                .filterExpression("language == 'vi'")
                .build();

        return vectorStore.similaritySearch(request);
    }
}
~~~

This snippet works across many adapters, yet dependencies, connection settings, schemas/indexes, metrics, and filter capabilities still depend on the backend. A shared API does not imply every data store provides the exact same feature set.

## 2. Integration Categories in Spring AI 2.1.0

Spring AI 2.1.0 documentation lists numerous `VectorStore` implementations. They can be grouped by deployment and data model:

| Category | Examples | Characteristics |
|---|---|---|
| Relational databases with vectors | PostgreSQL/PGvector, MariaDB Vector, Oracle AI Vector Search | Uses SQL, data governance, and access control within the database ecosystem |
| Distributed/NoSQL databases | Apache Cassandra, MongoDB Atlas, Redis | Stores vectors alongside each system's native data model |
| Search engines | Elasticsearch, OpenSearch, Azure AI Search, Typesense | Can combine vectors with full-text search or rich filtering |
| Dedicated vector services | Pinecone, Qdrant, Milvus, Weaviate | Focused on vector indexing and retrieval |
| Cloud vector object storage | AWS S3 Vector Store | Managed vector service backed by vector buckets |
| Prototyping/testing | `SimpleVectorStore` | Suitable for demos and tests; not designed for production |

Some services are offered as managed cloud offerings while also supporting self-hosted or hybrid deployment models. For instance, Redis can run on-premises or on Redis Cloud; OpenSearch can be self-managed or run as a managed service. Distinguish the Spring AI adapter from where the backend is hosted.

Spring AI 2.1.0 also notes Azure Cosmos DB as an external integration maintained by the Azure Cosmos DB team. Do not treat external modules as part of the core adapter roster without verifying their version and support channels.

## 3. SQL Databases with Vector Support

### PostgreSQL with pgvector

PGvector extends PostgreSQL with a vector data type, distance operators, and indexes for approximate search. It is a strong choice when a system already runs PostgreSQL and wants business data, metadata, and vectors on one platform.

Spring AI provides a dedicated `PgVectorStore`. Details on installing the extension, schemas, dimensions, HNSW/IVFFlat, and database privileges are covered in the PGvector lessons of this module.

When using managed PostgreSQL services, check whether your provider allows enabling the `pgvector` extension on your database version and region. Having a PostgreSQL endpoint does not guarantee the vector extension is pre-enabled.

### MariaDB Vector

MariaDB Vector is built into MariaDB 11.7 and later. It provides a vector type and vector indexes supporting cosine similarity and Euclidean distance. Spring AI 2.1.0 provides the starter:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-mariadb</artifactId>
</dependency>
~~~

Basic configuration:

~~~yaml
spring:
  datasource:
    url: jdbc:mariadb://localhost/knowledge
    username: vector_app
    password: "@@DB_PASSWORD@@"
  ai:
    vectorstore:
      mariadb:
        initialize-schema: false
        dimensions: 1536
        distance-type: COSINE
~~~

`initialize-schema` defaults to `false` in 2.1.0 documentation. Enable it only when the application is allowed to create schemas and the environment permits it. MariaDB Vector runs in MariaDB Server, Docker, and MariaDB SkySQL. When choosing a managed service, confirm the engine version and vector features available in your plan.

### Oracle Database AI Vector Search

Spring AI supports Oracle Database 23ai (23.4 and later) via `OracleVectorStore`. The adapter leverages Oracle's AI Vector Search capabilities, allowing vectors to live alongside existing relational tables and data.

Starter in Spring AI 2.1.0:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-oracle</artifactId>
</dependency>
~~~

Example configuration:

~~~yaml
spring:
  datasource:
    url: jdbc:oracle:thin:@//localhost:1521/knowledge
    username: vector_app
    password: "@@DB_PASSWORD@@"
  ai:
    vectorstore:
      oracle:
        initialize-schema: false
        dimensions: 1536
        index-type: HNSW
        distance-type: COSINE
~~~

The Oracle adapter supports index types such as `NONE`, `IVF`, and `HNSW`; metrics can include `COSINE`, `DOT`, `EUCLIDEAN`, `EUCLIDEAN_SQUARED`, and `MANHATTAN`. Exact capabilities depend on the Oracle Database release and index configuration.

### Quick Comparison of the SQL Group

| Criterion | PostgreSQL/PGvector | MariaDB Vector | Oracle AI Vector Search |
|---|---|---|---|
| Platform version | PostgreSQL with compatible `pgvector` | MariaDB 11.7+ | Oracle Database 23ai (23.4+) |
| Model | PostgreSQL extension | Native vector type and index in MariaDB | Built-in AI Vector Search in Oracle |
| Metrics | Cosine, L2, inner product depending on config | Cosine, Euclidean | Cosine, dot, Euclidean, and adapter-supported metrics |
| Spring AI integration | `PgVectorStore` | `MariaDBVectorStore` | `OracleVectorStore` |
| Best fit when | Operations are standardized on PostgreSQL | Already using MariaDB and wanting co-located vectors | Enterprise systems already running Oracle |
| Must verify | Extension, operator class, dimensions, index | Engine version, schema, index, and privileges | Database version, index type, dimensions, and privileges |

Database versions in this table reflect baseline requirements stated in adapter documentation. Consult each vendor's official compatibility matrix before deploying.

## 4. Non-Relational Databases That Can Be Managed as Services

Not every backend with a `VectorStore` adapter is a relational database. For instance, Apache Cassandra is a distributed wide-column database, whereas MongoDB Atlas is a document database.

Spring AI's Apache Cassandra Vector Store requires Cassandra 5.0-beta1 or newer per current documentation. It uses JVector for vector similarity search; Astra DB is a managed option. Starter:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-cassandra</artifactId>
</dependency>
~~~

Cassandra fits systems needing distribution, fault tolerance, and a wide-column data model. Do not classify Cassandra as relational SQL simply because applications access it via a driver or SQL-like query language.

MongoDB Atlas, Redis, Elasticsearch, and OpenSearch can also be consumed as cloud services. When comparing options, classify by data model and query capabilities, not merely whether a service exposes a cloud endpoint.

## 5. Cloud Vector and Search Services

### Azure AI Search

Azure AI Search is a managed search service on Azure supporting vector search alongside other search capabilities. Spring AI provides `AzureVectorStore`.

The adapter requires an Azure AI Search endpoint and credentials. Azure OpenAI can be used for embeddings, though matching providers is not mandatory: any compatible `EmbeddingModel` can be configured.

Spring AI 2.1.0 documentation uses the `spring-ai-azure-store` module for Azure Vector Store. Embedding model starters are declared separately. When using metadata filters, explicitly register the names and types of filterable metadata fields; adding new fields may require updating or re-ingesting documents.

Abbreviated configuration:

~~~yaml
spring:
  ai:
    vectorstore:
      azure:
        url: "@@AZURE_SEARCH_ENDPOINT@@"
        api-key: "@@AZURE_SEARCH_KEY@@"
        initialize-schema: false
        index-name: knowledge-index
~~~

Keyless authentication can be used when Azure identity and RBAC permissions are configured properly. In production, prefer managed identities or organization-approved authentication mechanisms over storing admin keys in configuration files.

### AWS S3 Vector Store

AWS S3 Vector Store provides vector buckets and vector indexes as a serverless vector storage service. Spring AI 2.1.0 provides the starter:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-s3</artifactId>
</dependency>
~~~

The adapter requires an `S3VectorsClient` configured with appropriate region and credentials. Primary properties include the vector bucket name and index name. The common API supports adding `Document`s and similarity search; metadata filters are translated into AWS SDK filter documents.

One operational difference warrants attention: filter-based deletion in S3 Vector Store lacks server-side filter-delete. The adapter pages through vectors (500 vectors per page per current docs) and evaluates the filter client-side. Consequently, filter-based deletion costs scale with the total number of vectors in the index rather than just matching records. For large indexes, consider deleting by ID or using an appropriate native workflow.

### Other Cloud Options

| Service | Model | When to Consider |
|---|---|---|
| Pinecone | Managed vector database service | Want a dedicated vector service without operating a cluster |
| MongoDB Atlas Vector Search | Managed document database | Business data already lives in MongoDB and needs co-located vector search |
| Redis Cloud | Managed Redis service | Need to combine vectors, data structures, and caching |
| OpenSearch Service | Managed search engine | Need lexical search, vector search, and search query capabilities together |
| Elasticsearch Cloud | Managed search engine | System already uses Elasticsearch and wants vector retrieval added |
| Astra DB | Managed Cassandra service | Want Cassandra's distributed model without self-managing a cluster |

Having an adapter does not mean every service feature is exposed through `VectorStore`. Consult the integration documentation for your exact Spring AI version alongside the provider's native API.

## 6. Spring AI Version Governs Dependencies and Integration Behavior

Spring AI evolves its modules, starters, and auto-configuration across versions. Never lift dependencies from older tutorials and combine them with a newer BOM.

In Spring AI 2.1.0, several starters follow naming patterns like:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-mariadb</artifactId>
</dependency>
~~~

Corresponding names include `spring-ai-starter-vector-store-oracle`, `spring-ai-starter-vector-store-pgvector`, `spring-ai-starter-vector-store-s3`, and `spring-ai-starter-vector-store-cassandra`. Meanwhile, Azure documentation currently references the `spring-ai-azure-store` module. Always use the exact artifact documented for the adapter in your project's Spring AI version.

Manage dependencies via the Spring AI BOM:

~~~xml
<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.ai</groupId>
            <artifactId>spring-ai-bom</artifactId>
            <version>@@SPRING_AI_VERSION@@</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
~~~

Then declare the corresponding starter without pinning an explicit version when the BOM manages it. Before upgrading, verify:

1. Whether artifact names changed between old and new versions.
2. Whether auto-configuration classes and property prefixes changed.
3. Whether constructors, builders, and native client APIs changed.
4. Whether default schema/index initialization behavior changed.
5. Whether metadata filters, upserts, and vector-input searches are supported in the new adapter.
6. Whether minimum server or cloud service versions changed.

Spring AI 2.1.0 moved many integrations to new starters and made certain schema initialization actions opt-in. Do not copy `initialize-schema=true` from old examples into production without evaluating DDL privileges and migration lifecycles.

## 7. A Shared API Does Not Guarantee Feature Parity

Common baseline operations:

| Capability | Meaning | What to Verify on the Adapter |
|---|---|---|
| `add` | Generates embeddings and inserts `Document`s | Batch size, IDs, duplicate write handling |
| `upsert` | Writes application-supplied vectors and replaces matching IDs if supported | Backend support, ID format, and semantics |
| `similaritySearch` | Searches using query text | Metric, `topK`, threshold, and score representation |
| Search by query embedding | Uses precomputed vectors | Supported only by certain adapters |
| Metadata filter | Filters by `Document` attributes | Data types, operators, and filter translation |
| Delete by ID | Deletes by list of IDs | Batch limits, deletion semantics |
| Delete by filter | Deletes by metadata expression | Server-side vs. client-side execution, performance |
| Native client | Accesses backend's native API | Client type and exposed custom operations |

`VectorStore` defines `getNativeClient()` returning an `Optional`. An adapter can expose the underlying client so the application can use capabilities not captured by the common abstraction. When native APIs are required, wrap them in a dedicated repository or adapter instead of letting business code depend directly on multiple vendor SDKs.

Never assume a method declared on the interface behaves with identical semantics across all backends. For example, filter-delete might execute server-side on one database while scanning records client-side on another service.

## 8. Choosing an SQL Database vs. a Cloud Vector Service?

| Criterion | SQL Database with Vectors | Cloud Vector/Search Service |
|---|---|---|
| Business data | Easily co-located near existing relational tables | Usually requires synchronization from primary data sources |
| Operations | Leverages existing DBAs, backups, and SQL monitoring | Provider manages part of the infrastructure |
| Scaling | Bounded by database and index scalability | Typically offers service-specific scaling mechanisms |
| Combined queries | Can combine SQL, joins, and database-level filters | Depends on search APIs and metadata filters |
| Latency | Advantageous when app and database share a network | Depends on region, network, and service tier |
| Cost | Priced by database, storage, compute, and indexes | Priced by storage, queries, capacity, or requests |
| Vendor lock-in | Tied to extensions and SQL dialects | Tied to APIs, schemas/indexes, and service offerings |
| Best fit | Existing SQL platform aiming to minimize system count | Need managed vector search or independent scaling |

Favor an SQL database when business data already lives in SQL, unified transactions/backups are important, and vector scale fits database capacity. Dedicated cloud vector services fit when you want to offload retrieval load from transactional systems, need independent scaling, or want provider-specific search features.

Do not decide based solely on dimensions or vector count. Benchmark on real data using the same embedding model, chunking, metadata, `topK`, and queries.

## 9. Version-Specific Integration Verification Process

Before committing to an adapter, verify in order:

1. **Lock Spring AI and Spring Boot versions.** Use a compatible BOM and branch-matched documentation.
2. **Verify the data platform.** Confirm database version, extensions, cluster setup, or cloud service tier.
3. **Verify artifacts.** Identify core modules, auto-configuration starters, and required drivers.
4. **Verify schemas/indexes.** Determine ownership, dimensions, metrics, and index types.
5. **Verify authentication.** Use secret managers, IAM, or provider identity mechanisms.
6. **Verify required APIs.** Check `add`, `upsert`, search, filters, deletes, and native client access.
7. **Run contract tests.** Execute the same test suite against the target backend covering writes, searches, filters, and deletes.
8. **Measure performance and cost.** Measure p95 latency, Recall@k, throughput, storage, network, and query cost.
9. **Plan migrations.** Define export/re-embed/reindex procedures, data validation, and rollback when switching backends.

A small integration test should verify that vectors have the expected dimensions, metadata is preserved, filters never leak out-of-scope records, and search results trace back to source `Document`s.

## 10. Limitations to Recognize

**MySQL or SQL Server do not automatically have adapters just because they use SQL.** Spring AI 2.1.0's `VectorStore` catalog includes PostgreSQL/PGvector, MariaDB, and Oracle integrations, but does not list a dedicated core adapter for MySQL or SQL Server. If your organization chooses those platforms, check native vector features for your database version and consider implementing a custom `VectorStore` or adopting a supported backend.

**MariaDB and MySQL are not the same product.** Spring AI's support for MariaDB Vector does not imply any MySQL version shares identical vector types, indexes, or driver behavior.

**Azure AI Search requires registering filterable metadata fields.** A key present in metadata is not necessarily filterable unless that field is declared with the right type in the index.

**Cloud services carry region and tier limits.** Vector capabilities, dimensions, index types, quotas, SLAs, and pricing can vary by region or service tier.

**Managed services do not eliminate security responsibilities.** Applications must still enforce least-privilege IAM, manage secrets, encrypt connections, isolate tenants, and govern what data is sent to the service.

**`SimpleVectorStore` is not for production.** It is a simple implementation for experimentation and demos; never treat it as proof that a system is ready for production load.

## 11. Selection and Implementation Checklist

- [ ] Locked compatible Spring AI and Spring Boot versions.
- [ ] Dependencies/starters sourced from version-matched docs and managed via BOM.
- [ ] Confirmed minimum required database or cloud service version.
- [ ] Aligned embedding model, dimensions, metric, and query/document compatibility.
- [ ] Verified schema/index initialization settings and object-creation privileges.
- [ ] Verified `add`, `upsert`, similarity search, filtering, and deletion capabilities.
- [ ] Tested supported filter operators and metadata data types.
- [ ] Identified when a native client or custom adapter is needed.
- [ ] Managed credentials via secret manager/IAM with zero secrets committed to source.
- [ ] Enforced server-side tenant isolation and filters across all retrieval paths.
- [ ] Benchmarked latency, recall, throughput, storage, and cost.
- [ ] Prepared backup, reindex, migration, and rollback strategies.
- [ ] Avoided using `SimpleVectorStore` as a production store.

Spring AI lets applications switch across multiple SQL databases and cloud vector services via `VectorStore`, yet each adapter brings its own version requirements and limits. Choosing the right integration starts with your Spring AI version, verifying real database/service capabilities, and validating the exact operations your application requires. When the common abstraction falls short, use the native client behind a clearly bounded integration layer so the rest of the application stays stable.

## References

- [Spring AI 2.1.0 — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI 2.1.0 — MariaDB Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/mariadb.html)
- [Spring AI 2.1.0 — Oracle AI Vector Search](https://docs.spring.io/spring-ai/reference/api/vectordbs/oracle.html)
- [Spring AI 2.1.0 — Azure AI Search](https://docs.spring.io/spring-ai/reference/api/vectordbs/azure.html)
- [Spring AI 2.1.0 — AWS S3 Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/s3-vector-store.html)
- [Spring AI 2.1.0 — Apache Cassandra Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/apache-cassandra.html)
- [Spring AI — Modules and Starters](https://docs.spring.io/spring-ai/reference/reference/modules.html)
