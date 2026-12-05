# Comparing Results Between SimpleVectorStore and PGvector on the Same Dataset

In a Spring AI application, **VectorStore** provides a unified interface for adding documents, searching by similarity, and deleting data. However, two implementations conforming to this interface can still differ in ranking quality, response time, metadata filtering capabilities, data durability, and operational cost.

This hands-on practice builds a small dataset about Spring AI, embeddings, and semantic search, then loads the same documents into **SimpleVectorStore** and **PGvector**. Both stores share the same **EmbeddingModel**, chunking rules, metadata, cosine metric, queries, and topK parameters. You will measure retrieval results, latency, ingestion time, restart behavior, and scalability.

The goal is to learn how to construct a repeatable, explainable comparison. No single vector store wins in every scenario: SimpleVectorStore is suited for fast in-memory experimentation, whereas PGvector stores vectors inside PostgreSQL to leverage durable storage, SQL, indexes, and database operations.

## 1. Expected Outcomes

After completing this practice, you can:

- Initialize SimpleVectorStore and PGvector in the same Spring AI application.
- Load the same set of Documents into both stores using one EmbeddingModel.
- Run the same queries with identical topK, similarity threshold, and metadata filters.
- Compare result IDs and rankings, and compute Precision@K, Recall@K, and MRR against a relevance label set.
- Measure ingestion duration and query latency at different dataset sizes.
- Identify the effects of caching, warm-up, embedding APIs, distance metrics, and index types.
- Make an informed choice based on data, latency, durability, and operational requirements.

The final deliverable is an experimental results table recording configuration, document count, embedding model, query parameters, and test conditions. Do not pre-fill assumed measurements; numbers must come from your actual environment.

## 2. Understanding Both Stores Before Measuring

SimpleVectorStore is a simple implementation that stores vectors in the process's memory. It is useful for building prototypes, demonstrating RAG flows, writing tests, or verifying how the application calls VectorStore. In-memory data is tied to the process lifecycle; when the application stops, data may be lost unless you build your own persistence and reload mechanism.

PGvector is a PostgreSQL extension that provides a vector data type and vector search operators. Spring AI integrates PGvector via PgVectorStore, allowing embeddings to be stored alongside content and metadata in PostgreSQL tables. Data is managed by the database and can use backups, access controls, SQL, indexes, and standard PostgreSQL operations.

| Criterion | SimpleVectorStore | PGvector |
|---|---|---|
| Storage location | Application memory | PostgreSQL |
| Durability across restarts | Not by default; depends on extra persistence mechanisms | Yes, per PostgreSQL storage and backup policies |
| Search mechanism | Vector comparison in a simple implementation | PostgreSQL vector operators and query plans |
| Vector indexing | Not aimed at large-scale specialized index tuning | Supports indexes such as HNSW or IVFFlat depending on config and version |
| Metadata | Stored with Documents in memory | Stored in tables and combinable with filters and SQL |
| Data scaling | Bounded by process memory and resources | Leverages PostgreSQL resources, storage, and operations |
| Operational dependencies | Few infrastructure components | Requires PostgreSQL, connections, schema, backups, and monitoring |
| Suitable scenarios | Demos, learning, prototypes, small tests | Applications requiring durable storage, long-lived queries, and data governance |

The two stores may return different rankings even on identical data. Causes can include similarity/distance calculations, vector normalization, approximate indexing, thresholds, filters, metadata handling, or library version differences. Therefore, verify configuration before concluding which store retrieves better.

## 3. Designing a Fair Comparison

A comparison is only meaningful when input variables are controlled. In this lab, both stores must use:

1. The same source text corpus and data version.
2. The same cleaning pipeline, chunking, and ID generation rules.
3. The same EmbeddingModel, model name, vector dimensions, and embedding configuration.
4. The same metadata, metadata data types, and tenant scope.
5. The same cosine metric, topK, similarity threshold, and filters.
6. The same query set, relevance labels, and metric calculation formulas.
7. The same hardware conditions, load level, and warm-up procedure when measuring performance.

Do not swap embedding models between runs. If SimpleVectorStore uses one model while PGvector uses another, results no longer reflect differences between the two stores.

### Separating Retrieval Quality from Performance

Retrieval quality answers the question: do relevant documents appear in topK and at what rank? Performance answers the question: how long does the system take and how many resources does it consume to produce results?

