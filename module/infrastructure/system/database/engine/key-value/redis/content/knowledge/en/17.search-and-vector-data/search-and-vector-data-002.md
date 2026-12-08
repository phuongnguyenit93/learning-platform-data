# Designing Indexes on Hash or JSON in Redis

Redis can do much more than reading and writing data by key. When the environment provides **Redis Search / Redis Query Engine** and **RedisJSON**, applications can create **secondary indexes** over Hash or JSON fields, and then perform text search, tag filtering, numeric ranges, geographic queries, and embedding vector search via **FT.CREATE**, **FT.SEARCH**, and related commands.

However, **FT.CREATE does not replace data design**. An index with the wrong prefix, mismatched field types, or missing update strategy can leave documents readable via HGETALL/JSON.GET yet invisible to search. Conversely, indexing too many fields—especially TEXT, SORTABLE, or VECTOR—can consume substantial RAM and increase write overhead.

This lesson belongs to the **Search and Vector** chapter of the Redis module. It progresses from choosing Hash or JSON, designing key names and schemas, to querying, vectors, data synchronization, Redis Cluster, Java clients, security, and production operations.

## 1. Search Index Mental Model

Redis Hash and RedisJSON store the **source documents**. Redis Search maintains secondary structures to query by field.

~~~mermaid
flowchart LR
    A["Java service"] -->|"HSET or JSON.SET"| B["Redis Hash / JSON"]
    B --> C["Search index: PREFIX + SCHEMA"]
    D["FT.SEARCH"] --> C
    C --> E["Document ID and result fields"]
    E --> A
~~~

For example, in a product search API, requests may include conditions:

- Name contains the phrase **tai nghe**.
- **category** is **audio**.
- **price** from 500,000 to 2,000,000.
- Return only the first 10 products sorted by ascending price.
- If an embedding is provided, find products semantically close to the question.

Do not implement this by running **KEYS catalog:\***, reading every Hash, and filtering in Java on each request: this can cause severe latency and disrupt other workloads on Redis.

**Key concept to remember:** documents remain at their source keys, while the index is a query-serving structure. An index selects documents based on **source type, prefix, and schema**; it is not necessarily the single business source of truth.

### 1.1. Verifying Capabilities in the Real Environment

Redis Search was historically deployed via RediSearch; JSON via RedisJSON. Newer Redis versions/distributions may integrate these features differently.

On local or staging Redis:

~~~bash
redis-cli COMMAND INFO FT.CREATE
redis-cli COMMAND INFO FT.SEARCH
redis-cli COMMAND INFO JSON.SET
redis-cli MODULE LIST
~~~

An **unknown command** error can be caused by missing Search/JSON capabilities, an unsuitable distribution, or environment configuration. Additionally, Redis ACLs can block commands even when supported by the server.

**MODULE LIST is not the sole proof** on Redis versions that integrate features natively. Cross-check **version, command availability, ACLs, and Cluster capabilities** before running examples.

## 2. Choosing Hash vs. JSON

| Criterion | **Hash** | **RedisJSON** |
| --- | --- | --- |
| Model | Relatively flat field-value pairs | Objects, arrays, and nested data |
| Write commands | HSET/HDEL | JSON.SET and related JSON commands |
| Read commands | HGET, HMGET, HGETALL | JSON.GET with JSONPath |
| NUMERIC at source | Often string-encoded numbers to be parsed | Explicitly typed JSON numbers |
| Arrays of values | Manually serialized as strings or split | JSON arrays and JSONPath |
| Search schema | Hash field names | JSONPath and aliases |
| Vector fields | Usually binary blobs FLOAT32/FLOAT64 | Can be JSON-compatible numeric arrays |
| Updates | Convenient for independent fields | Convenient for subpaths and nested structures |
| Cost | Compact for flat entities | Flexible but has structural overhead |

**Hash** fits a Product having only id, name, category, price, stock, and brand. **JSON** fits when a Product has grouped attributes, tag arrays, manufacturer details, or structures difficult to flatten.

Do not choose JSON merely because the HTTP API returns JSON: those are two independent decisions. If a Hash field simply stores one long JSON string, Redis Search **does not automatically understand nested properties inside it** the way it does when declaring ON JSON with JSONPath.

## 3. Designing Namespaces and Document IDs

Example using two independent key groups:

~~~text
catalog:hash:1001
catalog:hash:1002

catalog:json:1001
catalog:json:1002
~~~

Each key holds one document. Decisions should be documented clearly:

1. Prefixes must be stable to index the right set of documents.
2. IDs should not depend on mutable display names.
3. Do not mix Hash and JSON keys under the same prefix expecting an ON HASH index to understand JSON.
4. Temporary cache keys or drafts should use separate namespaces if they must not be indexed.
5. Tenant IDs must be enforced via access controls, not merely concatenated into key names.
6. For major schema changes, prepare versioned index names or switching aliases.

