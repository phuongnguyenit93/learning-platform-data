# Designing Index Names, Key Prefixes, and Data Scope

When using Redis as a vector store for Spring AI, each `Document` is stored as a Redis JSON document and indexed by Redis Search for vector search. An application may have multiple datasets: development and production documents, tenant datasets, domain-based collections, or multiple embedding versions. If index names and key prefixes are chosen arbitrarily, an index may scan keys from another application by mistake, one tenant's data may appear in another tenant's scope, or two vector stores with different schemas may end up indexing the same keyspace.

In the **SPRING_AI_EMBEDDINGS_VECTOR_STORE** module, it is important to distinguish the Redis Search index name, the key prefix, and data-scoping conditions. These are three related concepts with different roles. Designing them by convention helps organize the keyspace, isolate environments, scope tenants, manage index lifecycles, and switch embedding profiles safely.

## 1. How does RedisVectorStore store data?

Spring AI's `RedisVectorStore` uses RedisJSON to store document content, metadata, and vector embeddings. Redis Search creates an index over JSON documents whose keys match the configured prefix, then performs KNN search, range search, or full-text search depending on configuration.

The storage flow can be visualized as follows:

```mermaid
flowchart TD
    A[Document: id, text, metadata] --> B[EmbeddingModel]
    B --> C[Vector embedding]
    A --> D[Redis JSON document]
    C --> D
    D --> E[Redis key with prefix]
    E --> F[Redis Search index]
    F --> G[KNN / range / text search]
```

An example key might look like `kb:prod:acme:docs:chunk-0007`. The Redis Search index is created with its own name and a `PREFIX` configuration to select which keys to index. Spring AI manages document writes and queries through `RedisVectorStore`; the application does not need to manually build JSON or invoke `FT.CREATE` in normal flows when schema initialization is enabled.

Redis requires Redis Search and RedisJSON. Redis 8 and later include these modules built-in; for older Redis versions, Redis Stack or a distribution with the appropriate modules is needed. Verify the capabilities supported by your deployed Redis service before configuring Spring AI.

## 2. Distinguishing index name and key prefix

The two most important properties of `RedisVectorStore` are:

| Property | Meaning | Default value in Spring AI 2.1.0 |
|---|---|---|
| `index-name` | Name of the Redis Search index holding the schema and vector index | `spring-ai-index` |
| `prefix` | Prefix of Redis keys indexed across the keyspace | `embedding:` |

**Index name** is the name of the search object managed by Redis Search. It is used in commands such as `FT.INFO`, `FT.SEARCH`, and `FT.DROPINDEX`.

**Key prefix** defines the group of Redis keys watched by the index. Redis Search uses the `PREFIX` option when creating an index to index only keys starting with that prefix. For example, the prefix `kb:prod:acme:docs:` matches the key `kb:prod:acme:docs:chunk-0007`.

Changing the index name does not automatically isolate a data region if two indexes still use the same prefix. Redis Search can create multiple indexes over the same keyspace, each with its own schema and configuration. Conversely, changing the prefix changes the set of keys visible to the index. Therefore, when isolating collections or tenants, design both the index name and the prefix.

Do not use the exact same string for both properties just because they are related. The index name should describe the purpose and schema version; the prefix should describe the key namespace.

## 3. Index naming conventions

Index names should be short, stable, and clearly express the data scope. A manageable pattern is:

```text
<domain>-<environment>-<scope>-<schema-version>-idx
```

Examples:

| Index name | Scope |
|---|---|
| `knowledge-dev-shared-v1-idx` | Shared documents in the development environment |
| `knowledge-prod-shared-v1-idx` | Shared documents in production |
| `knowledge-prod-acme-v1-idx` | Dedicated data for tenant `acme` |
| `knowledge-prod-acme-v2-idx` | New index during a schema or embedding profile upgrade |

Recommended conventions to apply:

- Use lowercase letters, digits, and hyphens for ease of use in CLIs, logs, and configuration.
- Explicitly include the environment such as `dev`, `test`, `staging`, `prod` when environments share a Redis deployment.
- Include the tenant or collection in the index name when each scope has its own index.
- Add a version when changing schema, dimensions, metric, or embedding profile in an incompatible way.
- Do not include sensitive data such as email addresses, usernames, or personal information in names.
- Do not change the index name currently used by an application without a migration and data verification plan.

The index name must be unique within the Redis database where Redis Search manages indexes. If the name already exists, index creation will fail with an error. Before enabling `initialize-schema`, verify that the application is connecting to the right Redis database and that the index name is not already used by another component with a different schema.

## 4. Key prefix conventions

A prefix should describe the data namespace and end with a delimiter, typically a colon `:`. Examples:

```text
kb:dev:shared:docs:
kb:prod:shared:docs:
kb:prod:tenant:acme:docs:
kb:prod:tenant:globex:docs:
```