These two aspects must be measured separately. One store might respond quickly yet rank poorly; another might rank well yet exhibit higher latency. Also distinguish:

- **End-to-end latency:** time from receiving a query until results return, including generating the query embedding and searching the store.
- **Store search latency:** time spent executing the vector search after the query embedding is ready. The VectorStore.similaritySearch interface typically performs query embedding as well, so the simple measurement below captures end-to-end latency of that call.

In the basic lab, measure end-to-end latency identically for both stores. For deeper analysis, instrument EmbeddingModel separately or use a deterministic test embedding model to separate vector generation time from search time.

### Choosing the Same Metric

Cosine similarity measures directional closeness between two vectors. PGvector expresses this measurement via the cosine distance operator. When comparing, configure PGvector with COSINE_DISTANCE and keep input vectors unchanged. Ranking by higher cosine similarity corresponds to lower cosine distance.

Do not compare PGvector distance numbers directly with SimpleVectorStore similarity scores as if they pointed in the same direction. When reporting scores, convert them to a common convention or compare only IDs and ranks in the first lab. similarityThreshold must also carry the same meaning and value per the Spring AI API version in use.

## 4. Preparing the Environment

You need Java and Spring Boot compatible with your project's Spring AI version, PostgreSQL with the PGvector extension installed, a working EmbeddingModel, and database connection credentials. The example below uses PostgreSQL 16 with the pgvector/pgvector image; you can pick another tag if your infrastructure standardizes on a different version.

### Starting PostgreSQL with PGvector

Create compose.yaml for the practice environment:

~~~yaml
services:
  postgres:
    image: pgvector/pgvector:pg16
    environment:
      POSTGRES_DB: vectors
      POSTGRES_USER: vector_user
      POSTGRES_PASSWORD: local_dev_password
    ports:
      - "5432:5432"
    volumes:
      - pgvector_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U vector_user -d vectors"]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  pgvector_data:
~~~

Start it:

~~~bash
docker compose up -d
~~~

Connect to the database and verify the extension:

~~~sql
CREATE EXTENSION IF NOT EXISTS vector;
SELECT extname, extversion
FROM pg_extension
WHERE extname = 'vector';
~~~

If the extension does not exist or cannot be created, check that the PostgreSQL image includes PGvector, verify extension-creation privileges, and confirm which database the application connects to. Spring AI's initializeSchema(true) can initialize the schema per configuration; database user privileges must still meet actual requirements.

### Declaring Dependencies

Use the Spring AI BOM with the same version as the application's starters. Core dependencies for the example using OpenAI EmbeddingModel and PGvector:

~~~xml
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

SimpleVectorStore belongs to Spring AI's vector store classes. If dependency packaging in your project's version does not place this class on the classpath, add the Spring AI module that provides SimpleVectorStore matching the BOM in use. Do not mix artifacts or APIs across different Spring AI versions.

### Configuring Connection and Embedding

Example application.yaml:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/vectors
    username: vector_user
    password: ${PGVECTOR_PASSWORD}
  ai:
    openai:
      api-key: ${OPENAI_API_KEY}
      embedding:
        options:
          model: text-embedding-3-small
~~~

Set PGVECTOR_PASSWORD and OPENAI_API_KEY in environment variables or your runtime secret store. Never commit API keys or passwords to the repository. The example uses text-embedding-3-small; if you change the model or dimension configuration, adjust the PGvector configuration accordingly.

## 5. Creating Two VectorStores Sharing One EmbeddingModel

In this experiment, initialize both stores in the same application so you can load and query them with the exact same dataset. Each store receives the same EmbeddingModel bean.

~~~java
import javax.sql.DataSource;

import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.SimpleVectorStore;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.pgvector.PgVectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;

@Configuration
public class VectorStoreComparisonConfig {

    @Bean("simpleVectorStore")
    SimpleVectorStore simpleVectorStore(EmbeddingModel embeddingModel) {
        return SimpleVectorStore.builder(embeddingModel).build();
    }

    @Bean("pgVectorStore")
    VectorStore pgVectorStore(
            DataSource dataSource,
            EmbeddingModel embeddingModel) {

        JdbcTemplate jdbcTemplate = new JdbcTemplate(dataSource);

        return PgVectorStore.builder(jdbcTemplate, embeddingModel)
                .dimensions(1536)
                .distanceType(PgVectorStore.PgDistanceType.COSINE_DISTANCE)
                .indexType(PgVectorStore.PgIndexType.HNSW)
                .initializeSchema(true)
                .build();
    }
}
~~~