**PREFIX only selects documents**; it does not inherently enforce a security boundary or co-locate keys in the same Redis Cluster hash slot. Hash tags in key names serve routing purposes distinct from Search prefixes.

## 4. FT.CREATE ON HASH: Indexing Flat Data

### 4.1. Writing Source Documents

~~~bash
redis-cli HSET catalog:hash:1001 \
  name "Tai nghe Bluetooth" \
  category audio \
  brand ExampleCo \
  price 1299000 \
  stock 20

redis-cli HSET catalog:hash:1002 \
  name "Ban phim co" \
  category computer \
  brand ExampleCo \
  price 1899000 \
  stock 12

redis-cli HGETALL catalog:hash:1001
~~~

A Hash field like **price** is stored as bytes/String; the Search index can interpret it as **NUMERIC** if the schema and value match.

### 4.2. Declaring SCHEMA

~~~bash
redis-cli FT.CREATE idx:catalog:hash \
  ON HASH PREFIX 1 catalog:hash: \
  SCHEMA \
    name TEXT WEIGHT 2.0 \
    category TAG \
    brand TAG \
    price NUMERIC SORTABLE \
    stock NUMERIC SORTABLE
~~~

| Component | Meaning |
| --- | --- |
| **FT.CREATE idx:catalog:hash** | New index name |
| **ON HASH** | Selects Hash as the source document type |
| **PREFIX 1 catalog:hash:** | Selects keys starting with the prefix |
| **name TEXT** | Full-text search on name |
| **WEIGHT 2.0** | Relative field weight in text relevance scoring |
| **category TAG** | Filter by tag label |
| **price NUMERIC** | Numeric range filtering |
| **SORTABLE** | Enables sorting by field and incurs overhead |

The index is built for Hash keys matching the prefix and schema fields. Thereafter, when the application updates data with HSET, Search updates the index according to the engine's mechanism.

### 4.3. Why Not Index Every Field?

Suppose a Product has 40 fields, yet the API only filters by name, category, and price. Indexing relevant fields makes sense; adding every field to the schema increases RAM usage, write amplification, and migration effort.

Display-only fields like **descriptionRaw** or **internalNote** can remain in the source without being indexed. Do not index sensitive data simply because the field is already stored in Redis.

## 5. FT.CREATE ON JSON and JSONPath

### 5.1. Storing JSON Documents

~~~bash
redis-cli JSON.SET catalog:json:1001 '$' \
  '{"name":"Tai nghe Bluetooth","category":"audio","price":1299000,"stock":20,"tags":["wireless","portable"],"manufacturer":{"name":"ExampleCo"}}'

redis-cli JSON.SET catalog:json:1002 '$' \
  '{"name":"Ban phim co","category":"computer","price":1899000,"stock":12,"tags":["mechanical","office"],"manufacturer":{"name":"ExampleCo"}}'

redis-cli JSON.GET catalog:json:1001 '$'
~~~

The path **$** denotes the JSON root. To read nested fields, use appropriate syntax such as **$.manufacturer.name**.

### 5.2. Indexing with Aliases

~~~bash
redis-cli FT.CREATE idx:catalog:json \
  ON JSON PREFIX 1 catalog:json: \
  SCHEMA \
    '$.name' AS name TEXT WEIGHT 2.0 \
    '$.category' AS category TAG \
    '$.price' AS price NUMERIC SORTABLE \
    '$.stock' AS stock NUMERIC SORTABLE \
    '$.tags[*]' AS tags TAG \
    '$.manufacturer.name' AS manufacturer TEXT
~~~

In the schema:

- **$.name**: JSONPath selecting name from the document.
- **AS name**: creates a field alias for querying.
- **$.tags[\*]**: selects each element of the tags array as a multi-value TAG index candidate when supported by the version.
- **$.manufacturer.name**: selects a value inside a nested object.
- **NUMERIC** and **SORTABLE** retain the same meaning as on Hash fields.

When querying, use aliases such as **@name**, **@category**, and **@price** rather than typing full JSONPath expressions in the Search DSL.

### 5.3. Indexing the Right Data Types

A document:

~~~json
{"name":"Tai nghe","price":"unknown","category":"audio"}
~~~

has the price field set to the string **unknown** while the schema requires NUMERIC. HGET/JSON.GET can still read the document, but Search cannot interpret unknown as a valid number to index.

Indexing behavior when a field has the wrong type or is missing depends on version and index semantics; fields/documents may fail to index as expected or indexing errors may be recorded. **Successfully reading the source does not prove the search index is complete.**

## 6. Choosing Field Types: TEXT, TAG, NUMERIC, GEO, VECTOR

| Search Field Type | Primary Purpose | Examples |
| --- | --- | --- |
| **TEXT** | Tokenized full-text search | Product name, title, description |
| **TAG** | Label or category filtering | Category, status, tenantId |
| **NUMERIC** | Numeric range conditions | Price, stock, rating |
| **GEO** | Geographic conditions on location fields | Stores within a search radius |
| **VECTOR** | Find embeddings close to a query | Semantic search, RAG retrieval |

