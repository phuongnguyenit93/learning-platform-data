# Vector Search by Neo4j Version and Separation from SDN Mapping Capabilities

Vector search finds nodes or relationships whose embeddings are close to a query vector in a high-dimensional space. Applications commonly use this technique to find semantically similar content, recommend products, locate related documents, or combine semantic search with keyword search.

In Spring Data Neo4j (SDN), three responsibilities must be distinguished:

1. **Generating embeddings**: calling an embedding model or another algorithm to convert content into a sequence of numbers. This is the responsibility of the application or an AI service.
2. **Storing and mapping vectors**: writing vectors to node/relationship properties. SDN can map supported vector types to Neo4j.
3. **Vector searching**: creating vector indexes and querying nearest neighbors using Cypher or SDN's repository vector search.

SDN does not automatically generate embeddings just because an entity has a vector field, and mapping a vector property does not automatically create a vector index. The database must have a compatible index before running search queries.

## 1. What Problem Do Embeddings and Vector Search Solve?

Suppose an application stores movie descriptions. Keyword search can find movies containing the exact word "space," but miss movies expressing the same theme with different phrasing. An embedding model can transform descriptions into vectors such that semantically similar content sits close together in vector space.

Illustrative example:

```text
Movie A description ──> [0.12, -0.31, 0.88, ...]
Movie B description ──> [0.10, -0.29, 0.84, ...]
Movie C description ──> [-0.71, 0.22, 0.03, ...]

Query vector        ──> [0.11, -0.30, 0.86, ...]

The distance between the query vector and A/B is smaller than to C.
```

A vector index lets Neo4j quickly find a set of nearest candidates instead of computing distances against every vector in the graph. This is typically **approximate nearest neighbor (ANN)** search: results are close to the exact top K, though not guaranteed to always be the absolute closest K vectors.

Vector search does not understand text the way humans do. Result quality depends on the embedding model, data normalization, language, business domain, and using the same model for both stored vectors and query vectors.

## 2. Three Layers to Separate in an SDN Application

| Layer | Responsibility | Tool or Component |
|---|---|---|
| Embedding generation | Convert text/image/graph data into vectors | Embedding model, AI service, or GDS algorithm |
| Mapping and storage | Convert Java values to Neo4j properties | SDN entity mapping, converters, Neo4j Driver |
| Searching | Index vectors and retrieve nearest neighbors | Neo4j vector index, Cypher, SDN repository, or Neo4jClient |

Example processing flow:

```mermaid
flowchart TD
    A["Movie content"] --> B["Embedding service"]
    B --> C["Embedding vector"]
    C --> D["SDN saves embedding property"]
    D --> E["Neo4j vector index"]
    Q["Query text"] --> R["Embedding service with same model"]
    R --> S["Query vector"]
    S --> T["Vector search"]
    E --> T
    T --> U["Nearest nodes + similarity score"]
    U --> V["SDN maps to entity/DTO"]
```

Key point: a vector index belongs to Neo4j's schema and query engine. SDN can map entities or provide convenient repository APIs to invoke vector indexes, but it does not replace creating the index in the database.

## 3. History of Vector Index Support by Neo4j Version

Vector search evolved across multiple Neo4j releases. Do not copy a query from newer documentation and assume an older 5.x server can run it:

| Neo4j Version | Key Changes | Appropriate Approach |
|---|---|---|
| 5.13 | Vector index reaches GA for nodes; data stored as numeric LIST | Vector index and queryNodes procedure |
| 5.15 | Cypher `CREATE VECTOR INDEX` syntax added; earlier index creation used legacy procedures | Use `CREATE VECTOR INDEX` if the server supports it |
| 5.18 | Added vector indexes for relationships and `queryRelationships` procedure | Can search nodes or relationships |
| 5.23 | Some previously mandatory index settings may be omitted; still recommended to declare dimension and similarity explicitly | Keep index configuration explicit for data validation |
| 2025.10 | Added native `VECTOR` value type in Cypher 25 | Can store `LIST` or `VECTOR` depending on edition and storage format |
| 2026.01 | Added `SEARCH` clause for vector indexes; supports multiple labels/types and secondary properties for in-index filtering | Prefer `SEARCH` on Cypher 25 |
| 2026.04 | `queryNodes`/`queryRelationships` procedures deprecated | Migrate new queries to `SEARCH` |
| 2026.06 | Added `IN` predicate in `SEARCH` `WHERE` filters | Can filter by lists of values inside the index |
| 2026.07 | Added High Fidelity Quantized (HFQ) vector search | Adds options to optimize storage/accuracy depending on provider |