This configuration illustrates Spring AI's builder API. Package names, enums, builder methods, and schema initialization must match the Spring AI version you are using. A size of 1536 is valid only when the embedding model actually returns 1536-dimensional vectors; do not copy this number if your model has a different dimensionality. If extensions or schemas are already managed by migrations, use your project's migration workflow and configure initialization accordingly.

When creating two beans of the same VectorStore type, inject with qualifiers to avoid ambiguous bean errors:

~~~java
public VectorStoreComparisonRunner(
        @Qualifier("simpleVectorStore") VectorStore simpleStore,
        @Qualifier("pgVectorStore") VectorStore pgVectorStore) {
    this.simpleStore = simpleStore;
    this.pgStore = pgVectorStore;
}
~~~

If the project enables PGvector auto-configuration, check the bean conditions for your Spring AI version so you do not create both an auto-configured bean and a manual bean. Choose one consistent configuration style for the lab environment.

## 6. Preparing the Same Dataset

Use a fixed set of documents so results are reproducible. Each document has a stable ID, Vietnamese content, category, and sourceId. The example below simulates an internal knowledge base about Spring AI:

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;

public final class LabDocuments {

    private LabDocuments() {
    }

    public static List<Document> create() {
        return List.of(
            new Document("doc-001",
                "Spring AI cung cấp EmbeddingModel để chuyển văn bản thành vector số. "
                + "Vector biểu diễn ngữ nghĩa của nội dung và được dùng trong tìm kiếm tương đồng.",
                Map.of("category", "embedding", "language", "vi", "sourceId", "embedding-intro")),
            new Document("doc-002",
                "VectorStore là abstraction lưu Document cùng embedding và metadata. "
                + "Ứng dụng có thể thêm tài liệu, tìm kiếm similarity và xóa theo ID.",
                Map.of("category", "vector-store", "language", "vi", "sourceId", "vector-store-intro")),
            new Document("doc-003",
                "PGvector là extension của PostgreSQL bổ sung kiểu vector, toán tử khoảng cách "
                + "và chỉ mục để tìm kiếm vector gần nhất trong cơ sở dữ liệu.",
                Map.of("category", "pgvector", "language", "vi", "sourceId", "pgvector-intro")),
            new Document("doc-004",
                "SimpleVectorStore là vector store đơn giản lưu dữ liệu trong bộ nhớ của ứng dụng. "
                + "Nó hữu ích cho demo, prototype và kiểm thử tập dữ liệu nhỏ.",
                Map.of("category", "simple-store", "language", "vi", "sourceId", "simple-store-intro")),
            new Document("doc-005",
                "Chunking chia tài liệu dài thành các đoạn nhỏ trước khi tạo embedding. "
                + "Kích thước chunk và overlap ảnh hưởng đến ngữ cảnh, số vector và chất lượng truy xuất.",
                Map.of("category", "chunking", "language", "vi", "sourceId", "chunking-guide")),
            new Document("doc-006",
                "Metadata filter giới hạn tìm kiếm theo thuộc tính như tenantId, category, "
                + "language hoặc sourceId trước khi trả về các kết quả phù hợp.",
                Map.of("category", "metadata", "language", "vi", "sourceId", "metadata-guide")),
            new Document("doc-007",
                "Recall at K đo tỷ lệ tài liệu liên quan xuất hiện trong K kết quả đầu. "
                + "Precision at K đo tỷ lệ kết quả đầu là tài liệu liên quan.",
                Map.of("category", "evaluation", "language", "vi", "sourceId", "retrieval-metrics")),
            new Document("doc-008",
                "MRR đo vị trí của kết quả liên quan đầu tiên. Nếu tài liệu phù hợp xuất hiện càng sớm, "
                + "giá trị reciprocal rank càng cao.",
                Map.of("category", "evaluation", "language", "vi", "sourceId", "mrr-guide")),
            new Document("doc-009",
                "Chỉ mục HNSW hỗ trợ tìm kiếm láng giềng gần đúng trên vector. "
                + "Cần cân bằng recall, độ trễ, dung lượng chỉ mục và chi phí xây dựng.",
                Map.of("category", "pgvector", "language", "vi", "sourceId", "hnsw-guide")),
            new Document("doc-010",
                "Khi tối ưu chi phí tìm kiếm, cần theo dõi số token embedding, số lần gọi model, "
                + "kích thước chunk, số vector lưu trữ và tài nguyên cơ sở dữ liệu.",
                Map.of("category", "cost", "language", "vi", "sourceId", "cost-guide"))
        );
    }
}
~~~

