# Collection Model and Differences Between Qdrant and Milvus

Both Qdrant and Milvus organize vector search data into collections, but the internal structure of a collection differs between the two systems. Qdrant centers around points: each point has an ID, vector(s), and optional payload metadata. Milvus organizes collections by schema: each entity conforms to declared fields, typically including a primary key, vector field(s), and scalar fields. This difference affects metadata design, data partitioning, indexing, querying, and Spring AI integration.

Understanding the collection model helps you choose the right database for your data structure and workload. If you only see the shared "collection" name or the common VectorStore API, it is easy to assume the two systems can be swapped directly without changing schemas or operations. In practice, Spring AI unifies a subset of operations at the Java layer; specialized capabilities still depend on Qdrant or Milvus.

After this lesson, you will be able to:

- Explain collections, points, vectors, and payloads in Qdrant.
- Explain collections, schemas, entities, fields, partitions, shards, and segments in Milvus.
- Compare how the two systems model vectors and metadata.
- Distinguish partitions, shards, and segments in each architecture.
- Understand how indexes and filters affect search.
- Configure QdrantVectorStore or MilvusVectorStore in Spring AI.
- Choose the model that fits your data, queries, and operational requirements.

## 1. Collection as the Unit of Search Data Organization

A collection is a group of data that an application queries via vector similarity search. A collection typically defines or constrains vector configuration, distance metrics, schema, and how data is distributed.

A knowledge management application might create a knowledge_articles collection to store document chunks. Each chunk needs:

- Text content.
- An embedding vector generated from the content.
- A stable ID for updates or deletions.
- Metadata such as tenant, source, document type, version, and access permissions.

Both Qdrant and Milvus can store this information. The difference lies in how records are described and how attributes are managed.

~~~mermaid
flowchart TD
    A[Document / chunk] --> B[EmbeddingModel]
    B --> C[Vector]
    A --> D[ID and metadata]
    C --> E[Vector database]
    D --> E
    E --> F[Similarity search + filter]
    F --> G[Result documents]
    subgraph Q[Qdrant]
        E1[Collection]
        E2[Point = ID + vector(s) + payload]
        E1 --> E2
    end
    subgraph M[Milvus]
        M1[Collection]
        M2[Schema]
        M3[Entity = primary key + fields]
        M1 --> M2 --> M3
    end
    E -. data model .-> E1
    E -. data model .-> M1
~~~

Collections do not share the same physical structure across all vector databases. When designing, distinguish the application's logical concept from how the backend stores and queries data.

## 2. Qdrant Data Model

### 2.1. Collections and Points

In Qdrant, a collection is a named set of points that can be searched together. A point is the fundamental data unit, consisting of:

- id: the point identifier, which can be a 64-bit unsigned integer or a UUID.
- vector: one or more vectors configured in the collection.
- payload: structured metadata, which is optional.

A point represents a searchable object, such as a document chunk, a product, or an image. Qdrant does not require each point to contain the full original content; the payload can store the content directly or store only metadata and a reference to an external source.

Point example:

~~~json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "vector": [0.12, -0.31, 0.08, 0.44],
  "payload": {
    "tenant_id": "tenant-42",
    "source_id": "policy-001",
    "chunk_index": 3,
    "content": "Administrators can revoke access permissions..."
  }
}
~~~

This is an illustrative example using a four-dimensional vector. In a real application, the vector dimensions must match the collection configuration and the EmbeddingModel.

### 2.2. Vector Configuration at the Collection Level

When creating a collection, Qdrant specifies vector settings such as dimensions and distance metric. For a collection using a single unnamed vector, the configuration looks like:

~~~json
{
  "vectors": {
    "size": 768,
    "distance": "Cosine"
  }
}
~~~

Common metrics include:

- Cosine: compares vector direction; commonly used for text embeddings.
- Dot: dot product.
- Euclid: Euclidean distance.
- Manhattan: L1 distance.

Vectors within the same vector space must follow the configured dimensions and metric. Do not write vectors from a model with different dimensions into the same vector field simply because both are number arrays.

### 2.3. Named Vectors

Qdrant allows a single point to contain multiple named vectors. Each named vector can have its own dimensions, metric, and vector type. For example, a point can contain:

- text: dense vector from text content.
- image: dense vector from an image.
- text_sparse: sparse vector for lexical retrieval.