Vector indexes reached GA in Neo4j 5.13, while the Cypher `CREATE VECTOR INDEX` syntax for nodes arrived in 5.15; before that, node indexes were created via legacy procedures. Relationship vector indexes and the `queryRelationships` procedure arrived in 5.18. These are distinct milestones. If upgrading from 5.13 or 5.14, check the exact server index-creation API rather than relying solely on the GA milestone.

### How Do Native VECTOR and LIST Differ?

- On supported versions prior to Neo4j 2025.10, embeddings are typically stored as numeric `LIST` properties (integers or floats).
- Starting in Neo4j 2025.10, Cypher 25 adds a dedicated `VECTOR` value type, validated for dimension and similarity according to the index.
- Vector indexes work in both Community Edition and Enterprise Edition. Community Edition can index numeric `LIST` properties; storing native `VECTOR` properties requires the block format, currently available on Enterprise Edition and Aura.

If the application must run across multiple editions or server versions, `LIST` has broader compatibility. Do not use the native `VECTOR` type before confirming the edition, storage format, and Cypher version of your target environment.

## 4. Choosing Dimension and Similarity Function

Each embedding model produces vectors with a fixed dimension, such as 384, 768, 1536, or 3072. The dimension in the index must match both stored vectors and query vectors.

Creating a vector index for movies:

```cypher
CREATE VECTOR INDEX movie_embedding_idx IF NOT EXISTS
FOR (m:Movie) ON m.embedding
OPTIONS {
    indexConfig: {
        `vector.dimensions`: 1536,
        `vector.similarity_function`: 'cosine'
    }
};
```

An example using 1536 dimensions is only valid if your embedding model actually returns 1536-dimensional vectors. Do not pick a dimension from an online example or from the length of an arbitrary sample vector.

Two main similarity functions:

| Function | Characteristics | When to Consider |
|---|---|---|
| Cosine | Compares the angle between two vectors, largely independent of vector magnitude | Commonly used for text embeddings when recommended by the model |
| Euclidean | Compares the geometric distance between two vectors | When the model or problem is designed for Euclidean distance |

Do not assume cosine is always right for every model. Check the embedding model's documentation to choose the corresponding metric. For L2-normalized vectors, cosine and Euclidean can yield the same ranking order.

Indexes should explicitly declare dimension and similarity function. This helps catch wrong-dimension vectors or metric mismatches early rather than allowing data with mixed dimensions into a single index.

## 5. Storing Embeddings in Entities with Spring Data Neo4j

Spring Data provides the shared vector type `org.springframework.data.domain.Vector`. SDN currently supports mapping this type to a Neo4j vector property via a dedicated vector writing mechanism.

Example entity:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.domain.Vector;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Movie")
public class Movie {

    @Id
    private String id;

    private String title;

    private String plot;

    private Vector embedding;

    public String getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }

    public String getPlot() {
        return plot;
    }

    public void setEmbedding(Vector embedding) {
        this.embedding = embedding;
    }
}
```

Creating a vector value:

```java
Vector embedding = Vector.of(
        0.12d,
        -0.31d,
        0.88d
);

