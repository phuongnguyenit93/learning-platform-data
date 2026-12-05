# Vector Type and Version Support Requirements Across Server, Driver, and Spring Data

**Vector** is a CQL data type that stores a sequence of values with a **fixed number of dimensions** in Apache Cassandra. It underpins embedding-based similarity search applications, such as finding documents semantically close to a query or finding products with similar features.

In the **SPRING_DATA_CASSANDRA** module, three layers must be distinguished: **Cassandra Server** must support the `vector` type and corresponding query capabilities; the **Java Driver** must encode/decode vector values over the CQL protocol; and **Spring Data Cassandra** must map Java types, entity metadata, and queries to the capabilities exposed by the two lower layers.

These three layers follow **different release schedules**. Installing a newer Spring Data release does not give an older Cassandra Server vector support; conversely, running Cassandra 5.0 does not guarantee that your current Java Driver or Spring Data Cassandra version includes vector mapping APIs.

> **Version scope of examples:** CQL examples assume **Apache Cassandra 5.0** with Storage-Attached Indexing (SAI). Java Driver examples use **4.17+**, and Spring Data entity examples use **Spring Data Cassandra 4.5+**. Certain dedicated repository vector search APIs are described separately for **Spring Data Cassandra 5.0+**. Before applying them, verify the actual versions across your entire application and cluster.

## 1. How Does `vector` Differ from `list`, `tuple`, and Regular Columns?

### 1.1. CQL Syntax

Cassandra 5.0 introduces:

```sql
vector<float, 3>
```

Where:

- `vector`: a fixed-length sequence value.
- `float`: element type, commonly used for embeddings and ANN search.
- `3`: **dimensionality**; every valid value in this column must contain exactly three elements.

Example creating a table with a 3-dimensional vector:

```sql
CREATE TABLE sdc_vector_lab.documents_by_id (
    id uuid PRIMARY KEY,
    title text,
    embedding vector<float, 3>
);
```

Sample data:

```sql
INSERT INTO sdc_vector_lab.documents_by_id (id, title, embedding)
VALUES (
    11111111-1111-1111-1111-111111111111,
    'Spring Data Cassandra',
    [0.90, 0.10, 0.00]
);
```

Square brackets `[...]` share **CQL literal syntax appearance with `list`**, yet the column's type remains **`vector<float, 3>`**, not `list<float>`.

### 1.2. Comparing Multi-Value Types

| CQL Type | Characteristics | Application Examples |
|---|---|---|
| `vector<float, 3>` | Exactly three elements; no null elements; stored as a single non-multi-cell value | Embeddings, points in vector space |
| `list<float>` | Variable-length collection following CQL collection rules | Scores or values that can be appended/removed |
| `tuple<float, float, float>` | Positional sequence of elements, potentially heterogeneous, with semantics distinct from vectors | Fixed-structure group of values |
| `blob` | Raw bytes with no vector semantics in CQL | Custom application-managed binary format |

Key properties of `vector` per Cassandra 5.0 documentation:

1. **Fixed length:** vector dimensionality is part of the column type. For `vector<float, 3>`, values with two or four elements are invalid.
2. **Non-null elements:** `[0.1, null, 0.3]` is invalid. Distinguish this from the **entire `embedding` column** being absent or null if schema and write operations allow it.
3. **Whole-value replacement:** you cannot update or read `embedding[1]` individually like a collection element. Writing a new vector replaces the entire vector.
4. **Single CQL value:** individual elements are not separate cells with independent TTLs or timestamps.
5. **Dimension cap:** Cassandra 5.0 documentation caps vectors at **8,192 dimensions**. Do not infer a safe production configuration solely from syntax limits: memory, row size, and indexing cost still must be measured.

CQL vectors can use other element types (e.g., `vector<int, 3>`), yet **vector search/ANN in Cassandra 5.0 targets `vector<float, N>`**. Being able to store an integer vector does not mean you can create an SAI ANN index and run similarity search on integer vectors in the same way.

### 1.3. Cassandra Does Not Generate Embeddings Automatically

An embedding is a numeric array produced by a model or algorithm in an application or service. Cassandra stores, searches, and ranks similarity between vectors; **it does not convert text into embeddings** simply because a table has a `vector` column.

Illustration:

```mermaid
flowchart LR
    A["Text / product"] --> B["Embedding model"]
    B --> C["N-dimensional float vector"]
    C --> D["Spring Data / Java driver"]
    D --> E["Cassandra vector column + SAI"]
    F["New query"] --> G["Same embedding model"]
    G --> H["N-dimensional query vector"]
    H --> D
    E --> I["ANN search: similar rows"]
    D --> I
```