### 6.1. TEXT vs. TAG

**TEXT** passes through tokenizers and configurable text-search features. **TAG** is suited for categorical values that the application needs to match as labels.

- **name = Tai nghe Bluetooth** → TEXT suits phrase/keyword search.
- **category = audio** → TAG suits exact category filtering.
- **tenantId = tenant42** → TAG if using shared-index multi-tenancy.
- **price = 1299000** → NUMERIC, not TEXT.

For Vietnamese text, do not assume Redis Search's tokenizer/stemmer understands every word-segmentation rule and tone mark by default. Test with accented, unaccented, compound words, and Unicode normalization policies.

### 6.2. NUMERIC vs. SORTABLE

~~~redis
price NUMERIC SORTABLE
~~~

NUMERIC enables range filtering. SORTABLE enables sorting by that field. A field used only for filtering and never sorted may not need SORTABLE.

### 6.3. GEO vs. Geo Keys

**FT.CREATE ... location GEO** indexes location data on documents. Meanwhile **GEOADD/GEOSEARCH** operates on a standalone Geo key implemented by Redis as a Sorted Set. They do not automatically share the same data structure.

With Hash, location values for Search GEO usually follow a compatible format such as **"longitude,latitude"**. With JSON, follow the data representation supported by your Search version. Do not reverse lat/lon coordinate order.

## 7. TAG Queries, TEXT Queries, and Input Escaping

### 7.1. TAG Filtering

~~~bash
redis-cli FT.SEARCH idx:catalog:hash \
  '@category:{audio}' \
  DIALECT 2
~~~

Braces **{ }** are Redis Search TAG filter syntax. The field name in the query is the alias/field defined in SCHEMA.

For a JSON tags array:

~~~bash
redis-cli FT.SEARCH idx:catalog:json \
  '@tags:{wireless}' \
  DIALECT 2
~~~

### 7.2. Searching TEXT by Field

~~~bash
redis-cli FT.SEARCH idx:catalog:hash \
  '@name:"Tai nghe"' \
  DIALECT 2
~~~

This is a phrase query in the name field, not an exact full-string equality lookup on a Redis String key.

### 7.3. Escaping Errors and DSL Injection

A category containing spaces, parentheses, hyphens, or control characters must be handled with proper syntax. Never concatenate raw user input directly into queries:

~~~text
"@name:(" + userInput + ") @category:{" + category + "}"
~~~

This style easily causes DSL syntax errors or alters filter scope. Use a query builder with version-appropriate escaping, input length/structure limits, field allowlists, and **PARAMS** wherever Search supports parameter binding. PARAMS does not replace every escaping step across all TAG/TEXT syntax.

## 8. FT.SEARCH with Filters, SORTBY, LIMIT, and RETURN

### 8.1. Filtering by Category and Price

~~~bash
redis-cli FT.SEARCH idx:catalog:hash \
  '@category:{audio} @price:[0 2000000]' \
  DIALECT 2
~~~

- **@category:{audio}**: TAG filter.
- **@price:[0 2000000]**: inclusive NUMERIC range filter.
- The two conditions combine as **AND** in this context.
- **DIALECT 2** selects the syntax generation suited for many JSON/vector examples.

### 8.2. Sorting and Pagination

~~~bash
redis-cli FT.SEARCH idx:catalog:hash \
  '@category:{audio} @price:[0 2000000]' \
  SORTBY price ASC LIMIT 0 10 DIALECT 2
~~~

**LIMIT 0 10** fetches the first page of up to 10 documents. If data changes concurrently, offset pagination is not a stable snapshot: documents may repeat or be skipped across pages.

### 8.3. Returning Selected JSON Fields

~~~bash
redis-cli FT.SEARCH idx:catalog:json \
  '@tags:{wireless} @price:[0 2000000]' \
  RETURN 3 '$.name' '$.price' '$.tags' \
  DIALECT 2
~~~

RETURN controls which fields are returned. Redis Search/RESP versions may differ in how JSONPath, aliases, or multi-value fields are returned; verify the actual output format before parsing into DTOs.

### 8.4. Fetching IDs Without Payloads

~~~bash
redis-cli FT.SEARCH idx:catalog:hash '*' \
  NOCONTENT LIMIT 0 10 DIALECT 2
~~~

**\*** matches all documents within the index scope, not every key in Redis. **NOCONTENT** reduces network traffic if the application only needs document IDs.

**Do not use very deep LIMIT offsets** by default: offset pagination can consume significant resources. When large batch reads or stable pagination are needed, define a dedicated strategy.

## 9. JSON Nested Fields, Arrays, and Missing Fields

A structured document:

~~~json
{
  "name": "Loa di dong",
  "category": "audio",
  "price": 890000,
  "attributes": {
    "color": "black",
    "batteryHours": 12
  },
  "tags": ["portable", "wireless"]
}
~~~

Suggested schema:

~~~redis
FT.CREATE idx:catalog:details ON JSON
  PREFIX 1 catalog:details:
  SCHEMA
    $.name AS name TEXT
    $.category AS category TAG
    $.price AS price NUMERIC SORTABLE
    $.attributes.color AS color TAG
    $.attributes.batteryHours AS batteryHours NUMERIC
    $.tags[*] AS tags TAG
~~~

### 9.1. JSONPath Selecting Multiple Values

The JSONPath **$.tags[\*]** selects multiple elements from an array. When used as a TAG field, the engine can index each tag according to version capabilities. Do not assume all complex JSONPaths or nested types are supported identically across all Redis versions.

### 9.2. Documents Missing a Field

A JSON document missing stock can still be found via other matching fields, but it lacks a stock value to satisfy corresponding filters. When a field has the wrong type or a JSONPath does not match, results may differ from expectations.

Define schemas at the API or producer layer and validate before **JSON.SET**, rather than pushing dirty data into Redis expecting FT.SEARCH to repair it.

### 9.3. Do Not Turn RedisJSON into a Vault for All Secrets

Indexes add new ways to query data. If documents contain access tokens, personal addresses, payment details, or sensitive payloads, exclude those fields from the schema unless genuinely needed; enforce ACLs/API permissions and retention lifecycles.

## 10. Vector Indexes: FLAT and HNSW

Redis Search can index **embedding vectors** in a VECTOR field. A vector is an array of numeric values used by ML models to represent text, images, or entities.

| Algorithm | Goal | Trade-off |
| --- | --- | --- |
| **FLAT** | Brute-force/exact nearest search over candidate vectors | Simple, high recall, can become slow on large datasets |
| **HNSW** | Approximate nearest neighbors via graph structure | Better latency/scale for many workloads, at the cost of RAM and non-exact recall |

Common distance metrics:

- **L2**: Euclidean distance.
- **COSINE**: cosine distance.
- **IP**: inner product-based measure.

Do not assume a **vector_distance** field represents cosine similarity to be **sorted descending**. In many KNN queries, **smaller distance** means closer; always check actual metric/semantics.

### 10.1. Vector Example on RedisJSON

3-dimensional index for learning purposes only:

~~~redis
FT.CREATE idx:catalog:vector ON JSON
  PREFIX 1 catalog:vector:
  SCHEMA
    $.name AS name TEXT
    $.category AS category TAG
    $.embedding AS embedding VECTOR HNSW 6
      TYPE FLOAT32
      DIM 3
      DISTANCE_METRIC COSINE
~~~

**6** is the number of name-value arguments in the VECTOR declaration: TYPE FLOAT32, DIM 3, DISTANCE_METRIC COSINE.

~~~bash
redis-cli JSON.SET catalog:vector:1001 '$' \
  '{"name":"Tai nghe Bluetooth","category":"audio","embedding":[0.1,0.2,0.3]}'

redis-cli JSON.SET catalog:vector:1002 '$' \
  '{"name":"Ban phim co","category":"computer","embedding":[0.4,0.2,0.1]}'
~~~

This example assumes Redis Search/JSON supports indexing embeddings from numeric JSON arrays per the schema. In production, DIM is typically hundreds or thousands; **DIM must strictly match stored and queried vectors**.

### 10.2. VECTOR on Hash Storing Binary Blobs

~~~redis
FT.CREATE idx:catalog:vector-hash ON HASH
  PREFIX 1 catalog:vector-hash:
  SCHEMA
    name TEXT
    embedding VECTOR FLAT 6
      TYPE FLOAT32
      DIM 3
      DISTANCE_METRIC COSINE
~~~

With Hash, embeddings are typically **binary blobs of type FLOAT32**. A 3D vector is **3 × 4 = 12 bytes** of float payload excluding overhead. A String containing characters **[0.1,0.2,0.3]** is not valid 12-byte FLOAT32 data.

## 11. KNN and Hybrid Queries

Nearest-neighbor vector query example:

~~~text
FT.SEARCH idx:catalog:vector
  '*=>[KNN 3 @embedding $query_vec AS vector_distance]'
  PARAMS 2 query_vec <FLOAT32_BINARY_BLOB>
  SORTBY vector_distance ASC
  DIALECT 2
~~~

This is a **syntax template**, not a command you can type verbatim: **<FLOAT32_BINARY_BLOB>** must be replaced with properly formatted **binary data** for the vector, not a String placeholder.

Components:

1. **KNN 3**: find three candidates for the query vector.
2. **@embedding**: VECTOR field in the schema.
3. **$query_vec**: parameter name holding the binary vector.
4. **AS vector_distance**: alias for the distance score.
5. **SORTBY vector_distance ASC**: prioritizes smaller distances.

### 11.1. Combining TAG Filters and Vectors

~~~text
FT.SEARCH idx:catalog:vector
  '(@category:{audio})=>[KNN 3 @embedding $query_vec AS vector_distance]'
  PARAMS 2 query_vec <FLOAT32_BINARY_BLOB>
  SORTBY vector_distance ASC
  DIALECT 2