movie.setEmbedding(embedding);
movieRepository.save(movie);
```

This example has only three elements to illustrate the API. If the index is configured for 1536 dimensions, the actual vector must have exactly 1536 elements.

Several mapping notes to remember:

- `Vector` is a data type representing a fixed-length numeric array; do not treat it as a list of business attributes to mutate element-by-element arbitrarily.
- SDN supports mapping `Vector` to a node vector property. Current mapping documentation limits this to one `Vector` property per entity definition.
- Neo4j stores numeric values as 64-bit Cypher `FLOAT`s when SDN writes vectors under the current mechanism.
- An entity does not strictly need a `Vector` property to use repository `@VectorSearch`; repository search can operate directly against the index.

If you need to store multiple embeddings for the same node—such as a title embedding and a content embedding—design an explicit data structure such as child nodes or separate relationships, with each vector index pointing to its respective property. Do not declare multiple `Vector` fields on the same entity expecting SDN mapping to support all of them.

## 6. Creating and Checking a Vector Index

Index creation is a Neo4j schema operation, usually placed in a Cypher migration:

```cypher
CREATE VECTOR INDEX movie_embedding_idx IF NOT EXISTS
FOR (m:Movie) ON m.embedding
OPTIONS {
    indexConfig: {
        `vector.dimensions`: 1536,
        `vector.similarity_function`: 'cosine'
    }
};
```

Indexes are populated in the background. Immediately after running the create command, the index may not yet be usable. Check its state:

```cypher
SHOW VECTOR INDEXES
YIELD name, state, populationPercent, entityType,
      labelsOrTypes, properties, indexProvider
RETURN name, state, populationPercent, entityType,
       labelsOrTypes, properties, indexProvider
ORDER BY name;
```

Only query after the index is in the `ONLINE` state. If the index is `POPULATING`, wait for population to finish. If it is `FAILED`, inspect the failure message and fix the data or configuration before continuing.

Neo4j allows only one vector index on the same schema vector property. Do not create two indexes with different similarity functions on the same label/property expecting the planner to pick between them. If you need to change metrics or models, plan an appropriate migration and re-indexing strategy.

## 7. Creating a Vector Index for Relationships

Since Neo4j 5.18, vector indexes can index properties on relationships. This is useful when the embedding describes the relationship itself or a linked event, such as the content of a review, an interaction, or an extracted relation.

Example:

```cypher
CREATE VECTOR INDEX review_embedding_idx IF NOT EXISTS
FOR ()-[r:REVIEWS]-() ON (r.embedding)
OPTIONS {
    indexConfig: {
        `vector.dimensions`: 768,
        `vector.similarity_function`: 'cosine'
    }
};
```

A relationship vector index can be queried using the `db.index.vector.queryRelationships()` procedure on versions supporting the procedure, or with the `SEARCH` clause starting in Neo4j 2026.01. In `SEARCH`, the searched variable must be a relationship variable in the corresponding `MATCH` pattern.

Do not choose a relationship index simply because the graph has many relationships. Use it only when the embedding truly describes the relationship and queries need to find similar relationships.

## 8. Querying a Vector Index on Neo4j 5.x with Procedures

On Neo4j 5.x before the `SEARCH` clause was supported, you can query a node vector index using a procedure:

```cypher
CALL db.index.vector.queryNodes(
    'movie_embedding_idx',
    $topK,
    $queryEmbedding
)
YIELD node, score
RETURN node.id AS id,
       node.title AS title,
       score
ORDER BY score DESC;
```

Parameters:

- `movie_embedding_idx`: name of the created vector index.
- `$topK`: number of nearest neighbors to retrieve.
- `$queryEmbedding`: query vector with the same dimension as the index.
- `score`: similarity score returned by the vector index.

Example searching relationships:

```cypher
CALL db.index.vector.queryRelationships(
    'review_embedding_idx',
    $topK,
    $queryEmbedding
)
YIELD relationship, score
RETURN relationship, score
ORDER BY score DESC;
```

These procedures are useful when Neo4j 5.x compatibility is required. As of Neo4j 2026.04, they are marked deprecated; new code on supported versions should migrate to the `SEARCH` clause.

## 9. Querying a Vector Index with SEARCH Starting in Neo4j 2026.01

Starting in Neo4j 2026.01, Cypher 25 adds the `SEARCH` subclause inside `MATCH` or `OPTIONAL MATCH`. This is the preferred way to query vector indexes on newer versions:

```cypher
CYPHER 25
MATCH (m:Movie)
SEARCH m IN (
    VECTOR INDEX movie_embedding_idx
    FOR $queryEmbedding
    LIMIT $topK
) SCORE AS similarity
RETURN m.id AS id,
       m.title AS title,
       similarity