This small sample is used to verify the flow. When evaluating performance, scale up to 100, 1,000, 10,000, or more documents generated by deterministic rules. Do not use a tiny dataset to draw conclusions about scalability.

In production systems, documents are typically chunked through the same pipeline before entering both stores. Never let each store chunk independently in different ways. Every chunk must keep the same sourceId, chunkId, source version, and metadata so results can be reconciled.

## 7. Loading Data into Both Stores

Inject both stores and load the same list of Documents:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class VectorStoreComparisonRunner {

    private final VectorStore simpleStore;
    private final VectorStore pgStore;

    public VectorStoreComparisonRunner(
            @Qualifier("simpleVectorStore") VectorStore simpleStore,
            @Qualifier("pgVectorStore") VectorStore pgStore) {
        this.simpleStore = simpleStore;
        this.pgStore = pgVectorStore;
    }

    public void loadSameDataset(List<Document> documents) {
        simpleStore.add(documents);
        pgStore.add(documents);
    }
}
~~~

VectorStore's add method usually generates embeddings before persisting data. Consequently, application-level ingestion timing can include embedding model calls, data transfer, and storage writes. If your goal is to compare raw vector write speed alone, measure stages separately or use a test EmbeddingModel with constant response time.

Each run should use a clean data state or a distinct versioned ID set. Avoid loading the same IDs repeatedly when you do not know whether the backend performs upserts or creates duplicate rows. With PGvector, check the table name and schema to know exactly where test data is written. With SimpleVectorStore, create a fresh instance or reload data using the same procedure.

To ensure both stores receive identical data, record document count, ID list, and content hashes before loading. After loading, verify the row count in PGvector and item count in SimpleVectorStore via appropriate APIs or inspection tools.

## 8. Running Identical Queries and Filters

Create a shared query with identical topK and similarity threshold:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

public List<Document> search(
        VectorStore store,
        String query,
        int topK) {

    SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(topK)
            .similarityThreshold(0.0)
            .build();

    return store.similaritySearch(request);
}
~~~

Run the same question against both stores:

~~~java
String query = "Làm thế nào lưu trữ vector embedding trong PostgreSQL?";

List<Document> simpleResults = search(simpleStore, query, 5);
List<Document> pgResults = search(pgStore, query, 5);
~~~

Compare the ordered lists of IDs:

~~~java
static List<String> ids(List<Document> documents) {
    return documents.stream()
            .map(Document::getId)
            .toList();
}

System.out.println("SimpleVectorStore: " + ids(simpleResults));
System.out.println("PGvector: " + ids(pgResults));
~~~

Do not look only at printed text snippets. IDs identify exactly which document was returned, avoiding confusion when two documents have similar text. Record the rank of each ID to compute MRR and compare ordering.

### Testing Metadata Filters

Add a filter to search only Vietnamese documents:

~~~java
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

Filter.Expression filter = new FilterExpressionBuilder()
        .eq("language", "vi")
        .build();

SearchRequest filteredRequest = SearchRequest.builder()
        .query(query)
        .topK(5)
        .similarityThreshold(0.0)
        .filterExpression(filter)
        .build();

List<Document> simpleFiltered =
        simpleStore.similaritySearch(filteredRequest);
List<Document> pgFiltered =
        pgStore.similaritySearch(filteredRequest);
~~~

Ensure the filter is supported by both implementations in your Spring AI version. Metadata data types must be consistent; for instance, language must be a string in both stores. If one backend does not support the expression or operator in use, document that limitation and pick a common expression supported by both. Never drop the filter on one store and compare it against the filtered other store.

For multi-tenant data, add tenantId to metadata and filter on every query. Run a query with a different tenant to verify no out-of-scope data is returned. This is a correctness and data-isolation check, not a performance metric.

## 9. Evaluating Result Quality

To measure quality, you need a relevance label set independent of either store's output. Labels are assigned manually or through an agreed evaluation process before running tests.

Example query and relevance label set for the dataset above:

| Query | Expected Relevant Documents |
|---|---|
| Storing embedding vectors with PostgreSQL | doc-003, doc-009 |
| Splitting long documents into passages before embedding | doc-005 |
| Evaluating top-K search quality | doc-007, doc-008 |
| Simple in-memory vector storage for demos | doc-004 |

The labels above fit only this illustrative dataset. For a real knowledge base, build a diverse question set and have domain experts label relevant documents. A single query can have multiple relevant documents, and labels must remain fixed during comparison.

### Precision@K and Recall@K

Suppose R is the set of labeled relevant IDs, and A is the set of IDs returned in the top K positions:

Precision@K = |A ∩ R| / K

Recall@K = |A ∩ R| / |R|

Precision@K shows what fraction of top results are relevant documents. Recall@K shows what fraction of all relevant documents were found. When fewer than K results are returned, define the Precision convention clearly; in this lab, keep K fixed and note cases where a backend returns fewer than K items.

### Mean Reciprocal Rank

MRR measures the position of the first relevant document. For a single query, reciprocal rank is 1/r, where r is the rank of the first relevant document. If no relevant document appears, the value is 0. MRR is the average reciprocal rank across the entire query set.

This metric is useful when the application needs a correct result early—such as a UI displaying only the first few snippets.

### Simple Recall@K Helper Function

~~~java
static double recallAtK(
        List<String> retrievedIds,
        java.util.Set<String> relevantIds,
        int k) {

    if (relevantIds.isEmpty()) {
        return 0.0;
    }

    long hits = retrievedIds.stream()
            .limit(k)
            .filter(relevantIds::contains)
            .distinct()
            .count();

    return (double) hits / relevantIds.size();
}
~~~

You can write Precision@K and reciprocal rank functions in the same style. Ensure duplicate IDs are removed before counting and never derive labels from either store's own output.

TopK results from the two stores may differ in order while containing the same relevant documents. In that case, Recall@K may be equal while MRR differs. Evaluation metrics should therefore reflect how the product consumes results.

## 10. Measuring Ingestion Time and Query Latency

### Measuring Ingestion Time

Measure elapsed time from before calling add until the call completes:

~~~java
long start = System.nanoTime();
store.add(documents);
long elapsedNanos = System.nanoTime() - start;

double elapsedMillis = elapsedNanos / 1_000_000.0;
~~~

State clearly that the measurement includes embedding, data transfer, and storage writes. If using a remote embedding API, network time and rate limits can dominate the result. Measure embedding time separately if you need to identify the bottleneck.

### Measuring Query Latency

~~~java
static long measureQueryNanos(
        VectorStore store,
        SearchRequest request) {

    long start = System.nanoTime();
    store.similaritySearch(request);
    return System.nanoTime() - start;
}
~~~

Run several warm-up iterations before collecting measurements. Then run multiple iterations on the same query, record each sample, and compute p50 and p95. Never take only the first run, as it can include connection setup, class loading, connection pool creation, or cold caches.

~~~java
static double percentileMillis(
        List<Long> samplesNanos,
        double percentile) {

    if (samplesNanos.isEmpty()) {
        throw new IllegalArgumentException("No samples");
    }

    List<Long> sorted = samplesNanos.stream().sorted().toList();
    int index = (int) Math.ceil(percentile * sorted.size()) - 1;
    index = Math.max(0, Math.min(index, sorted.size() - 1));
    return sorted.get(index) / 1_000_000.0;
}
~~~

Example measurement harness:

~~~java
int warmupRuns = 10;
int measuredRuns = 100;

for (int i = 0; i < warmupRuns; i++) {
    store.similaritySearch(request);
}

List<Long> samples = new java.util.ArrayList<>();
for (int i = 0; i < measuredRuns; i++) {
    samples.add(measureQueryNanos(store, request));
}

double p50 = percentileMillis(samples, 0.50);
double p95 = percentileMillis(samples, 0.95);
~~~

Run the same number of iterations for both stores. Alternate execution order across rounds or interleave SimpleVectorStore and PGvector so one store is not always measured with a warm cache while the other suffers cold conditions. Record machine specs, CPU, RAM, dataset size, database state, and concurrency level.

### Measurements to Collect

| Group | Metric | Meaning |
|---|---|---|
| Ingestion | Total duration, docs/sec, batch errors | Cost of loading data into the store |
| Querying | p50, p95, queries/sec | Typical latency and tail latency |
| Quality | Precision@K, Recall@K, MRR | Relevance and result ranking |
| Resources | Heap, CPU, RAM, table and index size | Storage and compute cost |
| Durability | Post-restart results, backup restore | Ability to retain data |
| Operations | Connections, errors, index rebuild time, backups | Effort to maintain the system |