~~~json
{
  "vectors": {
    "text": {
      "size": 768,
      "distance": "Cosine"
    },
    "image": {
      "size": 1024,
      "distance": "Dot"
    }
  },
  "sparse_vectors": {
    "text_sparse": {}
  }
}
~~~

Named vectors are useful when an object has multiple representations. For instance, a product can have both a text vector and an image vector while sharing the same ID and descriptive payload. Qdrant also supports dense, sparse, and multivector types; each has its own configuration requirements and search behavior.

When querying a named vector, the request must specify which vector space to use. If a collection has multiple vectors and the application does not specify the right vector name, the query may not run against the intended representation.

### 2.4. Payload and Payload Index

A payload is metadata attached to a point. A payload can contain strings, numbers, booleans, arrays, and nested objects. Applications use payloads for filtering, display, or source tracing.

Example:

~~~json
{
  "tenant_id": "tenant-42",
  "document_type": "policy",
  "status": "published",
  "year": 2025,
  "tags": ["security", "access-control"]
}
~~~

Qdrant lets you create a payload index for each field used in filters. This index speeds up filtering and helps the query planner estimate how many points match a condition. You do not need to index every payload field: indexes increase memory usage, storage footprint, and update overhead. Prioritize fields that are filtered frequently and significantly narrow the result set.

Example of creating a payload index for tenant_id:

~~~json
{
  "field_name": "tenant_id",
  "field_schema": "keyword"
}
~~~

Payload filters and payload indexes are two distinct concepts. A filter is a query condition; an index is a structure that helps execute that condition more efficiently.

## 3. Milvus Data Model

### 3.1. Collections and Schemas

Milvus organizes collections by schema. You can think of a collection like a table: each entity is a row, and each field is a column. The schema defines the fields and data types that entities must follow.

A collection typically has:

- A primary key field to identify the entity.
- At least one vector field to perform vector search.
- Scalar fields to store metadata such as tenant, document type, status, or creation date.
- Optionally a JSON field or dynamic field if flexible metadata is needed.

Example logical schema for a document collection:

| Field | Data Type | Role |
|---|---|---|
| id | INT64 or VARCHAR | Primary key |
| embedding | FLOAT_VECTOR | Chunk embedding vector |
| tenant_id | VARCHAR | Logical partitioning and tenant filtering |
| source_id | VARCHAR | Reference to source document |
| chunk_index | INT64 | Position of chunk in document |
| status | VARCHAR | Document status |
| content | VARCHAR or TEXT depending on version | Chunk content if stored in Milvus |

Field types, length limits, and indexing capabilities must adhere to the deployed Milvus version. Do not copy an example schema while ignoring real data constraints.

### 3.2. Entities and Fields

An entity is a record in a collection. Unlike Qdrant's flexible payload, Milvus's schema-defined fields have predeclared names and data types. Every entity must satisfy the schema upon insertion.

This is advantageous when an application needs a stable data structure, explicit field types, and scalar indexes for frequent filter conditions. On the other hand, when adding new metadata fields, the development team needs to consider schema changes and migration processes.

### 3.3. Dynamic Fields and JSON Fields

Milvus supports dynamic fields to accept attributes not declared in the schema. When enabled, undefined fields are stored in an internal JSON field named $meta.

For example, suppose a schema only declares id and embedding, but an entity also has department and category. If dynamic fields are enabled, these attributes can be stored in $meta.

Dynamic fields fit optional metadata or attributes that vary by entity type. Important fields used frequently in filters should still be explicitly declared in the schema and given scalar indexes when appropriate.

A JSON field is a field explicitly declared in the schema. It fits cases where a group of attributes has a nested structure. Dynamic fields and JSON fields are not synonymous: dynamic fields automatically collect undeclared fields into $meta, whereas a JSON field is a specific field designed by the application.

## 4. Partitions, Shards, and Segments in Milvus

These three concepts serve different purposes and should not be used interchangeably.

### 4.1. Partition

A partition is a subset of data within a collection, sharing the same schema as the parent collection. An application can restrict a search/query to one or more partitions to narrow the search scope.

Milvus creates a default _default partition. If you do not manage partitions explicitly, entities are written to the default partition. With manual partitions, an application can split data by time, region, or business group. The number of manual partitions has version-specific limits; current documentation specifies a maximum of 1,024 partitions per collection.

A partition key lets you designate a scalar field so Milvus distributes entities across partitions based on the field's value. When a search filters on the partition key, Milvus can narrow down which partitions need to be queried. This is an option for multi-tenancy, though it does not replace access control checks at the application layer.

### 4.2. Shard