ORDER BY similarity DESC;
```

`SEARCH` has these components:

| Component | Meaning |
|---|---|
| `m` | Node or relationship variable in the `MATCH` pattern |
| `VECTOR INDEX movie_embedding_idx` | Name of the created index |
| `FOR $queryEmbedding` | Vector used to find neighbors |
| `LIMIT $topK` | Number of ANN candidates to retrieve |
| `SCORE AS similarity` | Requests returning the similarity score |

`SEARCH` is only a subclause of `MATCH` or `OPTIONAL MATCH`, not a standalone statement. The searched variable must be declared in the pattern of that same `MATCH`.

The example above requires Cypher 25. If the server supports Neo4j 2026.01 but the database or query is using Cypher 5, `SEARCH` may not be valid. Verify the query language version and configure it accordingly.

### Finding Vectors Near a Source Node

You can retrieve an embedding from a source node in an earlier `MATCH` and use it as the query vector for the search `MATCH`:

```cypher
CYPHER 25
MATCH (source:Movie {id: $sourceId})
MATCH (candidate:Movie)
SEARCH candidate IN (
    VECTOR INDEX movie_embedding_idx
    FOR source.embedding
    LIMIT $topK
) SCORE AS similarity
RETURN candidate.title AS title,
       similarity
ORDER BY similarity DESC;
```

Do not reference a property of the `candidate` variable itself inside the `FOR` expression of `SEARCH candidate`. The query vector must come from a parameter or another source variable, not the variable currently being searched by the vector index.

## 10. Filtering Metadata Directly Inside the Vector Index

A query may need to find semantically similar content while also restricting by genre, status, or release year. Starting in Neo4j 2026.01, vector indexes support additional secondary properties for use in `SEARCH` filters.

When creating the index, declare the vector property and filter properties separately:

```cypher
CREATE VECTOR INDEX movie_embedding_filtered_idx IF NOT EXISTS
FOR (m:Movie) ON m.embedding
WITH [m.genre, m.releaseYear, m.status]
OPTIONS {
    indexConfig: {
        `vector.dimensions`: 1536,
        `vector.similarity_function`: 'cosine'
    }
};
```

`WITH` only adds metadata for filtering. The index still has only one vector property (`embedding`); it is not a composite vector index holding multiple embeddings.

Query with a filter inside `SEARCH`:

```cypher
CYPHER 25
MATCH (m:Movie)
SEARCH m IN (
    VECTOR INDEX movie_embedding_filtered_idx
    FOR $queryEmbedding
    WHERE m.genre = $genre
      AND m.releaseYear >= $fromYear
      AND m.status = 'PUBLISHED'
    LIMIT $topK
) SCORE AS similarity
RETURN m.title AS title,
       m.genre AS genre,
       similarity
ORDER BY similarity DESC;
```

This is in-index filtering: filter predicates are applied during vector search, allowing the index to keep searching until enough matching results are found (assuming sufficient matching data exists).

If you put `WHERE` outside `SEARCH`:

```cypher
CYPHER 25
MATCH (m:Movie)
SEARCH m IN (
    VECTOR INDEX movie_embedding_idx
    FOR $queryEmbedding
    LIMIT $topK
)
WHERE m.genre = $genre
RETURN m.title AS title;
```

A `WHERE` outside `SEARCH` is post-filtering. Neo4j retrieves the top K candidates first and then discards those not matching the condition; the final result count may be fewer than K. When attribute filtering inside the index is needed, the index must be created with secondary properties and queried using the corresponding `SEARCH WHERE` syntax.

The `IN` predicate inside `SEARCH` filters is only supported starting in Neo4j 2026.06. For versions 2026.01 through 2026.05, use supported property predicates such as equality or range combined with `AND`; do not assume `IN` is already available.

## 11. Searching with the SDN 8+ Repository Annotation

SDN provides the `@VectorSearch` annotation at the repository level starting in SDN 8.0.0. The annotation requires the index name and the number of nearest nodes to retrieve:

```java
import java.util.List;