If you store 768-dimensional vectors from model A and query with 1,536-dimensional vectors from model B, the query is incompatible with the column's fixed dimension. Even with matching 768 dimensions, two different models do not share the same embedding space, making similarity results meaningless.

## 2. Support Requirements by Server, Java Driver, and Spring Data

### 2.1. Capability Compatibility Matrix

| Component | Version Milestone | Relevant Capabilities and Limitations |
|---|---|---|
| **Apache Cassandra Server** | **3.x / 4.0 / 4.1** | Lacks Cassandra 5.0's native CQL `vector` type; `CREATE TABLE ... vector<...>` is unsupported |
| **Apache Cassandra Server** | **5.0** | Supports `vector`, vector search via SAI, and `ORDER BY ... ANN OF ...` syntax |
| **Java Driver 4.x** | **4.11–4.15** | Connects to compatible Cassandra versions for standard features, but **lacks vector types and codecs** |
| **Java Driver 4.x** | **4.16** | Introduces `vector` type, codec, and CQL parsing; initial `CqlVector` API |
| **Java Driver 4.x** | **4.17–4.18** | Enhanced `CqlVector`, including `CqlVector.newInstance(...)` factory and `Row.getVector(...)`; focused on `float` subtype |
| **Java Driver 4.x** | **4.19+** | Expanded vector codecs for additional subtypes via `TypeCodecs.vectorOf(...)`; check exact driver release |
| **Spring Data Cassandra** | **Before 4.5** | Lacks the `@VectorType` / `CassandraVector` APIs introduced in 4.5; do not assume entity vector mapping works |
| **Spring Data Cassandra** | **4.5+** | Supports `Vector` / `CqlVector` mapping; `@VectorType(dimensions = ...)` for vector metadata and schema generation |
| **Spring Data Cassandra** | **5.0+** | Adds documentation and **repository vector search** APIs such as `SearchResults<T>`, `Vector`, and nearest-vector queries |

**How to read this table:** a feature works only when **all participating layers support it**. For example, Cassandra 5.0 supports vectors, yet an application pinned to driver 4.15 fails to bind/decode `vector` via driver codecs. Spring Data 4.5 provides `@VectorType`, yet if the server is still 4.1, vector schema creation fails.

Milestones in this table come from Cassandra 5.0 documentation, Java Driver changelogs/upgrade guides, and Spring Data Cassandra Javadocs. For **stacks released after these milestones**, always consult release notes and dependency trees; never infer compatibility from a single library's major version.

### 2.2. Verifying the Three Actual Versions

**Server:** In `cqlsh`, run:

```sql
SELECT release_version FROM system.local;
```

In a multi-node cluster, `system.local` reflects **only the connected node**, not proof that every replica runs the same version. During a rolling upgrade, verify every node's version, schema agreement, and feature readiness before rolling out `vector` in applications.

**Driver:** Inspect the actual runtime dependencies, not just a version declared in one build file. In Maven/Gradle projects, check the resolved dependency tree and Spring Boot BOM constraints. Driver 4.x artifacts can come from different coordinates depending on stewardship era (e.g., `com.datastax.oss` vs. `org.apache.cassandra`), so verify the **exact groupId, artifactId, and resolved version**.

**Spring Data:** Check versions of both `spring-data-cassandra` and `spring-data-commons`. `org.springframework.data.domain.Vector` appears in Spring Data Commons 3.5, while `@VectorType` in Spring Data Cassandra is marked **since 4.5**. Do not force-bump only the driver or Spring Data inside a Spring Boot app without checking the framework's dependency matrix.

Pre-coding checklist:

1. Server supports `vector<float, N>` in the target schema.
2. Driver actually includes `CqlVector` and matching codecs.
3. Spring Data version provides the required mapper/annotations, or the application uses `CqlSession` directly.
4. All vectors match the schema's **dimension count and element type**.
5. If ANN search is needed, an **appropriate SAI index** exists and the query syntax is supported.
6. Connection settings, keyspace, datacenter, authentication, and consistency levels remain valid.

## 3. Distinguishing Vector Storage from ANN Search

**Storing vectors** only requires Cassandra to understand `vector` and the client to write/read values properly. **Similarity search** additionally requires an indexing mechanism, search algorithm, and dedicated CQL syntax.

| Need | Prerequisites | Example |
|---|---|---|
| Write a vector for an ID | Table has a `vector<float, N>` column | `INSERT ... embedding = [0.1, 0.2, 0.3]` |
| Read a vector by ID | Query supplies a valid `PRIMARY KEY` | `SELECT embedding WHERE id = ...` |
| Find rows with embeddings near a query vector | SAI vector index and ANN query | `ORDER BY embedding ANN OF [...] LIMIT 3` |
| Return similarity scores in results | Server-supported similarity function | `similarity_cosine(embedding, [...])` |
| Filter by another attribute alongside ANN | Matching CQL predicates and indexes | Verify combined predicate + ANN support for your schema |