~~~

This is **hybrid search**. Selecting candidates by category and finding nearest vectors within that scope differs from taking the top 3 vectors across the whole index and filtering category **afterward**, since post-filtering might leave fewer than three audio products.

### 11.2. Versioning Embedding Models

Two embedding models with the same dimensionality do not necessarily share the same semantic space. Never mix embeddings from multiple models in the same field/index assuming distances remain meaningful.

Version fields/indexes such as **embedding_v1** and **embedding_v2**, plan to re-embed all documents, and gradually switch the query path after comparing quality.

### 11.3. HNSW Is Approximate Search

Do not claim HNSW results are always **exact top-k**. Measure recall@k against a FLAT baseline, latency, memory, and index update time, choosing configurations suited to your workload.

## 12. Encoding FLOAT32 in Java

Java example producing a little-endian FLOAT32 binary blob:

~~~java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

public final class VectorCodec {
    private VectorCodec() {}

    public static byte[] encodeFloat32(float[] values) {
        if (values == null || values.length == 0) {
            throw new IllegalArgumentException("Empty vector");
        }

        ByteBuffer buf = ByteBuffer
            .allocate(values.length * Float.BYTES)
            .order(ByteOrder.LITTLE_ENDIAN);

        for (float v : values) {
            if (!Float.isFinite(v)) {
                throw new IllegalArgumentException("Non-finite vector value");
            }
            buf.putFloat(v);
        }

        return buf.array();
    }
}
~~~

Check:

- Element count equals **DIM**.
- Numeric type matches index **TYPE**; FLOAT32 and FLOAT64 differ.
- Byte order is compatible with the engine/client.
- Finite values only, no NaN/Infinity unless handled by the application.
- Same embedding model and preprocessing at both index time and query time.

This example is an **encoding function** and does not execute Redis commands yet. Isolate the codec to test byte length, round-trip behavior, and endianness.

## 13. Document Updates and Indexing Lifecycle

Once a Search index exists, source updates like **HSET**, **HDEL**, **JSON.SET**, and key deletions update search results according to the index mechanism.

Example:

~~~bash
redis-cli HSET catalog:hash:1001 price 999000

redis-cli FT.SEARCH idx:catalog:hash \
  '@category:{audio} @price:[0 1000000]' \
  DIALECT 2
~~~

The document is expected to appear under the new price once the change has been indexed. However, do not claim **strict read-after-write visibility** across every deployment/backfill/topology. Synchronization behavior depends on version and configuration.

### 13.1. Backfilling Existing Data

When FT.CREATE runs after millions of documents are already stored, the engine must scan and index source data. Initial indexing might not finish immediately when FT.CREATE returns success.

Recommended steps:

1. Check expected source/key counts.
2. Call **FT.INFO** to monitor version-specific status and metrics.
3. Run FT.SEARCH against known test documents.
4. Compare indexed doc counts against valid source data.
5. Shift traffic only when readiness criteria are met.

### 13.2. Indexing Failures

If a NUMERIC price field contains the string **free**, Search cannot parse it as a number. If a JSONPath selects no value, the corresponding field cannot contribute properly to the index.

~~~bash
redis-cli FT.INFO idx:catalog:hash
redis-cli HGETALL catalog:hash:1001
redis-cli FT.SEARCH idx:catalog:hash '*' \
  NOCONTENT LIMIT 0 10 DIALECT 2
~~~

Some versions of FT.INFO report indexing error metrics, document counts, and scan progress; exact field names are not guaranteed identical across versions. Do not rely on HSET returning OK to assert a document has all fields indexed.

### 13.3. TTL and Eviction

TTL applies to the **source document key**, not individual indexed fields. When a key disappears due to TTL expiration, DEL, or eviction, the document is no longer live data served by Search.

If using Search as a rebuildable cache, plan a rebuild procedure. If Redis holds critical data, pick appropriate maxmemory-policy and persistence settings; **noeviction** prevents intentional eviction but causes writes to fail with OOM when RAM is full.

## 14. Optimizing Memory and Latency

Factors affecting cost:

- Number of documents and indexed fields.
- Number of tokens in TEXT, vocabulary frequency, stemming/positions features.
- TAG cardinality and label distribution.
- NUMERIC/GEO structures.
- SORTABLE adds overhead.
- VECTOR dimensions, vector count, FLAT/HNSW, and graph parameters.
- HSET/JSON.SET frequency and reindexing cost.
- Number of matched documents and RETURN payload size.

A **1536-dimensional FLOAT32** embedding requires **1536 × 4 = 6144 bytes** just for vector data before overhead. HNSW also uses RAM for graph/index metadata. Never size an instance by summing raw JSON document sizes while ignoring index memory.

### 14.1. Benchmark Design