import org.springframework.data.domain.Vector;
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.VectorSearch;

public interface MovieVectorRepository
        extends Neo4jRepository<Movie, String> {

    @VectorSearch(
            indexName = "movie_embedding_idx",
            numberOfNodes = 10)
    List<Movie> findBy(Vector searchVector);
}
```

Calling the repository:

```java
Vector queryVector = Vector.of(
        0.12d,
        -0.31d,
        0.88d
);

List<Movie> similarMovies =
        movieVectorRepository.findBy(queryVector);
```

The three-dimensional vector example is for illustration; in a real application it must match the index dimension.

Important characteristics of `@VectorSearch`:

- The vector index must already exist in Neo4j before the method is called.
- The entity does not strictly need a `Vector` field to execute repository search, since the search operation runs against the index.
- The search parameter uses `org.springframework.data.domain.Vector`.
- `numberOfNodes` is the requested number of nearest neighbors.
- Repositories can combine vector search with property-based finders.

Example combining vector search with a property predicate:

```java
public interface MovieVectorRepository
        extends Neo4jRepository<Movie, String> {

    @VectorSearch(
            indexName = "movie_embedding_idx",
            numberOfNodes = 20)
    List<Movie> findByGenre(
            String genre,
            Vector searchVector);
}
```

Ordering note: according to SDN documentation, vector search executes first, and then property search filters the results. If the top 20 nearest vectors contain no movies of the requested genre, the result can be empty even if movies of that genre exist elsewhere in the graph. When metadata filtering inside the index is needed, use Cypher `SEARCH` with a filter if your Neo4j version and index schema support it.

`@VectorSearch` is a repository-layer abstraction. It does not create indexes automatically, does not generate embeddings automatically, and does not imply that SDN's entity mapper understands semantic similarity.

### Spring Data Neo4j Version Scope

The `@VectorSearch` annotation was introduced in SDN 8.0.0. Current SDN documentation covers the 8.x branch; SDN 7.x and earlier branches do not include this annotation. If a project uses an older SDN version, it can still invoke vector procedures or Cypher `SEARCH` via `Neo4jClient`/`@Query` when supported by the Neo4j server version, though it must manage the query and result mapping manually.

Repository APIs and server syntax are two independent version layers. SDN having `@VectorSearch` does not make Neo4j 5.x understand `SEARCH`; conversely, a newer Neo4j having `SEARCH` does not mean an older SDN version generates that syntax automatically. When you need explicit control over `SEARCH`, in-index filtering, or score projection, `Neo4jClient` with explicit Cypher lets you match the query to server capabilities.

## 12. Using Neo4jClient When Scores or Advanced Filters Are Needed

The repository annotation is convenient for basic top-K queries and mapping results to entities. When you need to return similarity scores, use a specific `SEARCH` clause, apply in-index filters, or return a custom DTO, use `Neo4jClient`.

Example DTO:

```java
public record MovieHit(
        String id,
        String title,
        double similarity) {
}
```

Imperative query with `Neo4jClient`:

```java
public List<MovieHit> findSimilar(
        List<Double> queryEmbedding,
        int topK) {

    return neo4jClient.query("""
            CYPHER 25
            MATCH (m:Movie)
            SEARCH m IN (
                VECTOR INDEX movie_embedding_idx
                FOR $queryEmbedding
                LIMIT $topK
            ) SCORE AS similarity
            RETURN m.id AS id,
                   m.title AS title,
                   similarity
            ORDER BY similarity DESC
            """)
            .bind(queryEmbedding).to("queryEmbedding")
            .bind(topK).to("topK")
            .fetchAs(MovieHit.class)
            .mappedBy((typeSystem, record) -> new MovieHit(
                    record.get("id").asString(),
                    record.get("title").asString(),
                    record.get("similarity").asDouble()))
            .all();
}
```

Here, `Neo4jClient` simply accepts a query vector generated in an earlier step. The client binds parameters safely, runs Cypher, and maps records into DTOs. It does not call an embedding model on the application's behalf.

In a reactive application, choose `ReactiveNeo4jClient` and return publishers from methods; do not call a blocking client or `.block()` inside a reactive pipeline.

`Neo4jClient` integrates with SDN's Spring transaction management when sharing the same Driver and transaction manager. Consequently, custom vector queries can participate in Spring transactions just like any other Cypher query.

## 13. Vector Mapping vs. Search Result Mapping

Two mapping directions must be understood separately:

**Write direction**: SDN converts a `Vector` value on an entity into a vector property on the node. Neo4j's index then indexes the property according to the created schema.

**Read direction**: a vector search query returns matching nodes or relationships. If the query returns entities/nodes in a mapping form supported by SDN, SDN converts results into entities; if the query returns id, title, and score, the application can map them into DTOs.

Not every vector query needs to bring the embedding back to Java. For many use cases, only title, id, metadata, and score are needed; loading full vectors can unnecessarily inflate data transfer.

Example entity holding a vector for updates or inspection:

```java
@Node("Movie")
public class Movie {