A trailing delimiter prevents unintended prefix collisions. Using `tenant:acme` without a trailing `:` could also match keys like `tenant:acme2:...`. Using `tenant:acme:` keeps namespace boundaries unambiguous.

When choosing a prefix, consider:

1. **Environment:** separate `dev` and `prod` so indexes do not accidentally scan keys from another environment.
2. **Domain:** use separate namespaces for knowledge base, products, FAQs, or conversation data.
3. **Tenant:** include a tenant ID if each tenant has its own keyspace.
4. **Version:** include a version if two indexes must coexist during migration.
5. **Stability:** avoid putting timestamps or random values into prefixes, as this makes index management and cleanup harder.

An example full key might be:

```text
kb:prod:tenant:acme:v1:docs:<document-id>
```

Spring AI uses the prefix as the leading string for the document's Redis key. The document ID is appended according to the implementation's mechanism; check actual keys in a development environment with `SCAN MATCH` instead of assuming the exact final key format across all versions.

## 5. Configuring index name and prefix in Spring Boot

Spring AI provides properties under the `spring.ai.vectorstore.redis.*` namespace. Example configuration for a shared index in a development environment:

```yaml
spring:
  data:
    redis:
      host: ${REDIS_HOST:localhost}
      port: ${REDIS_PORT:6379}
      username: ${REDIS_USERNAME:default}
      password: ${REDIS_PASSWORD:}
      client-type: jedis
  ai:
    vectorstore:
      redis:
        initialize-schema: true
        index-name: knowledge-dev-shared-v1-idx
        prefix: kb:dev:shared:v1:docs:
        dimensions: 1536
        distance-metric: COSINE
        vector-algorithm: HNSW
        hnsw-m: 16
        hnsw-ef-construction: 200
        hnsw-ef-runtime: 10
```

In this example:

- `index-name` sets the name for the Redis Search index.
- `prefix` restricts the keyspace indexed by this index.
- `dimensions` must match the output of `EmbeddingModel`.
- `distance-metric` and `vector-algorithm` define how vectors are searched.
- `initialize-schema: true` instructs Spring AI to create the schema/index at startup.

`initialize-schema` defaults to `false`. If the index does not exist yet and the application queries immediately, Redis Search may return `SEARCH_INDEX_NOT_FOUND`. Enabling initialization in development helps create indexes quickly; in production, index creation and updates should follow a controlled deployment process.

Spring AI's Redis modules currently use Jedis. When an application has both Jedis and Lettuce on the classpath, check `spring.data.redis.client-type` and configure the connection factory according to the starter version in use. Do not copy properties from a different Spring AI version without checking its corresponding documentation.

## 6. Manual configuration with RedisVectorStore.Builder

If you need direct control over the index name, prefix, or algorithm, you can create the bean via the builder:

```java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.redis.RedisVectorStore;
import org.springframework.ai.vectorstore.redis.RedisVectorStore.Algorithm;
import org.springframework.ai.vectorstore.redis.RedisVectorStore.DistanceMetric;
import redis.clients.jedis.RedisClient;

@Bean
VectorStore knowledgeVectorStore(
        RedisClient jedisClient,
        EmbeddingModel embeddingModel) {

    return RedisVectorStore.builder(jedisClient, embeddingModel)
        .indexName("knowledge-prod-shared-v1-idx")
        .prefix("kb:prod:shared:v1:docs:")
        .vectorAlgorithm(Algorithm.HNSW)
        .distanceMetric(DistanceMetric.COSINE)
        .initializeSchema(false)
        .build();
}
```

In production, the example disables `initializeSchema` because the index is provisioned beforehand by an infrastructure deployment step. This bean should only be used for the intended Redis deployment/database and chosen namespace. Do not create multiple beans sharing the same prefix with different dimensions or schemas unless intentional, as the indexes may observe the same set of keys and some vectors will not fit the other index's schema.

## 7. Choosing data scope: shared or isolated?

There are three common strategies. The choice depends on tenant count, data scale, isolation requirements, and operational cost.

| Strategy | Index and prefix | How data is scoped | When suitable |
|---|---|---|---|
| Single shared index | One index and one prefix for multiple tenants | Metadata filter by tenant and permissions | Many tenants, uniform schema, simple management needed |
| Separate index/prefix per tenant or collection | Each scope has its own index name and prefix | Keyspace is separated at indexing time | Moderate tenant count, independent configuration or lifecycle needed |
| Separate Redis deployment/cluster | Separate Redis endpoint and namespace | Infrastructure, credential, and ACL boundaries | High isolation requirements, differing load or operational policies |

### Single shared index with tenant metadata

With the shared index model, all documents reside in the same keyspace but must include `tenantId` metadata. When querying, the application always combines the tenant condition with other business conditions.