**Lacking an SAI index** does not break `SELECT ... WHERE id = ...`, yet Cassandra rejects ANN searches lacking an access path. An SAI index on a regular `text` column does not substitute for an SAI index on the vector column.

Cassandra 5.0 uses **Approximate Nearest Neighbor (ANN)**: results are approximate based on the index and configuration, and may not match an exact brute-force nearest-neighbor scan across the entire dataset. Never guarantee that ANN ordering remains strictly invariant as data, indexes, and load change.

## 4. CQL Practice on Cassandra 5.0

### 4.1. Creating a Dedicated Lab Keyspace

This is a **single-node** example for learning syntax; never use this replication strategy for multi-datacenter production:

```sql
CREATE KEYSPACE IF NOT EXISTS sdc_vector_lab
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};
```

For real clusters, choose `NetworkTopologyStrategy` and replication factors matching your operational topology. This lab assumes `cqlsh` is connected, the account has schema creation permissions, and the Server supports vectors.

### 4.2. Creating a 3-Dimensional Vector Table

```sql
CREATE TABLE IF NOT EXISTS sdc_vector_lab.documents_by_id (
    id uuid PRIMARY KEY,
    title text,
    embedding vector<float, 3>
);
```

`id` is the **partition key**. `embedding` is a regular column holding a vector; it **does not alter token distribution** or become a clustering column. We choose `id` as the partition key so each document can still be read and updated directly by ID.

Three dimensions keep the lab easy to inspect. Production embeddings typically have hundreds to thousands of dimensions; dimensionality must match your chosen model and resource budget.

### 4.3. Inserting Three Sample Records

```sql
INSERT INTO sdc_vector_lab.documents_by_id (id, title, embedding)
VALUES (
    11111111-1111-1111-1111-111111111111,
    'Java and Spring Data',
    [0.90, 0.10, 0.00]
);

INSERT INTO sdc_vector_lab.documents_by_id (id, title, embedding)
VALUES (
    22222222-2222-2222-2222-222222222222,
    'CQL and Cassandra',
    [0.10, 0.90, 0.00]
);

INSERT INTO sdc_vector_lab.documents_by_id (id, title, embedding)
VALUES (
    33333333-3333-3333-3333-333333333333,
    'Repository and Driver',
    [0.80, 0.20, 0.00]
);
```

These vectors are **hand-picked** illustrative numbers, not real AI model embeddings. Do not assume they capture the actual semantic meaning of those titles.

Verify write and read by primary key:

```sql
SELECT id, title, embedding
FROM sdc_vector_lab.documents_by_id
WHERE id = 11111111-1111-1111-1111-111111111111;
```

The returned `embedding` contains the exact three elements from the `INSERT`.

### 4.4. Testing a Controlled Dimension Mismatch

The following statement is **invalid** because the value has only two elements while the schema requires three:

```sql
-- Error illustration: DO NOT run during a successful seed step.
INSERT INTO sdc_vector_lab.documents_by_id (id, title, embedding)
VALUES (
    44444444-4444-4444-4444-444444444444,
    'Wrong dimensions',
    [0.10, 0.20]
);
```

Similarly, `[0.10, null, 0.20]` is an invalid vector literal. At the API layer, validate vector dimensions, element values, and embedding model before binding to the driver so you can return clear business errors.

### 4.5. Creating an SAI Index for ANN

```sql
CREATE INDEX IF NOT EXISTS documents_embedding_ann
ON sdc_vector_lab.documents_by_id (embedding)
USING 'sai';
```

SAI indexes carry their own build, storage, write, and compaction costs. On populated production tables, index creation consumes substantial time and I/O; manage it through controlled schema migrations rather than auto-creating indexes on application startup.

### 4.6. Nearest-Neighbor Queries with ANN

```sql
SELECT id, title
FROM sdc_vector_lab.documents_by_id
ORDER BY embedding ANN OF [1.00, 0.00, 0.00]
LIMIT 2;
```

Cassandra uses ANN to find **two candidate rows close** to the query vector per index configuration. With these illustrative numbers, the first and third rows align closer to `[1, 0, 0]` than the second; never turn this into an absolute ordering guarantee across every ANN index or cluster.

Practical constraints of Cassandra 5.0 vector search include:

- The query vector must match the indexed column's **exact dimensionality**.
- `ORDER BY ... ANN OF ...` is a similarity search mechanism, not ordinary clustering-column `ORDER BY`.
- Cassandra documentation caps ANN query `LIMIT` at **1,000**; still request a small top-K suited to your UI or business use case.
- There is no symmetric "fetch **farthest**" query using the same syntax.
- Frequent overwrites or deletes of indexed vectors can affect vector search cost and performance.

### 4.7. Choosing a Similarity Function

SAI vector indexes support similarity function options such as:

| Function | Idea | Notes |
|---|---|---|
| `COSINE` | Compares direction between vectors | Often fits embeddings where vector angle matters |
| `DOT_PRODUCT` | Inner (dot) product | Vector magnitude also influences score; understand normalization |
| `EUCLIDEAN` | L2 distance | Accounts for magnitude and geometric distance |

Example specifying a similarity function when creating an index:

```sql
CREATE INDEX IF NOT EXISTS documents_embedding_dot
ON sdc_vector_lab.documents_by_id (embedding)
USING 'sai'
WITH OPTIONS = { 'similarity_function': 'DOT_PRODUCT' };
```

This is an **alternative index configuration for illustration**, not a requirement to create both alongside `documents_embedding_ann` above. On a real table, pick one index design matching your queries and check Cassandra's rules on multiple indexes per column before making changes.

You can retrieve the similarity score alongside results, for example:

```sql
SELECT id, title,
       similarity_cosine(embedding, [1.00, 0.00, 0.00]) AS score
FROM sdc_vector_lab.documents_by_id
ORDER BY embedding ANN OF [1.00, 0.00, 0.00]
LIMIT 2;
```

Ranking is determined by the ANN index. The `score` column here is the **value of the chosen cosine function**; do not assume every score function shares the same range or semantics. Evaluate search accuracy using real domain queries and labeled benchmarks.

## 5. Java Driver: Working with `CqlVector`

Starting in **Java Driver 4.16**, the driver understands CQL `vector`. From **4.17**, the `CqlVector` API was enhanced with the `newInstance` factory and `Row.getVector`. The following examples target **driver 4.17+** to avoid 4.16 API differences.

### 5.1. Creating and Binding a Vector with a Prepared Statement

Assume a `CqlSession` connected to the target cluster and keyspace:

```java
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.data.CqlVector;

public class DocumentVectorWriter {

    private final CqlSession session;
    private final PreparedStatement insert;

    public DocumentVectorWriter(CqlSession session) {
        this.session = session;
        this.insert = session.prepare("""
            INSERT INTO sdc_vector_lab.documents_by_id (id, title, embedding)
            VALUES (?, ?, ?)
            """);
    }

    public void save(UUID id, String title) {
        CqlVector<Float> embedding = CqlVector.newInstance(
            0.90f, 0.10f, 0.00f
        );

        session.execute(insert.bind(id, title, embedding));
    }
}
```

This example focuses on codec and parameter-binding syntax; real applications should receive embeddings from an embedding service after validating dimensionality rather than hardcoding constants.

**Do not pass `List<Float>` assuming it automatically equals `CqlVector<Float>` across all driver versions.** Bound Java types must match the codec for `vector<float, N>`. The driver maps CQL `vector` to `CqlVector` by default; using `float[]` requires additional codecs or explicit conversion.

### 5.2. Reading a Vector from a `Row`

```java
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.data.CqlVector;

public class DocumentVectorReader {

    private final CqlSession session;
    private final PreparedStatement select;

    public DocumentVectorReader(CqlSession session) {
        this.session = session;
        this.select = session.prepare("""
            SELECT embedding
            FROM sdc_vector_lab.documents_by_id
            WHERE id = ?
            """);
    }

    public CqlVector<Float> findEmbedding(UUID id) {
        Row row = session.execute(select.bind(id)).one();

        if (row == null) {
            return null;
        }

        return row.getVector("embedding", Float.class);
    }
}
```

Distinguish two situations:

- `row == null`: no row exists for that ID.
- `row != null` yet the `embedding` column is null: the row exists without an embedding; reading the vector may return `null` depending on API/codec.

Never run arithmetic operations on a vector before checking for `null` and verifying dimensionality.

### 5.3. Prepared ANN Queries

Once an SAI index exists, you can execute ANN CQL queries via `CqlSession`. For example:

```java
import java.util.List;
import java.util.stream.Collectors;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.data.CqlVector;

public class DocumentVectorSearch {

    private final CqlSession session;
    private final PreparedStatement search;

    public DocumentVectorSearch(CqlSession session) {
        this.session = session;
        this.search = session.prepare("""
            SELECT title FROM sdc_vector_lab.documents_by_id
            ORDER BY embedding ANN OF ?
            LIMIT 2
            """);
    }

    public List<String> near(float x, float y, float z) {
        CqlVector<Float> query = CqlVector.newInstance(x, y, z);

        return session.execute(search.bind(query))
                .all()
                .stream()
                .map(row -> row.getString("title"))
                .collect(Collectors.toList());
    }
}
```

