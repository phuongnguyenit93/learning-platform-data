# Limitations on Durability, Resources, and Production Suitability

SimpleVectorStore is a simple vector store in Spring AI that is useful for learning how to generate embeddings, experimenting with similarity search, and building prototypes with small datasets. Its straightforward usage lets learners focus on Document, EmbeddingModel, and VectorStore without setting up a separate vector database management system.

However, a vector store running inside the application process's memory has clear limitations regarding data lifecycle, RAM capacity, load and search times, sharing across multiple instances, and crash recovery workflows. Some versions of SimpleVectorStore support saving and loading data via JSON files, yet that operation remains a snapshot of the in-memory store; it does not turn SimpleVectorStore into a database with transactions, replication, distributed indexes, or complete operational backup mechanisms.

In the SPRING_AI_EMBEDDINGS_VECTOR_STORE module, understanding these limitations is essential for scoping SimpleVectorStore properly—learning, testing, and small experiments—while knowing when to move to a durable backend such as PostgreSQL with PGvector or a vector database suited to real production workloads.

## 1. How Does SimpleVectorStore Work?

SimpleVectorStore implements Spring AI's VectorStore abstraction. The application inserts Documents into the store; Document content is converted into embeddings via the configured EmbeddingModel; and the store retains the vectors alongside content and metadata for similarity search.

Basic flow:

1. Create an EmbeddingModel for the provider or model in use.
2. Create a SimpleVectorStore with that EmbeddingModel.
3. Prepare Documents consisting of content and metadata.
4. Call add to generate embeddings and insert documents into the store.
5. Call similaritySearch to find documents close to a query.
6. Read the content and metadata of the returned results.

Initialization and usage example:

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.SimpleVectorStore;
import org.springframework.ai.vectorstore.SearchRequest;

SimpleVectorStore vectorStore =
    SimpleVectorStore.builder(embeddingModel).build();

Document document = new Document(
    "Customers may request a refund within seven days.",
    Map.of(
        "source", "refund-policy",
        "language", "vi"
    )
);

vectorStore.add(List.of(document));

List<Document> results = vectorStore.similaritySearch(
    SearchRequest.builder()
        .query("How long do I have to get my money back?")
        .topK(5)
        .build()
);
~~~

This snippet illustrates the API of modern Spring AI versions; verify imports and method signatures against your project's BOM version. SimpleVectorStore is suitable for testing search flows, but running the example successfully does not prove the store satisfies durability or production load requirements.

## 2. Data Lifecycle Is Tied to Process Lifecycle

Because SimpleVectorStore stores data in application memory, data exists only for the lifetime of the object and the running process. When the application restarts, a container is replaced, or a server crashes, data in RAM is lost unless the application has a mechanism to reload it from external storage.

Common scenarios:

- Initial application startup: the store starts empty until documents are ingested.
- Process restart: RAM is recreated; without loading a snapshot or re-ingesting, the store is empty.
- Scaling out to multiple instances: each instance has its own memory space and may hold a different set of vectors.
- Container redeployment: ephemeral filesystems and RAM may be wiped depending on the deployment platform.
- Crash before saving a snapshot: changes since the latest snapshot may be lost.

This differs from a database with durable storage. A database manages data on persistent storage and provides recovery mechanisms by design. SimpleVectorStore does not automatically gain those guarantees simply by implementing the VectorStore interface.

## 3. File Save and Load Are Snapshots, Not a Database Mechanism

Some versions of SimpleVectorStore provide operations to save state to a JSON file and reload that state on startup. This approach is useful for demos, sample datasets, or development environments that need to retain a small set of vectors across runs.

Example using the File-based save/load API available in some versions:

~~~java
import java.io.File;

SimpleVectorStore vectorStore =
    SimpleVectorStore.builder(embeddingModel).build();

vectorStore.add(documents);
vectorStore.save(new File("data/simple-vector-store.json"));
~~~

On subsequent startup, the application creates the store and loads the snapshot:

~~~java
SimpleVectorStore vectorStore =
    SimpleVectorStore.builder(embeddingModel).build();

vectorStore.load(new File("data/simple-vector-store.json"));
~~~

Save/load API names and signatures can vary across Spring AI versions. Check the Javadoc or documentation for the exact version in use. The file path in the example is a relative path for demonstration; production requires explicitly configured storage locations.

Snapshot files come with limitations to account for:

- **No continuous persistence:** if save is called only on a schedule or at specific points, changes after the snapshot can be lost on a sudden process stop.
- **No end-to-end pipeline transactions:** generating embeddings, updating the file, and updating ingestion status may not execute within a single transaction.
- **No automatic multi-instance synchronization:** two instances may write separate snapshot files or overwrite each other if sharing one path without coordination.
- **Filesystem dependency:** files inside a container can disappear when the container is replaced unless backed by a persistent volume.
- **Requires backup and recovery management:** the application must track which snapshot is valid, how to detect corrupted files, and how to restore the latest good copy.
- **Serialization and deserialization overhead:** large files increase save/load time and disk consumption.

Do not equate having a JSON file with database backups or durability guarantees. A snapshot is a point-in-time capture of state; it requires dedicated operational procedures if used to retain data.

## 4. Risks When Multiple Instances Use SimpleVectorStore

Suppose an application runs three replicas after scaling out. Each replica initializes its own SimpleVectorStore:

~~~text
Replica A                 Replica B                 Replica C
SimpleVectorStore         SimpleVectorStore         SimpleVectorStore
Separate RAM              Separate RAM              Separate RAM
Vector set A              Vector set B              Vector set C
~~~

An ingestion request hitting replica A may update only A's store. A subsequent search request hitting replica B may not see the newly added document. Even if every replica loads a snapshot at startup, replicas can still drift out of sync over time.

A shared snapshot file does not automatically solve synchronization. If multiple instances read and write the file concurrently, the application must handle locking, conflicts, concurrent updates, integrity, and snapshot publication timing. Without explicit coordination, overwrites can occur or an instance may load stale state.

For systems requiring multiple replicas, vector data should reside in a shared backend with concurrent access support and durable storage. Each application instance then directs operations to the same data store rather than maintaining an independent in-memory copy.

## 5. Memory Grows with Vector Count and Dimensions

Every vector consumes memory proportional to its dimensionality. Using a simple estimate where each component is a 32-bit float, the raw vector data size is approximately:

\[
M_{\text{vectors}} \approx N \times D \times 4\ \text{bytes}
\]

Where:

- \(N\) is the number of stored vectors.
- \(D\) is the dimensionality of each vector.
- 4 bytes is the assumed size of a 32-bit float value.

Example with 1,536-dimensional embeddings:

| Vector Count | Estimated Raw Vector Size |
|---:|---:|
| 10,000 | About 58.6 MiB |
| 100,000 | About 585.9 MiB |
| 1,000,000 | About 5.72 GiB |

This covers only raw vectors under a float32 assumption, not an actual JVM heap forecast. Real memory usage also includes text content, metadata, maps, objects, collection structures, strings, memory management overhead, and temporary copies during processing. Internal representations can also vary across versions.

For instance, if each chunk also retains several kilobytes of content and metadata, the text portion can occupy substantial space alongside vectors. As chunk counts rise, GC must process more objects; startup, snapshot, and search times can also increase.

Therefore, do not determine vector count limits solely by multiplying dimensions by 4 bytes. Measure heap usage on representative data, plus headroom for peak load, batch ingestion, and other application components.

## 6. Search Cost Grows with Data Scale

SimpleVectorStore is designed to simplify storing and searching vectors in memory. Do not assume it has the same scalability or ANN indexing mechanisms as a dedicated vector database.

When search must compare a query against many stored vectors, the amount of work scales with both vector count and dimensionality. High-level complexity can be approximated as:

\[
T_{\text{search}} = O(N \times D)
\]

This is an estimation model for linear comparison across the vector set, not a guarantee about implementation details across all versions. Actual latency also depends on the metric, vector normalization, hardware, thread count, requested result count, and backend implementation.

As N grows, each query requires more computations. Under concurrent user queries, total CPU utilization and latency can climb rapidly. Keeping all vectors and content in RAM also bounds scale by a single process's memory.

Application-level mitigations such as capping corpus size, pre-filtering data before search, caching popular queries, or partitioning datasets can help in experiments. However, they do not turn SimpleVectorStore into a system with distributed indexing, replication, or horizontal scalability.

## 7. Ingestion and Embedding Generation Costs

SimpleVectorStore does not eliminate embedding generation costs. When adding Documents, the application still passes content through EmbeddingModel. If the model runs via an API, every ingestion or re-embedding pass can incur:

- Provider per-token or per-request fees.
- Network latency and rate limits.
- Retries when the provider fails or is overloaded.
- CPU/RAM resources when running a local model.
- Time spent storing vectors and metadata in memory.

If the application restarts and re-ingests all documents, embedding costs can recur repeatedly. You can reduce redundant re-embedding by storing source state, content hashes, and pipeline versions in a durable store, then processing only changed documents. However, ingestion state must remain consistent with the data actually present in the vector store.