A shard is a horizontal slice used to distribute write streams and work across nodes. In Milvus, a shard is tied to a data input channel; increasing the number of shards can help leverage multiple Streaming Nodes and increase parallel write throughput.

A shard is not a data group that users select to filter like a partition. The number of shards is typically determined when creating a collection based on throughput, capacity, and deployment topology.

### 4.3. Segment

A segment is the internal data organization unit within a collection. Milvus has growing segments for incoming write data and sealed segments for closed historical data. When a growing segment reaches a threshold, data can be flushed/sealed, indexes are built, and the segment is handed off to Query Nodes to serve queries.

Segments are an internal lifecycle and operational detail. Applications normally do not design business metadata around segment IDs.

~~~mermaid
flowchart TD
    A[Database] --> B[Collection]
    B --> C[Schema: fields]
    B --> D[Partition A]
    B --> E[Partition B]
    D --> F[Entities]
    E --> G[Entities]
    F --> H[Growing / Sealed segments]
    G --> I[Growing / Sealed segments]
    B -. distributes ingest .-> J[Shards / channels]
~~~

Partitions organize and bound data scope; shards distribute load; segments handle internal storage, indexing, and querying.

## 5. Sharding and Replication in Qdrant

Qdrant distributes a collection's points across shards. When creating a collection, you can configure shard_number. In a cluster, shards are distributed across nodes. A replica is a copy of a shard to improve fault tolerance and potentially support read throughput.

Two parameters to distinguish:

- shard_number: the number of logical shards into which the collection is divided.
- replication_factor: the number of shard replicas maintained in the cluster.

A replication factor of 1 means no extra replicas. Increasing the replication factor increases required storage capacity. How changing the replication factor after collection creation behaves depends on the deployment: Qdrant Cloud provides automatic rebalancing/adjustment mechanisms, while self-hosted setups may require manual shard replica operations.

Qdrant uses Raft to synchronize cluster topology and collection structure. Enabling cluster mode does not automatically mean data is replicated; you must configure and verify shard placement, replicas, and cluster status.

For multi-tenancy, Qdrant can use payload filters, tenant payload indexes, or custom shard keys. Only use custom sharding when tenant characteristics and query patterns warrant it; creating dedicated shards for too many small tenants can increase management overhead.

## 6. Indexing and Search in Both Systems

### 6.1. Qdrant

Qdrant combines vector indexes with payload indexes:

- Vector indexes such as HNSW help find nearest neighbors.
- Payload indexes help execute filters on metadata.
- Sparse vector indexes serve sparse search.
- Quantization can reduce vector storage and search costs.

A collection does not necessarily index every point immediately. The optimizer may create segment indexes once data reaches a threshold. Consequently, certain counts such as points_count and indexed_vectors_count are approximate internal metrics and should not be used in place of an exact count API.

### 6.2. Milvus

Milvus lets you create vector indexes by vector type and metric. Common index types include FLAT, IVF_FLAT, IVF_SQ8, IVF_PQ, HNSW, and DISKANN, depending on the version and vector type. Milvus also supports scalar indexes to speed up filtering on non-vector fields.

After creating an index, the collection/partition must be loaded according to Milvus's mechanism before searching. Loading and distributing segments affect memory, query node resources, and query latency. Index builds, load/release, and compaction must be part of your operational plan.

### 6.3. Filters

Qdrant uses payload filters on keys in the payload. Milvus uses filter expressions on scalar fields, JSON fields, or dynamic fields. The two filter syntaxes are not identical, and the semantics of certain data types may differ.

Example logical condition:

    tenant_id = 'tenant-42' AND status = 'published'

In Qdrant, the condition is represented by a filter object with clauses such as must, should, and must_not. In Milvus, the condition is typically represented by a field expression, such as tenant_id == "tenant-42" and status == "published".

Never concatenate user input directly into a filter string. Tenant and access permissions must come from an authenticated server-side security context.

## 7. Comparing Collection Models