Calling `.all()` is only reasonable for a **`LIMIT 2` example**. For larger result sets, evaluate paging, top-K bounds, and streaming consumption. Bind the query vector as a parameter rather than concatenating floats or user text directly into CQL strings.

### 5.4. Driver 4.19 and Subtypes Other Than `float`

In Java Driver 4.19, the codec API provides `TypeCodecs.vectorOf(int dimensions, TypeCodec<T> subtypeCodec)` / `vectorOf(VectorType, TypeCodec<T>)` to handle additional subtypes supported by both driver and Server.

Even so, **being able to store `vector<int, N>` is not the same as running ANN search on it**. For semantic search on Cassandra 5.0, start with `vector<float, N>` and verify product constraints thoroughly before adopting other subtypes.

## 6. Spring Data Cassandra 4.5+: Mapping Vector Entities

### 6.1. Using Spring Data's `Vector` Type

Spring Data Cassandra 4.5 supports mapping `org.springframework.data.domain.Vector` and `CqlVector`. `@VectorType` in `org.springframework.data.cassandra.core.mapping` declares dimensionality and subtype; Spring Data documentation emphasizes that this annotation is **required when using schema generation**.

The entity below corresponds to the `documents_by_id` table created via CQL:

```java
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;
import org.springframework.data.cassandra.core.mapping.VectorType;
import org.springframework.data.domain.Vector;

@Table("documents_by_id")
public class DocumentVector {

    @PrimaryKey("id")
    private UUID id;

    @Column("title")
    private String title;

    @Column("embedding")
    @VectorType(dimensions = 3)
    private Vector embedding;

    public DocumentVector() {
    }

    public DocumentVector(UUID id, String title, Vector embedding) {
        this.id = id;
        this.title = title;
        this.embedding = embedding;
    }

    public UUID getId() {
        return id;
    }

    public void setId(UUID id) {
        this.id = id;
    }

    public String getTitle() {
        return title;
    }

    public void setTitle(String title) {
        this.title = title;
    }

    public Vector getEmbedding() {
        return embedding;
    }

    public void setEmbedding(Vector embedding) {
        this.embedding = embedding;
    }
}
```

Notes:

- `@PrimaryKey("id")` still routes partitions normally.
- `@VectorType(dimensions = 3)` describes the vector type and dimensionality in Spring Data metadata; **it does not modify an existing Cassandra table**.
- `Vector.of(...)` is a **Spring Data Commons** factory, distinct from the Java Driver's `CqlVector.newInstance(...)`.
- If using `@VectorType(dimensions = 1536)`, the schema must declare `vector<float, 1536>`; you cannot map a 1,536-dimensional entity onto the 3-dimensional example column.
- `@SaiIndexed` can describe indexes for schema generation in compatible projects. For production databases, prefer controlled CQL migrations over auto-creating indexes on application startup.

### 6.2. Repository for Writing and Reading by ID

```java
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;

public interface DocumentVectorRepository
        extends CassandraRepository<DocumentVector, UUID> {
}
```

Usage example:

```java
import java.util.UUID;
import org.springframework.data.domain.Vector;

UUID documentId = UUID.fromString(
    "55555555-5555-5555-5555-555555555555"
);

DocumentVector document = new DocumentVector(
    documentId,
    "Vector search",
    Vector.of(0.75f, 0.20f, 0.05f)
);

repository.save(document);
DocumentVector loaded = repository.findById(documentId).orElseThrow();
Vector loadedEmbedding = loaded.getEmbedding();
```

These lines illustrate **writing and reading by primary key**. This is distinct from ANN: a `findById` call is not a vector search.

If the Java class fails to map or converters reject `Vector`, first inspect the actual `spring-data-cassandra` and `spring-data-commons` versions on your classpath. Never swap `Vector` for `List<Float>` just to make Java compile, because CQL `vector` is not CQL `list`.

### 6.3. `CassandraTemplate` and `CqlSession`

`CassandraTemplate` uses `MappingCassandraConverter` to map columns to entities. It works well for CRUD and key-based queries. For ANN queries using `ORDER BY ... ANN OF ...`, you can use **`CqlSession` directly** as in Section 5.3 so you are not blocked if your current Spring Data version lacks dedicated ANN repository DSL methods.

A real system can combine all three:

- `CassandraRepository<DocumentVector, UUID>`: CRUD and partition-key lookups.
- `CassandraTemplate`: entity/query operations supported by your Spring Data version.
- `CqlSession`: prepared CQL for ANN and server-specific features when higher-level abstractions are absent.

This is not "abandoning Spring Data": all three share the same Java Driver connection, consistency options, and Cassandra table design.

### 6.4. Spring Data Cassandra 5.0+: Vector Search APIs

In **Spring Data Cassandra 5.0** documentation, repositories gain a **Vector Search** section with abstractions such as:

- `org.springframework.data.domain.Vector`.
- `SearchResult<T>` / `SearchResults<T>` and similarity scores.
- Derived or annotated repository methods for nearest-neighbor search, with result-limiting parameters like `Limit`.

For example, Spring Data docs show repository methods finding nearest embeddings alongside filter predicates on other fields, as well as `@Query` using `ORDER BY embedding ANN OF :embedding`.

**Never copy Spring Data 5.0 vector repository APIs into a 4.5 project** expecting it to compile. On 4.5, use `CqlSession`/prepared CQL or check the APIs available in your version. Even on 5.0, verify Server 5.0, SAI indexes, vector type/dimensionality, and CQL filter rules; repository APIs cannot create ANN capabilities on an unsupported server.

## 7. Common Mistakes When Upgrading Versions

| Symptom | Common Cause | Resolution |
|---|---|---|
| `Unknown type vector` or syntax error on `CREATE TABLE` | Cassandra Server older than 5.0 or pointing to an unexpected endpoint | Check `release_version` and target node/cluster |
| `CodecNotFoundException` / cannot bind `List<Float>` | Driver lacks vector codec or Java type mismatches `vector` | Use a supported driver and `CqlVector<Float>` / proper Spring Data mapping |
| `CqlVector.newInstance` not found | Driver too old or 4.16 API differs from 4.17 | Verify driver version; use matching API or upgrade per dependency matrix |
| `@VectorType` does not exist | Spring Data Cassandra older than 4.5 | Inspect resolved dependencies; use driver directly or upgrade versions together |
| Java `Vector` reads back, but schema generation fails | Missing `@VectorType(dimensions = N)` or schema generation disabled | Declare dimensionality and verify the actual CQL schema |
| "Invalid vector length" errors | Dimension mismatch or outputs from a different model | Validate vector length at API/ingestion and keep schema aligned |
| ANN query rejected | Missing SAI vector index, invalid CQL, or unsupported Server | Check `DESCRIBE TABLE`, indexes, server version, and `ANN OF` syntax |
| ANN returns unexpected results | ANN is approximate; mismatched metric, model, or data | Verify embeddings, similarity metric, top-K evaluation set, and real data |
| CQL works in `cqlsh`, fails in Spring Boot | App has a different driver/Spring Data version or mapping bug | Compare dependency versions, codecs, and schema against `cqlsh` |
| Writes fail after upgrading embedding model | New model changes dimensionality or embedding space | Version models; create a new read model/index and run controlled backfills |

### 7.1. Edge Cases Requiring Dedicated Thought

**Same Java type, different dimensionality:** `Vector.of(1f, 2f, 3f)` and `Vector.of(1f, 2f)` share the same Java `Vector` type, yet cannot both fit CQL `vector<float, 3>`. Java's type system does not statically enforce vector length.

**Same dimensionality, different models:** Two 768-dimensional embeddings from two different models must never be mixed in one column just because Cassandra accepts the type. Version models, standardize preprocessing, and re-embed cleanly.

**Multiple indexes:** Every vector index adds write and storage overhead. When testing an alternative similarity function, plan schema/index changes and evaluate quality before rolling out to production.

**Storing vectors without searching them:** You do not need an SAI index if the app only stores vectors and reads them by ID. Avoid indexing overhead until ANN search is genuinely required.

## 8. Performance, Paging, and Consistency of Vector Search

### 8.1. Storage Footprint and Cost

With `vector<float, N>`, each `float` takes 4 bytes in 32-bit IEEE representation. A **1,536-dimensional** embedding therefore holds roughly **6 KiB of raw float data**, **excluding** row/SSTable overhead, SAI indexes, compression, replication, commit logs, and runtime heap.

With millions of embeddings, index and read/write costs become substantial. Estimate:

- Raw data size multiplied by replication factor.
- Disk and memory needed to build and maintain SAI indexes.
- Frequency of vector updates/deletes and their impact on indexing and compaction.
- ANN query throughput, top-K size, concurrency, and percentile latency.
- Filterability by tenant/category in CQL to avoid unconstrained cluster-wide scans.

### 8.2. Partition Keys Still Matter

Even with an ANN index on a table, Cassandra remains partitioned by partition key. Distinguish:

- Reading a document by `id`: **partition-key lookup**, no ANN needed.
- Searching similar documents by `embedding`: uses the vector index, with different distribution and query costs.
- Searching similar documents **within one tenant**: evaluate data modeling, keys, and combined filter/index support in your Cassandra version; never assume every `WHERE tenant_id = ...` is automatically optimal just because an ANN index exists.

**`LIMIT 10` does not guarantee low latency** if many nodes or index segments participate or if heavy compaction is running.

### 8.3. Consistency Levels and Approximate Results

Consistency levels (e.g., `LOCAL_QUORUM`) control replica acknowledgment per Cassandra policy. They **do not turn ANN into an exact nearest-neighbor algorithm** or guarantee immutable rankings.

If newly written rows do not immediately appear as expected in vector search, investigate write timing, consistency, index build state, replication, and query path before blaming vector codecs.

### 8.4. Paging and Top-K

Cassandra ANN queries use `LIMIT` to bound the nearest neighbors returned. The documented limit on Cassandra 5.0 is **1,000** for ANN searches. In applications, choose a use-case-appropriate top-K (such as 10 or 20), then filter or rerank if necessary.

Driver paging state paginates normal CQL query results, yet **is not equivalent** to stable offset pagination across an entire vector space under ANN ranking. When designing a "page 10 of nearest results" API, test paging behavior and ranking stability for ANN queries specifically instead of assuming RDBMS-style `OFFSET`.

### 8.5. Evaluating Quality and Performance

For production systems, curate a ground-truth evaluation set of queries and expected matches to track:

- **Recall@K**: fraction of relevant reference results retrieved in top-K ANN results.
- **p50/p95/p99 latency**: measured across server, driver, and application endpoints.
- **Throughput** and latency under index builds, compaction, and concurrent writes.
- **Filter correctness** for tenant isolation and authorization, especially in multi-tenant search.
- **Model/version consistency**: identical model, normalization, dimensions, and preprocessing across document and query vectors.

Never choose a similarity function just because "cosine" or "dot product" sounds familiar; evaluate with real embeddings, top-K targets, and latency budgets.

## 9. Layered Diagnostic Workflow

When troubleshooting, move systematically from server up to application:

1. **Server:** Is Cassandra 5.0+? Does the table have `embedding vector<float, N>`? Is the SAI index created and active?
2. **CQL:** Does `SELECT embedding ... WHERE id = ...` succeed in `cqlsh`? Does `ORDER BY embedding ANN OF [...] LIMIT ...` work?
3. **Java Driver:** Does the runtime driver include `CqlVector` and matching codecs? Did prepared binding pass `CqlVector<Float>` rather than `List<Float>`?
4. **Spring Data:** Does your version provide `@VectorType` and `Vector` mapping? Does the entity match the keyspace, table, column, and dimensions?
5. **Application layer:** Are embedding dimensions and non-null elements validated? Do query vectors come from the same model as stored document vectors?
6. **Performance:** Check index builds, compaction, replicas, consistency, top-K, network latency, and query concurrency.
7. **Releases:** If a model changes dimensionality, is there a backfill and migration plan across tables, indexes, and clients?

Useful `cqlsh` inspection commands:

```sql
SELECT release_version FROM system.local;
DESCRIBE TABLE sdc_vector_lab.documents_by_id;
DESCRIBE INDEX sdc_vector_lab.documents_embedding_ann;

SELECT id, title, embedding
FROM sdc_vector_lab.documents_by_id
WHERE id = 11111111-1111-1111-1111-111111111111;
```

`DESCRIBE INDEX` is a `cqlsh` helper command whose syntax can vary by version. If unavailable, inspect `DESCRIBE TABLE` or system schema metadata. Never run `DROP INDEX`, `TRUNCATE`, or alter production schemas just to diagnose a read issue.

## 10. Practice Exercises

### Exercise 1 — Reading the Compatibility Matrix

An application runs Cassandra **4.1**, Java Driver **4.19**, and Spring Data Cassandra **4.5**. Can it immediately create a `vector<float, 3>` column in CQL?

**Hint:** No. Server 4.1 lacks Cassandra 5.0's native `vector` type. Upgrading client libraries does not add new data types to the server.

### Exercise 2 — Catching Dimension Mismatches

The schema defines `vector<float, 4>`, while the application binds `CqlVector.newInstance(0.2f, 0.3f, 0.4f)`.

**Answer:** The vector has only three elements instead of four dimensions. Supply four values or adjust the **schema/model design** through a controlled migration.

### Exercise 3 — Distinguishing `vector` from `list`