    @Id
    private String id;

    private String title;

    private Vector embedding;
}
```

Example result DTO containing only display fields:

```java
public record MovieSearchResult(
        String id,
        String title,
        double similarity) {
}
```

Choose the return type based on the use case. Search queries do not have to load the embedding field.

## 14. Generating, Updating, and Managing Embedding Lifecycles

A vector index is only useful when embeddings are generated and maintained consistently. A basic workflow:

1. Select an embedding model and record its model/version.
2. Normalize input content consistently.
3. Generate embeddings using a dedicated service or library.
4. Validate dimension count, nulls, NaN, or infinity values.
5. Write the embedding to the entity and save with SDN.
6. Let Neo4j update the index, then check index state and query.
7. When content changes, generate a new embedding and update the property.

Example service:

```java
public Movie updateEmbedding(Movie movie) {
    String text = movie.getTitle() + " " + movie.getPlot();

    Vector embedding = embeddingService.embed(text);

    if (embedding.size() != 1536) {
        throw new IllegalArgumentException(
                "Unexpected embedding dimension");
    }

    movie.setEmbedding(embedding);
    return movieRepository.save(movie);
}
```

`EmbeddingService` in the example is an application component calling an embedding model. SDN does not supply a default AI model and cannot infer vectors from `title` or `plot`.

### Do Not Mix Different Embedding Models in the Same Index

Two models can both return 1536 dimensions while having completely different semantic spaces. Do not mix embeddings from different models or versions into one index and compare cosine similarity as if they shared the same coordinate space.

Store metadata such as:

- `embeddingModel`: model name.
- `embeddingVersion`: model version or configuration.
- `embeddingContentHash`: hash of the embedded content.
- `embeddingUpdatedAt`: update timestamp.

When changing models, create a new versioned property/index, run a backfill, validate quality, and then switch queries to the new index. Do not overwrite in place before verifying the new pipeline works.

### Transaction Visibility Note for Vector Indexes

Neo4j vector indexes have a limitation: vector changes made within a transaction are not immediately visible in vector index results within that same transaction. Therefore, do not write an embedding and expect a vector index query in the exact same transaction to return the newly written node.

Commit the write operation first, then run the vector query in an appropriate subsequent transaction. If the index was just created and is still `POPULATING`, wait until it is `ONLINE` before running searches.

## 15. Accuracy, Scores, and ANN Limitations

Vector indexes typically use ANN structures such as HNSW for fast lookup in large vector collections. This trades some accuracy for speed:

- Top-K results are approximate, not guaranteed to match an exhaustive computation across all vectors.
- When K is very large relative to the number of vectors in the index, the query may return fewer than the requested count.
- Filters can reduce the number of results, especially when applied after the vector search step.
- Vector changes in the same transaction are not immediately reflected in the index.

Similarity scores should be interpreted within the scope of a single search result and the same index configuration. Do not treat scores as probabilities of correctness or as a universal quality metric across models.

With current vector indexes, scores are returned in the range 0.0 to 1.0; values closer to 1.0 indicate closer vectors under the configured similarity function. Do not use a single fixed score threshold across all embedding models without calibrating against your application's evaluation dataset.

When combining vector search with full-text search:

- Full-text scores measure keyword match strength.
- Vector scores measure proximity in embedding space.
- The two scores do not necessarily share the same scale or semantics.

Do not directly add the two raw scores together without a normalization/ranking strategy. You can rank each source independently and combine them with an appropriate fusion algorithm.

## 16. Monitoring and Tuning Vector Indexes

Inspecting indexes:

```cypher
SHOW VECTOR INDEXES
YIELD name, state, populationPercent, lastRead, readCount,
      indexProvider, options