```java
@Bean
List<RedisVectorStore.MetadataField> redisMetadataFields() {
    return List.of(
        RedisVectorStore.MetadataField.tag("tenantId"),
        RedisVectorStore.MetadataField.tag("status"),
        RedisVectorStore.MetadataField.numeric("publishedYear")
    );
}
```

When searching:

```java
SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(5)
    .filterExpression(
        "tenantId == 'acme' && status == 'PUBLISHED'"
    )
    .build();

List<Document> results = vectorStore.similaritySearch(request);
```

Redis requires declaring metadata fields used in filters beforehand along with their `TAG`, `NUMERIC`, or `TEXT` type. Undeclared fields may cause queries to be rejected. `TAG` suits categorical values and exact matching such as tenant, status, or document type; `NUMERIC` is for numbers and ranges; `TEXT` is for full-text search.

The `tenantId` value in the example must come from a server-side authenticated principal. Do not accept a tenant ID from a query parameter and use it directly as a security condition. Metadata filters help restrict retrieval, but they do not replace authentication, authorization, or Redis ACLs.

### Separate index and prefix per tenant

If each tenant has its own schema, dimensions, lifecycle, or data policy, each can be assigned its own:

```text
Tenant acme:
  index-name = knowledge-prod-acme-v1-idx
  prefix     = kb:prod:tenant:acme:v1:docs:

Tenant globex:
  index-name = knowledge-prod-globex-v1-idx
  prefix     = kb:prod:tenant:globex:v1:docs:
```

The `knowledge-prod-acme-v1-idx` index only watches keys with `acme`'s prefix; `globex`'s index watches a different keyspace. This reduces the risk of cross-tenant queries due to a missing filter, while allowing a single tenant's index to be replaced independently. On the other hand, index count and management overhead scale with the number of tenants; Redis Search consumes memory and resources to maintain each schema/index.

Do not create one index per user when the count is very large without evaluating cost. With many small tenants sharing the same schema, a shared index with filters can be easier to operate.

### Separating Redis deployments or clusters

For data requiring strong isolation, separate Redis deployments/clusters and credentials by tenant group or customer. Redis logical databases and key prefixes help organize namespaces, but prefixes alone should not be treated as a security boundary. ACLs, network policies, credentials, and Redis access permissions must be designed independently.

## 8. Metadata fields and index schema

Redis Search does not automatically turn every metadata entry into a filterable field of every type. `RedisVectorStore.MetadataField` lets you declare fields and their types when creating the index:

| Metadata type | Purpose | Examples |
|---|---|---|
| `TAG` | Categorical values, exact matching, or sets | `tenantId`, `status`, `department` |
| `NUMERIC` | Numeric comparisons and ranges | `publishedYear`, `priority`, `page` |
| `TEXT` | Full-text search on text fields | `description`, `title` if text search is needed |

Example:

```java
List<RedisVectorStore.MetadataField> fields = List.of(
    RedisVectorStore.MetadataField.tag("tenantId"),
    RedisVectorStore.MetadataField.tag("documentType"),
    RedisVectorStore.MetadataField.numeric("publishedYear"),
    RedisVectorStore.MetadataField.text("summary")
);
```

Declare only fields that genuinely need filtering or text search. Adding a field to an existing index schema may require recreating the index; updating the metadata field bean without updating the index does not guarantee the new field is searchable. Spring AI also warns that undeclared metadata may be missing when reading results; declare fields that need to be returned as well, not just fields used in filters.

## 9. Overly broad prefixes and risk of indexing unintended data

Redis Search applies prefixes using starts-with matching. If a prefix is too broad, the index may scan JSON keys that do not belong to the vector store. For example, a prefix `app:` could match all of:

```text
app:kb:chunk:001
app:session:123
app:cache:answer:456
```

If the index schema expects vector fields that session/cache entries lack, those keys may not be indexed properly or may trigger indexing errors. Choose a specific prefix, such as `app:kb:prod:docs:` instead of just `app:`.

Avoid overlapping prefixes across vector stores with different schemas. For example, `kb:prod:` and `kb:prod:tenant:acme:` have a prefix relationship; an index using the broader prefix can see keys belonging to the narrower index. If nested indexes are needed, define the goal clearly and verify each schema rather than sharing a keyspace by accident.

## 10. Redis Cluster and key placement

With Redis Cluster, consider how Redis Search distributes indexes and documents across shards. The `FT.CREATE` command documentation notes that in cluster deployments without a coordinator, documents belonging to an index must reside on the same shard as the index; hash tags in Redis keys can be used to control slot placement. Native Redis example:

```text
doc:1{kb-acme}
doc:2{kb-acme}
doc:3{kb-acme}
```