| Metric | What to Check |
| --- | --- |
| RAM before/after FT.CREATE | Index overhead |
| Backfill duration | Window while index is incomplete |
| Query latency p50/p95/p99 | Search SLAs |
| Write throughput | Write amplification |
| Search payload bytes | Network/client cost |
| Indexing errors | Data violating schema |
| Recall@k | ANN quality relative to baseline |
| Document count | Index coverage |
| Redis CPU/SLOWLOG | Server bottlenecks |

Do not measure a single small query over 100 documents and extrapolate performance to millions of documents under high concurrency.

## 15. Schema Changes and Index Management

### 15.1. Adding Fields with FT.ALTER

Redis Search can support:

~~~redis
FT.ALTER idx:catalog:hash SCHEMA ADD rating NUMERIC SORTABLE
~~~

This works for certain field additions; **do not assume FT.ALTER can change every existing field type** or handle every complex migration without disruption. Check version support and how existing data is handled.

### 15.2. Versioned Indexes and Aliases

Convention:

~~~text
idx:catalog:v1
idx:catalog:v2
alias:catalog:active
~~~

Workflow:

1. Create index v2 with the new schema.
2. Backfill/reindex and measure FT.INFO, sample queries, RAM, and latency.
3. Compare v1/v2 results.
4. Switch the alias or application configuration to v2.
5. Keep v1 for rollback if needed.
6. Delete the old index only once safe.

Alias commands typically include **FT.ALIASADD**, **FT.ALIASUPDATE**, and **FT.ALIASDEL** when supported by the environment.

### 15.3. Caution with FT.DROPINDEX DD

~~~redis
FT.DROPINDEX idx:catalog:hash
~~~

deletes the index according to server syntax. However:

~~~redis
FT.DROPINDEX idx:catalog:hash DD
~~~

can **delete the indexed source documents as well**. Never use **DD** when the goal is merely rebuilding a Search schema without key-deletion approval, backups, and a restore procedure.

## 16. Redis Cluster and Multi-Tenancy

**PREFIX is not a hash slot**. Two keys with the same prefix:

~~~text
catalog:hash:1001
catalog:hash:1002
~~~

are not guaranteed to live in the same Redis Cluster slot.

Hash tags:

~~~text
catalog:{tenant42}:1001
catalog:{tenant42}:1002
~~~

are designed to route to the same slot based on the substring in braces, but can create a hot shard if a tenant grows too large.

Redis Search's ability to perform distributed search across shards **depends on distribution, version, and topology**. Do not assume every Redis Cluster supports global scatter/gather FT.SEARCH without verifying your specific deployment.

### 16.1. Separate Indexes vs. Shared Index?

| Model | Pros | Cons |
| --- | --- | --- |
| One index per tenant | Easy query and lifecycle isolation | Many indexes create management overhead |
| Shared index, tenantId TAG | Reuses a single schema | Every query must enforce tenant filter and access control |
| Partitioned by domain/shard | Supports large data scale | Requires aggregating multiple results and handling consistency |

With a shared index, queries can contain:

~~~text
@tenantId:{tenant42} @category:{audio}
~~~

**tenant42 must come from the authenticated identity**, never accepted arbitrarily from user input. TAG filters and PREFIX do not replace ACL/API authorization; always test for cross-tenant data leaks.

## 17. Java with StringRedisTemplate: Writing Hashes and Calling Search

### 17.1. Writing Source Documents