If using snapshots to reload pre-computed vectors, ensure the snapshot is compatible with the embedding model and configuration in use. When changing models or dimensions, never assume old and new vectors share the same representation space.

## 8. Limitations on Updates, Deletes, and Data Consistency

An in-memory store may support add, delete, and similarity search operations, yet the application still has to manage the data lifecycle:

- When a source document changes, identify which chunks need regeneration.
- When a document is deleted, remove all corresponding chunks.
- When chunking changes, clean up obsolete chunks that no longer exist.
- When ingestion partially fails, track which chunks succeeded and which need retries.
- When saving a snapshot, ensure it reflects state either cleanly before or after an update batch.
- When running multiple instances, prevent data copies from diverging.

Do not rely on add to infer upsert or duplicate-ID overwrite behavior across all versions and backends. Verify the behavior of the implementation you are using. Data requiring exact synchronization needs a canonical data source and an update workflow capable of detection, retries, and reconciliation.

SimpleVectorStore does not replace a source data management system. Original documents, versions, content hashes, and ingestion status should be tracked explicitly so the vector store can be rebuilt whenever needed.

## 9. Operational and Observability Limitations

In production, a vector store must be operated as a critical data component. Beyond search latency, operations teams typically need:

- Backups and tested restore procedures.
- Monitoring of RAM usage, heap, GC, and startup time.
- Tracking vector count, chunk count, ingestion throughput, and error rates.
- Control over concurrent updates and replica consistency.
- Access control, tenant isolation, and data retention enforcement.
- Monitoring snapshot duration, file size, and reload status.
- Recovery plans when snapshot files are missing, corrupted, or incompatible.

SimpleVectorStore does not provide these operational capabilities out of the box. Applications can build some safeguards themselves, but once you have to implement locking, replication, backups, restores, partitioning, and indexing manually, the initial simplicity benefit no longer aligns with production demands.

## 10. When Is SimpleVectorStore Appropriate?

SimpleVectorStore fits scenarios with a small scope and simple data lifecycle:

- **Learning:** understanding how Documents are embedded and searched.
- **Demos:** showcasing a semantic search flow with a sample document set.
- **Unit or integration tests:** verifying processing logic over a small, reproducible dataset.
- **Prototypes:** validating query experience before selecting an operational backend.
- **Local experimentation:** developing features without spinning up a separate vector database.
- **Ephemeral datasets:** data that can be rebuilt from canonical sources and does not require high durability.

It can be used in a single-instance application with a small corpus, low load, and reloadable data. If data must survive restarts, you must add a snapshot mechanism and verify recovery; even then, the remaining limitations still apply.

## 11. When Should You Move to a Persistent Vector Store?

Evaluate another backend when one or more of the following requirements appear:

- Data must survive restarts and server failures with defined RPO/RTO targets.
- Multiple instances need to read and write the same vector dataset.
- Vector count or dimensionality drives process RAM usage too high.
- Search latency fails to meet targets as corpus size or concurrency grows.
- ANN indexing, efficient metadata filtering, or hybrid search is required.
- Transactions, backups, restores, replication, monitoring, and data governance are required.
- Tenant isolation or storage-layer access control is needed.
- Controlled, auditable data updates and deletions are required.

Selection examples:

| Need | Evaluation Direction |
|---|---|
| App already uses PostgreSQL and needs durable vector storage | PGvector |
| Needs a dedicated vector service with independent scalability | Vector database matching infrastructure |
| Needs to test embedding logic in a small test suite | SimpleVectorStore |
| Needs a local demo with reproducible data | SimpleVectorStore, optionally with snapshots |

No single backend is best for every system. Choose based on corpus scale, query load, filtering, durability requirements, operational expertise, and total cost.

## 12. Migrating from SimpleVectorStore to PGvector

When a prototype grows into a shared application, you can keep the VectorStore abstraction in services and swap the implementation to PGvectorStore. This reduces business logic coupling to store internals, though it does not automatically migrate data from SimpleVectorStore into the database.

A controlled migration workflow:

1. Identify canonical document sources and the current version of each source.
2. Export or read back content and metadata from SimpleVectorStore if your version and API permit; otherwise, re-ingest from canonical sources.
3. Verify the embedding model, dimensions, and similarity configuration.
4. Provision PostgreSQL, the PGvector extension, schemas, and access permissions.
5. Re-ingest Documents into PGvectorStore to generate vectors under the target configuration.
6. Reconcile source counts, chunk counts, metadata, and ingestion errors.
7. Run an evaluation query set to compare results, recall, precision, and latency.
8. Cut traffic over to the new backend after verification.
9. Retain a rollback plan until the system operates steadily.