Keys sharing the `{kb-acme}` hash tag are placed in the same hash slot. If deploying Redis Cluster, confirm that your Redis Search, Redis Cloud/Software version, and coordinator mechanism support the desired distribution model. Do not blindly add hash tags to Spring AI prefixes without checking actual keys and distribution requirements; forcing all of a large tenant's data into a single slot can create hot spots.

## 11. Managing index and key prefix lifecycles

Indexes and document keys are two distinct objects. Dropping an index does not necessarily delete the document keys.

- `FT.INFO <index-name>` inspects prefix configuration, schema, and index statistics.
- `FT.SEARCH <index-name> * LIMIT 0 5` checks several currently indexed documents.
- `SCAN 0 MATCH <prefix>* COUNT 100` inspects keys in the namespace; use `SCAN` in batches rather than `KEYS` in production.
- `FT.DROPINDEX <index-name>` drops the index while keeping document keys by default.
- `FT.DROPINDEX <index-name> DD` drops the index along with the document keys managed by that index.

Be especially careful with `DD`. If the prefix is shared or the keyspace contains data that must be retained, dropping the index with documents can delete unintended data. Before cleanup, confirm the exact index, prefix, and key scope; back up or test in a staging environment.

When changing embedding dimensions or metadata schemas, create a new versioned index and prefix, re-ingest the data, verify, and then switch the application to the new index. Only schedule deletion of the old index and keys after confirming no readers or writers still use the old index.

## 12. Configuration verification checklist

Before putting a Redis vector store into use, verify in sequence:

1. Confirm Redis has Redis Search and RedisJSON, and the Spring AI client uses the proper connection configuration.
2. Confirm `index-name` is not already used by another schema in the same Redis database.
3. Confirm `prefix` matches only keys in the target collection and has a clear delimiter.
4. Confirm dimensions match the embedding model and metric/algorithm match query goals.
5. Declare `MetadataField` entries for fields needing filtering or text search.
6. Enable `initialize-schema` in test environments or provision the index through a controlled deployment process.
7. Write several sample `Document` items, inspect keys with `SCAN MATCH`, and inspect the index with `FT.INFO`.
8. Search with queries and metadata filters; confirm results belong strictly to the expected scope.
9. Check logs and `FT.INFO` to spot indexing errors, especially when vectors have mismatched dimensions.
10. Test the index deletion procedure in a test environment to understand how document keys are retained or deleted.

A vector whose dimensions do not match the index may still be written as a JSON document without being indexed for search. Therefore, simply seeing keys exist does not prove documents are ready for similarity search; verify `FT.INFO`, indexed document counts, and actual query results.

## 13. Common design mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Treating index name as if it were the key prefix | Index may still scan the old keyspace by mistake | Configure `index-name` and `prefix` separately |
| Prefix is too broad | Redis Search sees keys not belonging to the vector store | Use a specific prefix with a delimiter |
| Two different index schemas share a prefix | Same keys may be processed by multiple indexes with differing schemas/dimensions | Separate prefixes or intentionally design a shared index |
| Using a shared index but forgetting the tenant filter | Risk of returning cross-tenant data | Extract tenant from principal and enforce mandatory server-side filter |
| Filter field lacks `MetadataField` declaration | RedisVectorStore rejects the filter identifier | Declare field and exact TAG/NUMERIC/TEXT type before creating the index |
| Adding a metadata field while keeping the old index | New field is neither indexed nor returned | Recreate/migrate the index per version guidelines |
| Enabling schema initialization casually in production | Startup may collide with an existing index or wrong schema | Provision indexes in a controlled manner and review `initialize-schema` |
| Using `FT.DROPINDEX ... DD` on a shared prefix | May delete document keys that need to be kept | Verify namespace and drop the index without DD if only removing the index |

## 14. Conclusion

In Spring AI Redis VectorStore, `index-name` identifies the Redis Search index, while `prefix` defines the namespace of Redis keys watched by the index. Both properties must be designed together to isolate environments, collections, and tenants. For a shared index, use explicitly typed metadata fields and mandatory server-side tenant filters; for stricter isolation requirements, consider separate indexes/prefixes or dedicated Redis deployments. Verify actual prefixes, metadata schemas, dimensions, and index status before ingesting data. Managing index lifecycles separately from document keys makes migrations and cleanup safer.

## Official references

- [Spring AI Redis VectorStore](https://docs.spring.io/spring-ai/reference/api/vectordbs/redis.html)
- [Spring AI RedisVectorStore API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/redis/RedisVectorStore.html)
- [Redis FT.CREATE — Index name, PREFIX and SCHEMA](https://redis.io/docs/latest/commands/ft.create/)
- [Redis Index Management Best Practices](https://redis.io/docs/latest/develop/interact/search-and-query/best-practices/index-mgmt-best-practices/)
- [Redis FT.DROPINDEX](https://redis.io/docs/latest/commands/ft.dropindex/)