~~~java
import java.util.Map;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class ProductWriter {
    private final StringRedisTemplate redis;

    public ProductWriter(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public void save(String id, String name, String category,
                     long price, int stock) {
        if (price < 0 || stock < 0) {
            throw new IllegalArgumentException("Invalid product values");
        }
        String key = "catalog:hash:" + id;
        redis.opsForHash().putAll(key, Map.of(
            "name", name,
            "category", category,
            "price", Long.toString(price),
            "stock", Integer.toString(stock)
        ));
    }
}
~~~

An index with the right PREFIX/SCHEMA uses those source fields. There is no need to write a separate duplicate index document on every HSET.

### 17.2. FT.SEARCH via RedisConnection.execute

~~~java
import java.nio.charset.StandardCharsets;
import org.springframework.data.redis.core.RedisCallback;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class ProductSearch {
    private final StringRedisTemplate redis;

    public ProductSearch(StringRedisTemplate redis) {
        this.redis = redis;
    }

    private static byte[] b(String value) {
        return value.getBytes(StandardCharsets.UTF_8);
    }

    public Object findAudioProducts() {
        return redis.execute((RedisCallback<Object>) connection ->
            connection.execute(
                "FT.SEARCH",
                b("idx:catalog:hash"),
                b("@category:{audio} @price:[0 2000000]"),
                b("SORTBY"), b("price"), b("ASC"),
                b("LIMIT"), b("0"), b("10"),
                b("DIALECT"), b("2")
            )
        );
    }
}
~~~

This is a low-level example showing the raw command clearly. **Object** may contain nested RESP structures or byte arrays depending on client/protocol; in production, parse the response and return a stable DTO instead of returning raw Object over HTTP.

Also enforce ACLs, timeouts, key/index names, escaped queries, and limits. If your Java library provides a typed Search API, prefer using that API.

### 17.3. Sending KNN Queries with FLOAT32 Blobs

~~~java
import java.nio.charset.StandardCharsets;
import org.springframework.data.redis.core.RedisCallback;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class VectorSearch {
    private final StringRedisTemplate redis;

    public VectorSearch(StringRedisTemplate redis) {
        this.redis = redis;
    }

    private static byte[] b(String value) {
        return value.getBytes(StandardCharsets.UTF_8);
    }

    public Object findNearest(float[] embedding) {
        if (embedding == null || embedding.length != 3) {
            throw new IllegalArgumentException("Expected DIM 3");
        }
        byte[] blob = VectorCodec.encodeFloat32(embedding);

        return redis.execute((RedisCallback<Object>) connection ->
            connection.execute(
                "FT.SEARCH",
                b("idx:catalog:vector"),
                b("*=>[KNN 3 @embedding $vec AS distance]"),
                b("PARAMS"), b("2"), b("vec"), blob,
                b("SORTBY"), b("distance"), b("ASC"),
                b("DIALECT"), b("2")
            )
        );
    }
}
~~~

This matches the DIM 3 index in Section 10; real systems must substitute DIM per the embedding model, parse responses, and check permissions. **Do not convert the blob to a UTF-8 String**, as binary data must reach Redis intact.

## 18. Diagnostic Runbook

~~~bash
redis-cli TYPE catalog:hash:1001
redis-cli HGETALL catalog:hash:1001
redis-cli JSON.GET catalog:json:1001 '$'

redis-cli FT.INFO idx:catalog:hash
redis-cli FT.INFO idx:catalog:json

redis-cli FT.SEARCH idx:catalog:hash '*' \
  NOCONTENT LIMIT 0 20 DIALECT 2

redis-cli FT.SEARCH idx:catalog:hash \
  '@category:{audio}' DIALECT 2

redis-cli INFO memory
redis-cli SLOWLOG GET 10
~~~

| Symptom | What to Check | Resolution |
| --- | --- | --- |
| Unknown command FT.CREATE | Search unavailable or blocked by ACL | Check commands and deployment |
| Unknown command JSON.SET | RedisJSON unsupported | Check Redis distribution/version |
| HGETALL has data but search misses it | Prefix, source type, indexing lag | FT.INFO, inspect schema and key |
| JSON nested field fails to match | Wrong JSONPath/AS | JSON.GET and FT.CREATE schema |
| TAG query with spaces fails to match | Escaping/separator | Query builder and DSL tests |
| Vietnamese TEXT matches poorly | Analyzer/normalization | Normalize and test tokenizer |
| SORTBY errors | Field alias/SORTABLE | Check schema |
| Vector query reports invalid blob | DIM, TYPE, byte order | Test codec, 4 bytes per FLOAT32 |
| Poor KNN quality | Model mismatch, metric, ANN recall | Benchmark FLAT vs. HNSW |
| RAM grows too fast | Indexing too many fields/vectors | Trim schema, capacity planning |
| Old documents missing from index | Backfill unfinished | Monitor index progress |
| Cross-tenant result leak | Missing enforced tenant filter | Audit authorization |
| Recent updates lost after failover | Replication/persistence lag | Reconcile with source of truth |

SLOWLOG does not reflect full network/client queueing. Measure end-to-end latency in Java alongside Redis CPU, RAM, index size, and query throughput.

## 19. Case Study: Product Search on Redis Search

An e-commerce application has:

- 2 million products.
- ~20 attributes per product.
- 80% of queries filter by category, price, stock, and name.
- 20% of queries recommend similar items via embeddings.
- The product database is the **source of truth**, and Redis is the search-serving layer.

Architecture:

~~~mermaid
flowchart TD
    A["Product database"] --> B["Outbox / change sync"]
    B --> C["Redis Hash or JSON"]
    C --> D["Search index TEXT/TAG/NUMERIC"]
    C --> E["Vector index"]
    F["Search API"] --> G{"Query type?"}
    G -->|Metadata and text| D
    G -->|Semantic/hybrid| E
    D --> H["Result DTO"]
    E --> H
~~~

Implementation plan:

1. Category/tenantId as TAG; price/stock as NUMERIC; name as TEXT.
2. Mark SORTABLE only on fields that need sorting.
3. Embeddings in a separate field with model version and separate vector index when needed.
4. Benchmark index size and query latency on production-like data.
5. Use index aliases/versioning for schema changes.
6. Sync Redis via outbox/events with a rebuild workflow.
7. Never allow users to arbitrarily access another tenant's documents.
8. At checkout, verify prices/stock from the **source database**, never assuming Search results have absolute transactional freshness.

## 20. Hands-On Exercises on Local or Staging Redis

Steps apply only to instances with Search/RedisJSON support and the **lab:** prefix. Never test DROPINDEX DD on production data.

### Exercise 1 — Hash Index and Price Range Query

~~~bash
redis-cli HSET lab:hash:product:1 \
  name "Tai nghe khong day" category audio price 1500000 stock 7
redis-cli HSET lab:hash:product:2 \
  name "Loa Bluetooth" category audio price 990000 stock 3

redis-cli FT.CREATE idx:lab:hash \
  ON HASH PREFIX 1 lab:hash:product: \
  SCHEMA name TEXT category TAG price NUMERIC SORTABLE stock NUMERIC

redis-cli FT.SEARCH idx:lab:hash \
  '@category:{audio} @price:[0 1200000]' \
  SORTBY price ASC DIALECT 2
~~~

Predict which product is returned, then explain why the server does not have to HGETALL every key to filter in Java.

### Exercise 2 — JSONPath and TAG Arrays

~~~bash
redis-cli JSON.SET lab:json:product:1 '$' \
  '{"name":"Tai nghe Bluetooth","category":"audio","price":1200000,"tags":["wireless","portable"],"manufacturer":{"name":"ExampleCo"}}'

redis-cli FT.CREATE idx:lab:json \
  ON JSON PREFIX 1 lab:json:product: \
  SCHEMA \
    '$.name' AS name TEXT \
    '$.category' AS category TAG \
    '$.price' AS price NUMERIC SORTABLE \
    '$.tags[*]' AS tags TAG

redis-cli FT.SEARCH idx:lab:json \
  '@tags:{portable}' DIALECT 2
~~~

Compare **$.tags[\*]** as a JSONPath in the schema with **@tags:{portable}** as TAG search syntax.

### Exercise 3 — TEXT vs. TAG

Test a name query containing the phrase **Tai nghe**, and a category query matching **audio**. Explain why name should be TEXT while category should be TAG. Also test accented and unaccented Vietnamese names to inspect actual analyzer behavior.

### Exercise 4 — SORTABLE and Pagination

Fetch 10 products by ascending price. Try changing a product's price between fetching two pages. Why does offset pagination not guarantee a consistent snapshot?

### Exercise 5 — Backfill

In a new namespace, write hundreds of Hashes before creating the index. Monitor FT.INFO and compare FT.SEARCH results. Design readiness criteria before opening traffic.

### Exercise 6 — Vector DIM 3

Create an HNSW DIM 3 Vector index, write two JSON documents with 3-number embedding arrays, and use VectorCodec to send a 12-byte FLOAT32 blob. Try an 8-byte blob and explain the DIM mismatch error.

### Exercise 7 — Safe Schema Change

Suppose category needs to change from TEXT to TAG. Outline the process to create idx:v2, verify results, switch the alias, and roll back. Explain why **FT.DROPINDEX ... DD** risks deleting source data.

### Exercise 8 — Multi-Tenant Search

Design Search for 300 tenants with 10,000 products each. Compare one index per tenant vs. a shared index with tenantId TAG, how to enforce permission filters, capacity, and zero-leakage requirements.

### Self-Assessment Questions

1. How does FT.CREATE ON HASH differ from ON JSON in declaring fields?
2. Does PREFIX force all keys into the same Redis Cluster slot?
3. When should Hash be chosen over RedisJSON?
4. Why should category be TAG while name is usually TEXT?
5. What two distinct needs do NUMERIC and SORTABLE serve?
6. What data does JSONPath $.tags[\*] help index?
7. Why does HGETALL/JSON.GET succeeding not guarantee a document is in the index?
8. What issues can arise if a NUMERIC price contains the string unknown?
9. How does FT.SEARCH @category:{audio} differ from a TEXT query?
10. What must be considered regarding initial indexing when running FT.CREATE on existing data?
11. Should every field be indexed "just in case it's needed later"?
12. When making major schema changes, what benefits do versioned indexes and aliases provide?
13. How is FT.DROPINDEX with DD dangerous?
14. How do FLAT and HNSW differ in recall/latency/RAM?
15. How do DIM and TYPE affect vector queries?
16. How many bytes does a 3-dimensional FLOAT32 embedding require?
17. How does hybrid TAG + KNN differ from filtering after top-k vector retrieval?
18. Why can two embedding models with the same DIM still be incompatible?
19. What must raw FT.SEARCH in Java watch out for when parsing RESP?
20. Can PREFIX/TAG replace tenant authorization checks?
21. How do documents expiring via TTL or eviction affect Search?
22. When there is a price discrepancy between Redis Search and the database, which data should checkout use?

**Key takeaway:** indexes on **Hash** select flat fields, indexes on **JSON** select JSONPath and aliases; both serve **TEXT/TAG/NUMERIC/GEO/VECTOR** queries within a PREFIX scope. To design effectively, pick only the fields that need indexing, understand SORTABLE and vector costs, verify backfills, define TTL/eviction and schema versioning policies, and protect tenants and authoritative business data. Only with these rules in place does FT.SEARCH become a stable, explainable, and long-term maintainable search component.