| Aspect | Qdrant | Milvus |
|---|---|---|
| Data unit | Point | Entity |
| Record structure | ID + vector(s) + optional payload | Primary key + schema-defined fields |
| Metadata | Flexible payload, supports nesting | Scalar fields, JSON field, or dynamic $meta |
| Vectors | One or more named vectors; dense, sparse, multivector | One or more vector fields declared in schema |
| Metric | Configured per vector space | Chosen to match vector field/index |
| Logical partitioning | Collection, payload filter, tenant index, or shard key | Partition and partition key |
| Data distribution | Collection shards and shard replicas | Shards/data channels, partitions, and segments |
| Metadata indexing | Per-field payload index | Scalar index and JSON indexing depending on field |
| Vector indexing | HNSW, sparse index, and quantization | FLAT, IVF, HNSW, DISKANN, and others depending on version |
| Query state | Search across collection, filter by payload | Collection/partition must be loaded; adjustable consistency level |
| Schema flexibility | Flexible payload, vector schema declared at collection level | Schema-first, with dynamic fields for changing metadata |

Both systems can serve semantic search and hybrid retrieval. The comparison table describes conceptual models; specific capabilities also depend on the server version, client, and Spring AI integration.

## 8. Spring AI Configuration Example with Qdrant

Spring AI provides a dedicated starter for Qdrant:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-qdrant</artifactId>
</dependency>
~~~

Configuration example:

~~~yaml
spring:
  ai:
    vectorstore:
      qdrant:
        host: localhost
        port: 6334
        collection-name: knowledge_chunks
        initialize-schema: false
~~~

Port 6334 is the gRPC port commonly used in Qdrant configurations. Verify the endpoint and TLS settings according to your deployment environment. You should create the collection in advance with appropriate dimensions, metric, and named vectors. If the collection does not exist yet, QdrantVectorStore may attempt to create it based on configured dimensions or the EmbeddingModel; the default similarity used in Spring AI guides is Cosine.

Spring AI's schema initialization must be enabled explicitly if you want the integration to create the collection. In production, manage collections via a separate migration/deployment step to control vector configuration and payload indexes.

## 9. Spring AI Configuration Example with Milvus

Spring AI provides a dedicated starter for Milvus:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-milvus</artifactId>
</dependency>
~~~

Configuration example:

~~~yaml
spring:
  ai:
    vectorstore:
      milvus:
        client:
          host: localhost
          port: 19530
          username: root
        databaseName: default
        collectionName: knowledge_chunks
        embeddingDimension: 1536
        indexType: IVF_FLAT
        metricType: COSINE
        initializeSchema: false
~~~

Port 19530 is Milvus's commonly used gRPC port. embeddingDimension must match the EmbeddingModel and the vector field in the schema. indexType and metricType must be compatible with the Milvus version, vector type, and query goals.

Schema initialization must also be enabled explicitly. If a collection has a custom schema with scalar fields, partitions, or multiple vector fields, create and manage the schema using the native Milvus client or an appropriate deployment process, then configure Spring AI to point to that collection.

## 10. Same VectorStore API, Different Backend Capabilities

At the Java layer, both integrations provide a VectorStore. Applications can share common basic operations:

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

public class KnowledgeService {

    private final VectorStore vectorStore;

    public KnowledgeService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void index(String sourceId, String tenantId, String text) {
        Document document = new Document(
            text,
            Map.of(
                "source_id", sourceId,
                "tenant_id", tenantId,
                "document_type", "policy"
            )
        );
        vectorStore.add(List.of(document));
    }

    public List<Document> search(String question) {
        SearchRequest request = SearchRequest.builder()
            .query(question)
            .topK(5)
            .filterExpression("tenant_id == 'tenant-42'")
            .build();

        return vectorStore.similaritySearch(request);
    }
}
~~~

The example uses tenant-42 for illustration. In a real application, the tenant must be retrieved from the security context; never hard-code it or accept a client-declared tenant.

The common API keeps business code from depending directly on database-specific request objects. However, a shared VectorStore does not automatically expose every native capability such as Qdrant named vectors, custom shard keys, Milvus partition keys, partition loading, or consistency levels.

When specific features are needed, Spring AI integrations may expose the native client via getNativeClient() depending on the implementation. Qdrant uses the Qdrant gRPC client; Milvus uses MilvusServiceClient. Place native operations behind a dedicated adapter so backend dependencies do not spread across services.

If the same application configures both QdrantVectorStore and MilvusVectorStore, name the beans or use @Qualifier to avoid injecting the wrong bean or encountering errors from multiple VectorStore beans.

## 11. Choosing Collections and Partitioning by Data

Do not mechanically create a separate collection for every document or every tenant. Every collection, partition, shard, and index carries management overhead.

### 11.1. When to Split Collections?

Split collections when datasets differ significantly in:

- Embedding model or dimensions.
- Metric or vector schema.
- Administrative permissions and data lifecycle.
- Workload, SLA, or retention policy.
- Required isolation level.