## 11. Scaling Data and Checking Indexes

With 10 documents, SimpleVectorStore can respond faster because the dataset is tiny and avoids database round-trips. That does not prove it suits hundreds of thousands or millions of vectors.

Run benchmarks at increasing scales, for example:

| Scale | Goal |
|---:|---|
| 100 documents | Verify flow and correctness |
| 1,000 documents | Observe initial cost growth |
| 10,000 documents | Begin seeing search and memory impact |
| 100,000 documents | Evaluate resource limits and index tuning |

Generate data from a fixed seed set using controlled content variations. Record the seed, count, text length, average chunk count, and vector dimensions. If generated data merely repeats one text with different IDs, quality metrics will not represent a real knowledge base.

PGvector can use HNSW or IVFFlat indexes depending on requirements and configuration. Approximate indexes usually trade a bit of recall for lower latency or search cost. Therefore, when enabling indexes, measure both quality and performance. To establish a baseline, compare against exact search when supported by the backend, then enable the index and observe changes.

Do not conclude HNSW is better from a single query. Test multiple queries, multiple topK values, multiple dataset sizes, and appropriate index parameters. Record index build time, index size, and the impact of updates/deletes.

With PGvector, use EXPLAIN (ANALYZE, BUFFERS) on the corresponding query when diagnosing execution plans. Verify whether PostgreSQL uses the expected index or performs a sequential scan. The planner may choose a sequential scan when the table is small or statistics show it is cheaper; that is not necessarily a bug.

## 12. Verifying Durability After Restart

Durability is a major difference between the two options. Run this test:

1. Load the same dataset into both stores.
2. Record a query and the result ID list from each store.
3. Stop the application.
4. Restart the application with the same configuration.
5. Re-run the query and record the results.

A newly created in-memory SimpleVectorStore typically no longer holds data from the previous instance. If the application saves and reloads data for SimpleVectorStore itself, note that mechanism in the results; that is extra application logic.

PGvector retains data in PostgreSQL across application restarts. Results still depend on the database volume, backup policy, migrations, schema, and not wiping data during testing. Inspect the database table directly and run queries after restart to confirm.

An additional test is backing up the database, restoring it into another environment, and re-running queries. This evaluates operational procedures rather than vector storage alone.

## 13. Experimental Results Table

Fill in measurements after running in the same environment. Record the embedding model and Spring AI version so others can reproduce your findings.

| Item | SimpleVectorStore | PGvector |
|---|---:|---:|
| Documents loaded |  |  |
| Embedding dimensions |  |  |
| Total load time (ms) |  |  |
| Docs loaded per second |  |  |
| Precision@5 |  |  |
| Recall@5 |  |  |
| MRR |  |  |
| Query latency p50 (ms) |  |  |
| Query latency p95 (ms) |  |  |
| Heap/memory or storage size |  |  |
| Post-restart results |  |  |
| Metadata filtering |  |  |

The environment description should also record:

- Java, Spring Boot, Spring AI, and PostgreSQL/PGvector versions.
- Embedding model and vector dimensionality.
- Distance metric, index type, topK, threshold, and filter expression.
- Number of queries, warm-up runs, measured runs, and concurrent load.
- CPU, RAM, disk, cache state, and connection pool settings.

Never compare measurements from two different machines or load conditions without stating the differences. If run on a personal laptop, label them as lab results and do not treat them as production performance guarantees.

## 14. Interpreting Results and Choosing a Solution

Common scenarios:

**SimpleVectorStore is faster on small datasets.** This is expected because there is no database connection or network overhead. Also check RAM usage, startup time, post-restart data, and behavior as vector count grows. For prototypes or small tests, this simplicity can be an advantage.

**PGvector is slower on the first run.** This can be due to connection establishment, schema initialization, extensions, data loading, or index building. Measure initialization, loading, and post-warm-up query latency separately to avoid conflating stages.

**PGvector becomes faster as data grows.** This can happen once vector indexes and database tuning are properly configured. Verify query plans, p95 latency, recall, and resource cost; an approximate index can lower latency while altering results.

**The two stores return different rankings.** Check the model, vector dimensions, metric, threshold, filters, input data, and index configuration. If everything matches, use a labeled query set to determine whether the difference affects product quality.