Create one table with `list<float>` and another with `vector<float, 3>`. Explain why using `List<Float>` in Java does not allow running ANN search on a `list<float>` column.

**Hint:** CQL types, codecs, and index mechanisms are distinct requirements; ANN is built specifically for indexed `vector` columns.

### Exercise 4 — Writing and Reading via Driver

Create a `CqlVector<Float>` with `0.3f, 0.5f, 0.2f`. Bind it into a prepared `INSERT`, read it back with `Row.getVector("embedding", Float.class)`, and verify it has exactly three elements.

### Exercise 5 — Spring Data Mapping

Create a `DocumentVector` entity with `@VectorType(dimensions = 3)` and a `CassandraRepository<DocumentVector, UUID>`. Write and read back by `id`. Contrast that operation with ANN search on `embedding`.

### Exercise 6 — Designing a Model Upgrade

A system stores 768-dimensional embeddings and must upgrade to a new 1,536-dimensional model. Propose a migration plan covering a new column/table/index, backfill, parallel validation, and phased traffic cutover.

**Guided Answer:** Never change the annotation to 1536 and write into `vector<float, 768>`. Prepare a new schema and read model, re-compute embeddings, evaluate ranking quality, and switch application traffic in controlled phases.

## 11. Self-Check Questions

1. **Which Cassandra version introduced `vector`?** Apache Cassandra **5.0**.
2. **Which Java Driver version introduced CQL vector support?** **4.16**; `CqlVector.newInstance(...)` examples use the enhanced API from **4.17**.
3. **Which Spring Data Cassandra version introduced `@VectorType`?** **4.5**.
4. **Do `vector<int, 3>` and `vector<float, 3>` share the same ANN search support?** No. CQL vectors allow multiple subtypes, while Cassandra 5.0 ANN vector search relies on `float`.
5. **Is an SAI index required to read a vector via `WHERE id = ...`?** No. Primary-key lookups do not require a vector index.
6. **Is an SAI index required for `ORDER BY embedding ANN OF ...`?** Yes, an appropriate vector index and server support are required.
7. **Can you update `embedding[1]` individually?** No; a vector is updated as one monolithic value.
8. **Does `CassandraRepository` generate embeddings from text automatically?** No; the application/model must compute embeddings before storing and querying.
9. **Does `LIMIT 20` make ANN an exact nearest-neighbor search?** No. ANN remains approximate; `LIMIT` only sets how many results to return.
10. **When Spring Data 5.0 code fails to compile on 4.5, what should you inspect?** Resolved versions of Spring Data Cassandra and Commons, the Java Driver, and dependencies managed by Spring Boot.

## References

- [Apache Cassandra 5.0 — Vector CQL data type](https://cassandra.apache.org/doc/stable/cassandra/reference/vector-data-type.html): `vector` type, fixed length, null elements, dimension cap, and CQL examples.
- [Apache Cassandra — CQL Data Types](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/types.html): vectors, lists/tuples, and whole-vector replacement semantics.
- [Apache Cassandra — Vector Search Quickstart](https://cassandra.apache.org/doc/stable/cassandra/getting-started/vector-search-quickstart.html): creating SAI vector indexes and `ANN OF`.
- [Apache Cassandra — Working with Vector Search](https://cassandra.apache.org/doc/stable/cassandra/vector-search/vector-search-working-with.html): similarity functions, top-K caps, and ANN behavior.
- [Apache Cassandra Java Driver 4.19 — Upgrade Guide](https://apache.github.io/cassandra-java-driver/4.19.0/upgrade-README/): driver 4.16/4.17 milestones and `CqlVector` examples.
- [Apache Cassandra Java Driver 4.19 — TypeCodecs](https://apache.github.io/cassandra-java-driver/4.19.0/api/com/datastax/oss/driver/api/core/type/codec/TypeCodecs.html): `vectorOf` and subtype codecs.
- [Spring Data Cassandra 4.5 — Object Mapping](https://docs.spring.io/spring-data/cassandra/reference/4.5/object-mapping.html): `Vector`, `CqlVector`, `@VectorType`, and `@SaiIndexed`.
- [Spring Data Cassandra 4.5 — `@VectorType` Javadoc](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/core/mapping/VectorType.html): `dimensions`/`subtype` attributes and since 4.5 milestone.
- [Spring Data Cassandra 5.0 — Repository Vector Search](https://docs.spring.io/spring-data/cassandra/reference/5.0/cassandra/repositories/vector-search.html): repository search, `Vector`, `SearchResults`, and scores.
- [Spring Data Commons — Vector API](https://docs.spring.io/spring-data/commons/docs/3.5.5/api/org/springframework/data/domain/Vector.html): `Vector.of` and converting to float/double arrays.