RETURN name, state, populationPercent, lastRead, readCount,
       indexProvider, options
ORDER BY name;
```

Important details:

- `state`: whether the index is `ONLINE` or still `POPULATING`.
- `populationPercent`: population progress.
- `indexProvider`: provider serving the index.
- `lastRead` and `readCount`: signals of index usage.
- `options`: dimension, similarity function, and configuration parameters.

Neo4j supports HNSW settings such as `vector.hnsw.m` and `vector.hnsw.ef_construction`. Increasing parameters can improve neighbor quality, but also increases population time, update cost, or storage footprint. Adjust only after measuring on representative data.

Quantization can reduce storage costs and speed up search, though it may affect accuracy. Newer providers add quantization options, including HFQ starting in Neo4j 2026.07. Do not copy newer quantization configs to older servers; check index provider and version capabilities first.

Evaluate the system across:

- Recall@K or result quality on a benchmark query set.
- p50/p95/p99 latency.
- Actual number of results returned compared to requested K.
- Index build time and embedding update time.
- Index storage size and impact on write cost.

Do not optimize purely for latency if the nearest neighbors no longer meet business requirements.

## 17. Testing Vector Search in an SDN Application

Include integration tests against a Neo4j version matching your deployment environment. Tests should verify schema, mapping, and queries:

1. Create the vector index with the exact dimension and similarity function.
2. Save several nodes with controlled embeddings.
3. Wait for the index to reach `ONLINE` state.
4. Build a query vector and call the repository or `Neo4jClient`.
5. Verify the nearest node is returned.
6. Verify scores fall within the provider's valid range and follow the expected ordering.
7. Verify metadata filters behave according to the server version.
8. Test error behavior when dimensions mismatch.
9. Test behavior after updating an embedding.

Example repository test using fixture data:

```java
@Test
void findsTheNearestMovie() {
    Vector query = Vector.of(0.10d, 0.20d, 0.30d);

    List<Movie> result = movieVectorRepository.findBy(query);

    assertThat(result)
            .extracting(Movie::getId)
            .contains("movie-nearby");
}
```

This example assumes fixtures and a vector index created with dimension three for testing. In production, dimensions are typically much larger.

Do not mock the repository alone and conclude that vector search works. `Vector` mapping, procedure/`SEARCH` queries, dimension validation, and index state all require integration tests against a real Neo4j server.

## 18. Common Pitfalls

| Mistake | Consequence | Resolution |
|---|---|---|
| Assuming SDN generates embeddings automatically | Vector property is never created or updated | Call an embedding service at the application layer |
| Assuming declaring a `Vector` field creates a vector index | Queries cannot find the index | Create the index via Cypher migrations |
| Using a vector whose dimension differs from the index | Queries or writes fail | Align model, property, and index dimensions |
| Mixing embeddings from different models in one index | Similarity scores become meaningless | Version models and separate indexes when switching vector spaces |
| Using `SEARCH` on Neo4j 5.x | Syntax error because `SEARCH` is unsupported | Use the version-appropriate vector procedure |
| Using `queryNodes` on newer Neo4j without checking deprecation | Uses legacy API, harder to upgrade | Migrate to `SEARCH` starting in Neo4j 2026.01 |
| Using `IN` in a `SEARCH` filter before Neo4j 2026.06 | Invalid query | Use supported predicates or upgrade |
| Thinking `WHERE` outside `SEARCH` is an in-index filter | Top-K results may have fewer than K items after filtering | Use `SEARCH WHERE` and declare `WITH` metadata when supported |
| Writing an embedding and searching in the same transaction | Vector index does not yet see the change | Commit first, then query in a subsequent transaction |
| Querying while index is still `POPULATING` | Index cannot be used | Wait for `ONLINE` state |
| Comparing full-text scores directly with vector scores | Skewed ranking | Normalize or fuse rankings separately |
| Treating ANN as exact top-K | Overlooking recall/latency trade-offs | Measure Recall@K and tune parameters accordingly |
| Declaring multiple `Vector` fields on one entity | Incompatible with current SDN mapping limitations | Split data structures or manage properties separately |
| Assuming `@VectorSearch` returns scores and filters identically to `SEARCH` | Lack of fine-grained result control | Use `Neo4jClient` with `SEARCH` when detailed scores/filters are needed |

## 19. Implementation Checklist

1. Which model generates embeddings, and is the model version recorded?
2. Does the embedding model's dimension match the vector index?
3. Was cosine or euclidean chosen according to the model's recommendation?
4. Does the Neo4j version support the index creation and query syntax being used?
5. Has the index been created and reached `ONLINE` state?
6. Is data stored as `LIST` or native `VECTOR`, and do the edition/storage format support it?
7. Does the use case fit SDN 8+'s `@VectorSearch`, or does it need custom `SEARCH` via `Neo4jClient`?
8. Are scores, in-index filtering, or metadata filters per newer Neo4j versions required?
9. Are filter properties declared in `WITH` when in-index filtering is needed?
10. Do query vectors and stored vectors share the same model, dimension, and preprocessing?
11. Do tests cover dimension mismatches, index population, and vector updates?
12. Have Recall@K, latency, and storage costs been measured on representative data?

## 20. Self-Check

1. What is an embedding, and how does vector search differ from keyword search?
2. Why are embedding generation, vector mapping, and vector index querying three distinct responsibilities?
3. What support milestones did Neo4j 5.13, 5.15, and 5.18 introduce respectively?
4. What data type was added in Neo4j 2025.10, and what edition/storage conditions apply?
5. From which Neo4j version did the `SEARCH` clause appear, and which Cypher version does it require?
6. Why should `queryNodes`/`queryRelationships` procedures be replaced on newer Neo4j versions?
7. From which version is SDN `@VectorSearch` available, and must the entity contain a `Vector` property?
8. What is `org.springframework.data.domain.Vector` used for in entity mapping and repository methods?
9. When should you use `@VectorSearch` vs. `Neo4jClient` with `SEARCH`?
10. What is the difference between a filter inside `SEARCH` and a `WHERE` after `SEARCH`?
11. Why does a vector index not reflect embedding changes made in the same transaction?
12. Why should you not mix embeddings from two different models even if they share the same dimension?

By understanding version-by-version Neo4j support and the boundary between embedding generation, vector storage, entity mapping, and searching, learners can choose the right API for each environment, design appropriate vector indexes, and integrate vector search into Spring Data Neo4j applications without confusing mapping capabilities with semantic search capabilities.

## References

- [Neo4j Cypher Manual — Vector indexes](https://neo4j.com/docs/cypher-manual/current/indexes/search-indexes/vector-indexes/)
- [Neo4j Cypher Manual — SEARCH clause](https://neo4j.com/docs/cypher-manual/current/clauses/search/)
- [Neo4j Cypher Manual — Vector functions](https://neo4j.com/docs/cypher-manual/current/functions/vector/)
- [Spring Data Neo4j — Neo4j Vector Search](https://docs.spring.io/spring-data/neo4j/reference/repositories/vector-search.html)
- [Spring Data Neo4j — Conversions and Vector type](https://docs.spring.io/spring-data/neo4j/reference/appendix/conversions.html)
- [Spring Data Neo4j API — VectorSearch](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/repository/query/VectorSearch.html)
- [Spring Data Commons API — Vector](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Vector.html)