If changing the embedding model during migration, regenerate embeddings for all searchable data using the new model. Never copy old vectors into a new schema assuming compatibility. Even when changing only the vector store while keeping the same model and content, still verify that both backends' metrics, filters, and rankings produce equivalent results.

## 13. Example Environment-Based Configuration

You can use Spring profiles to choose different implementations between development and shared environments. Conceptual example:

~~~java
@Configuration
public class VectorStoreConfiguration {

    @Bean
    @Profile("local")
    VectorStore localVectorStore(EmbeddingModel embeddingModel) {
        return SimpleVectorStore.builder(embeddingModel).build();
    }

    // PGvectorStore bean configured separately for the target deployment profile.
}
~~~

This illustrates separating configuration by profile; PGvectorStore initialization depends on your project's Spring AI dependencies and properties. Ensure only one matching VectorStore bean is active per environment, or qualify beans explicitly if the application intentionally uses multiple stores.

Never let the local profile be accidentally activated in production. Check active profiles, log the initialized VectorStore type, and verify connection settings before accepting traffic.

## 14. Pre-Selection Checklist for SimpleVectorStore

Before deciding to use SimpleVectorStore, answer these questions:

1. Can the data be completely rebuilt from canonical sources?
2. Is losing in-memory data on restart acceptable?
3. If using snapshots, who handles saving, backing up, verifying, and restoring the files?
4. Do snapshots live on durable storage or an ephemeral container filesystem?
5. Does the application run multiple replicas?
6. How much RAM do the vectors, dimensions, and chunk content require at peak load?
7. Do snapshot load times and search latency meet requirements?
8. Has concurrent query load been measured on production-like hardware?
9. Are metadata filters, ANN indexes, hybrid search, or storage-layer authorization required?
10. Are auditing, backups, restores, replication, or SLAs required?

If durability, multi-instance, capacity, and SLA questions carry strict requirements, evaluate a persistent vector store before deployment. Do not wait until processes run out of RAM or data is lost to redesign.

## 15. Practical Workflow for Evaluating Limits

A small benchmark can help pinpoint when SimpleVectorStore ceases to fit:

~~~mermaid
flowchart TD
    A["Define corpus and embedding model"] --> B["Create representative dataset"]
    B --> C["Measure RAM by vector count and content"]
    C --> D["Measure ingestion and startup time"]
    D --> E["Measure latency by topK and concurrency"]
    E --> F["Test restart and snapshot recovery"]
    F --> G["Test multiple instances and concurrent updates"]
    G --> H["Check durability, recall, and SLA"]
    H --> I{"Meets operational requirements?"}
    I -->|Yes| J["Keep within controlled small scope"]
    I -->|No| K["Evaluate PGvector or a vector database"]
~~~

When benchmarking, gradually increase vector count and concurrent queries rather than measuring only a few dozen documents. Record post-ingestion heap, GC pauses, snapshot duration, load time, and search latency percentiles. Use the same query set and embedding model when comparing against other backends.

For durability, test stopping the process at different points: before snapshot, after snapshot, and during updates. Verify what data can be recovered and what window of changes may be lost. For multiple instances, test writing on one instance and searching on another; without synchronization, results can diverge.

## 16. Adoption Principles

When using SimpleVectorStore, keep in mind:

1. SimpleVectorStore is a simple in-memory option suited for learning, demos, tests, and small prototypes.
2. Data in RAM is tied to the process lifecycle; restarts can lose data unless reloaded.
3. File save/load in supported versions is a snapshot mechanism, not a substitute for a transactional, durable database.
4. Multiple instances hold independent in-memory copies unless backed by a shared store.
5. RAM grows with vector count, dimensions, content, metadata, and JVM overhead.
6. Search and load times can degrade as the corpus grows; benchmark under realistic loads.
7. Repeated ingestion can incur embedding costs; use hashes and source status to avoid unnecessary regeneration.
8. Treat updates, deletions, snapshots, and recovery as a dedicated operational workflow.
9. When durability, horizontal scaling, ANN, backups, or operational controls are needed, evaluate PGvector or an appropriate vector database.
10. Keep business logic working through VectorStore so switching backends incurs reasonable refactoring cost.

SimpleVectorStore makes it fast to get started with vector search in Spring AI, but its scope should remain bounded by memory capacity and process lifecycle. Once data becomes an asset that must be protected, multiple instances need shared access, or load grows, move to a vector store with durable storage and operational mechanisms matching your system's requirements.