If datasets only differ in a few metadata attributes like tenant, status, or source type, filters or multi-tenancy mechanisms may be better suited than creating thousands of collections.

### 11.2. Qdrant

A single collection can hold points and payloads for many tenants. Use payload filters and payload indexes to scope queries. For specialized multi-tenant workloads, Qdrant also offers tenant indexes and custom sharding; evaluate tenant cardinality, isolation levels, and cluster deployment topology.

### 11.3. Milvus

A collection can use a scalar field as a partition key to group entities by tenant or another attribute. When a query filters by the partition key, Milvus can narrow the partition scope. Manual partitions work well for small, stable groups; do not create a separate partition per tenant if the number of tenants can grow very large.

A partition key is a search-scope optimization. The application must still verify access permissions and apply exact filters.

## 12. Consistency and Visibility of New Data

Milvus provides consistency levels including Strong, Bounded Staleness, Session, and Eventually. The current default is Bounded Staleness. Applications can select the appropriate level based on read-your-writes requirements and latency.

- Strong: prioritizes reading the latest data, usually with higher latency cost.
- Bounded Staleness: tolerates a bounded staleness window.
- Session: provides consistent guarantees within a session scope.
- Eventually: prioritizes performance and allows larger synchronization delays.

Do not assume that once an insert finishes, every query across every replica immediately sees the data with identical semantics. If the business requires read-after-write, specify the consistency level and test it on your Milvus version.

Qdrant has its own WAL, replica, and read/write consistency parameters. Do not map Milvus consistency names one-to-one to an equivalent Qdrant configuration. Read the semantics of each API and deployment.

## 13. Collection Design Workflow

Before creating a collection, follow these steps:

1. Identify the unit of search: document, chunk, product, or another object.
2. Choose stable IDs and update/delete rules.
3. Finalize the EmbeddingModel, dimensions, vector type, and metric.
4. List metadata needed for filtering, sorting, display, and authorization.
5. Choose Qdrant payload structure or Milvus schema fields.
6. Determine whether named vectors, multiple vector fields, or sparse vectors are needed.
7. Choose collection boundaries, partitions, shards, and replication based on workload.
8. Select vector indexes and metadata/scalar indexes.
9. Create the collection and verify the schema/indexes before large-scale ingestion.
10. Benchmark ingestion, search, filtering, updates, and deletes.
11. Verify backup, restore, migration, and tenant isolation.

A change in embedding model or dimensions usually requires a migration strategy. Qdrant can use a new named vector to run side-by-side within a collection if the schema permits; Milvus requires schema/index changes or creating a new collection depending on version capabilities. Never overwrite an existing field with new vectors when dimensions or metrics are incompatible.

## 14. Evaluating Qdrant and Milvus by Workload

No single system wins in every scenario. Run benchmarks with the same data, model, dimensions, filters, and query set.

| Criterion | Questions to Measure |
|---|---|
| Ingestion throughput | How many points/entities per second? |
| Search latency | What are p50/p95/p99 with realistic topK? |
| Recall@K | Does ANN find relevant documents as well as an exact baseline? |
| Filter performance | How do tenant, status, time, and multi-field filters affect performance? |
| Update/delete | Do upserts and deletions increase latency or build up a backlog? |
| Resource usage | RAM, CPU, disk, network, and index size? |
| Scale-out | Does adding nodes/shards improve throughput and latency? |
| Operations | How long do backup, restore, reindex, compaction, and upgrades take? |
| Isolation | Can one tenant's query read another tenant's data? |

With Qdrant, measure the impact of payload indexes, HNSW, quantization, shards, and replicas. With Milvus, measure vector/scalar indexes, partition keys, load state, segment compaction, and consistency levels. Compare final results against SLAs and operational costs, not just unfiltered query speed.

## 15. When to Choose Qdrant?

Qdrant is typically a good fit when:

- The data model naturally maps to points with vectors and payloads.
- A single point needs multiple named vectors, dense/sparse, or multivectors.
- Flexible metadata and payload filtering are central.
- You want to organize the cluster using collection shards and shard replicas.
- The application relies on Qdrant's vector search, payload filtering, and hybrid query capabilities.

Verify the number of named vectors, payload size, payload indexes, and sharding strategy before creating production collections.

## 16. When to Choose Milvus?

Milvus is typically a good fit when:

- Data has an explicit schema with primary key, vector field(s), and scalar fields.
- You need partition and partition key management to bound query scope.
- You want fine-grained control over vector indexes, scalar indexes, loading, and segment lifecycle.
- The workload requires a disaggregated compute/storage architecture with independent scaling of specialized nodes.
- The application needs selectable consistency levels based on read/write requirements.

Design schemas, shards, partitions, indexes, and load policies around your workload. These concepts directly impact resource consumption and latency.

## 17. Common Pitfalls

| Pitfall | Consequence | Mitigation |
|---|---|---|
| Assuming Qdrant and Milvus collections are identical | Wrong schema and migration design | Distinguish point/payload from entity/schema |
| Storing all metadata as dynamic fields | Important filters are hard to optimize or type-check | Declare frequently used fields in schema/indexes |
| Creating payload indexes for every key | Increased RAM, disk, and write overhead | Only index critical filter fields |
| Confusing partitions with shards | Data partitioning misses its intended goal | Partitions bound scope; shards distribute load |
| Treating segments as application-managed partitions | Improper interference with internal lifecycle | Understand growing/sealed segments as Milvus internals |
| Creating separate collections for every small tenant | Proliferation of objects and management overhead | Evaluate payload filters, tenant indexes, or partition keys |
| Mismatched dimensions and metrics | Insert/search failures or incorrect results | Lock down embedding profiles and vector schemas |
| Using indexes ill-suited for filters | Slow search or low recall | Benchmark vector and metadata/scalar indexes |
| Forgetting to load collections/partitions in Milvus | Search unavailable or returns no results | Manage load state as part of the lifecycle |
| Assuming VectorStore API exposes all native features | Cannot configure named vectors, partitions, or consistency | Use the native client behind an adapter |
| Assuming identical read-after-write behavior | Application misses newly written data | Verify consistency and replica semantics |
| Not testing tenant isolation | Risk of leaking data across tenants | Test search, query, update, and delete across tenants |

## Key Takeaways

- A Qdrant collection is a set of points; a point has an ID, vector or named vectors, and an optional payload.
- A Milvus collection is defined by a schema; an entity has a primary key, vector field(s), and scalar fields.
- Qdrant payloads are flexible; Milvus uses scalar/JSON fields or the dynamic $meta field.
- Qdrant named vectors enable multiple vector spaces on the same point; Milvus declares vector fields in the collection schema.
- In Milvus, partitions bound data scope, shards distribute write load, and segments are internal lifecycle/index units.
- In Qdrant, collection shards distribute points; the replication factor controls the number of shard copies.
- Both vector indexes and metadata/scalar indexes affect search and filtering.
- Spring AI provides QdrantVectorStore and MilvusVectorStore with a shared VectorStore API, though native features still differ.
- Choose a backend by benchmarking with the same workload while checking ingestion, filtering, consistency, scaling, and operations.

## References

- [Qdrant – Collections](https://qdrant.tech/documentation/manage-data/collections/): collections, vector configuration, named vectors, shards, and collection settings.
- [Qdrant – Points](https://qdrant.tech/documentation/manage-data/points/): point IDs, vectors, payloads, and upserts.
- [Qdrant – Payload](https://qdrant.tech/documentation/manage-data/payload/): metadata payloads and filtering.
- [Qdrant – Indexing](https://qdrant.tech/documentation/manage-data/indexing/): vector indexes and payload indexes.
- [Qdrant – Distributed Deployment](https://qdrant.tech/documentation/distributed_deployment/): shards, replication factor, and clusters.
- [Milvus – Schema Explained](https://milvus.io/docs/schema.md): collection schemas, primary keys, vector fields, and scalar fields.
- [Milvus – Create Collection](https://milvus.io/docs/create-collection.md): schemas, shard numbers, and collection properties.
- [Milvus – Manage Partitions](https://milvus.io/docs/manage-partitions.md): partitions and partition keys.
- [Milvus – Dynamic Field](https://milvus.io/docs/enable-dynamic-field.md): dynamic $meta field.
- [Milvus – Data Processing](https://milvus.io/docs/data_processing.md): growing/sealed segments and query flow.
- [Milvus – Consistency](https://milvus.io/docs/consistency.md): consistency levels.
- [Spring AI – Qdrant](https://docs.spring.io/spring-ai/reference/api/vectordbs/qdrant.html): QdrantVectorStore, starter, and configuration.
- [Spring AI – Milvus](https://docs.spring.io/spring-ai/reference/api/vectordbs/milvus.html): MilvusVectorStore, starter, and configuration.