**Recall is low in both stores.** The problem may lie in the data, chunking, questions, embedding model, or metadata filters. Inspect whether chunks hold enough context, whether queries use the same concepts as documents, and whether thresholds filter out relevant hits.

**PGvector returns fewer results after enabling filters.** Verify metadata is present on every chunk, data types match, and the filter expression is supported. Try running without filters to separate data issues from filter issues.

**Post-restart results differ from pre-restart results.** Check data reloading, model changes, document version updates, index generations, and database updates. For SimpleVectorStore, verify whether the application actually reloads data at startup.

### Selection Criteria

Choose SimpleVectorStore when you need a simple environment to learn the API, test processing flows, build prototypes, or work with small datasets that do not require durable storage. It minimizes operational components and lets you focus on the embedding, chunking, and retrieval pipeline.

Choose PGvector when the application needs data to survive deployments, integrate with existing PostgreSQL infrastructure, and support backups, access controls, metadata, and indexing. Factor in the operational costs of database management, connections, schemas, migrations, storage, and monitoring.

In some systems, the two stores serve different environments: SimpleVectorStore for unit tests or demos, PGvector for staging and production. Sharing the VectorStore abstraction keeps calling code relatively consistent, but does not eliminate differences in performance, filtering, persistence, and backend characteristics. Always verify actual implementation behavior.

## 15. Common Errors and Troubleshooting

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Cannot connect to PostgreSQL | URL, credentials, port, or container not ready | Check healthcheck, JDBC URL, and connection logs |
| Vector type not found | Extension not installed or created in the target database | Query pg_extension and run CREATE EXTENSION |
| Dimension mismatch error | Vector column size differs from model output | Check dimensions in model and PGvector schema |
| Error creating index | PGvector version, privileges, or invalid index config | Check extension version, privileges, and index parameters |
| No results returned | High threshold, wrong filter, or data not loaded | Try a lower threshold, disable filter temporarily, and check row count |
| Large divergence between stores | Different model, metric, data, or approximate index | Reconcile configurations and input ID lists |
| SimpleVectorStore loses data | In-memory instance recreated after restart | Reload dataset or use a durable store where persistence is required |
| Highly variable latency | Embedding API, cold start, host load, or connection pool | Measure p50/p95, warm up, and isolate embedding duration |

Do not work around issues by blindly raising timeouts or lowering thresholds without identifying the root cause. Every configuration change should be logged so before-and-after results remain comparable.

## 16. Extension Exercises

1. Scale the dataset from 100 to 10,000 documents and chart p50/p95 against scale.
2. Compare PGvector exact search versus HNSW; record recall alongside latency.
3. Test topK values of 3, 5, and 10 and observe how Precision@K and Recall@K change.
4. Add tenantId, category, and language metadata; verify filtering across both stores.
5. Vary chunk size and overlap, then re-measure retrieval quality.
6. Benchmark with a deterministic test EmbeddingModel to isolate external embedding service variance.
7. Update and delete a sourceVersion, then verify old chunks no longer appear in search results.
8. Restart both the application and database, then evaluate the data recovery procedure.

## 17. Lab Completion Checklist

- [ ] Started PostgreSQL with PGvector and verified the extension works.
- [ ] Both VectorStores share the same EmbeddingModel and vector dimensions.
- [ ] Loaded identical documents, IDs, metadata, and source versions into both stores.
- [ ] Ran identical queries with the same topK, threshold, metric, and filters.
- [ ] Recorded result IDs in rank order.
- [ ] Computed Precision@K, Recall@K, and MRR from an independent relevance label set.
- [ ] Measured load time, p50, p95, and resource usage under documented conditions.
- [ ] Tested multiple data scales and recorded PGvector index settings.
- [ ] Verified post-restart results and recovery capability.
- [ ] Documented test limitations and rationale for choosing a store per environment.

## 18. Practice Conclusion

Comparing SimpleVectorStore and PGvector should start from an identical dataset, embedding model, metric, and query set. Evaluating result quality alongside performance and durability provides a much fuller picture than a single latency number.

SimpleVectorStore enables rapid experimentation with minimal infrastructure. PGvector fits scenarios requiring durable vector storage in PostgreSQL and managing data as part of an operational system. Experimental results on realistic data and load will guide the right choice for each stage of your Spring AI system.
