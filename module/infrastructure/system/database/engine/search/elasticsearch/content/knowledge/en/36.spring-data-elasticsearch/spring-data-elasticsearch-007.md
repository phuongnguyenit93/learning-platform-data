# Managing Indices, Mappings, and Schema Ownership in Applications

Spring Data Elasticsearch maps Java entities into Elasticsearch documents and provides APIs to interact with indices, mappings, repositories, and templates. However, having annotations on an entity does not mean an application should automatically create or alter schemas in every environment. For production, it must be clearly defined who owns indices and mappings, what workflow deploys schema changes, and which permissions are granted to the runtime service.

An easily operable design typically separates three responsibilities: entities describe how the application reads and writes documents; migrations or the deployment platform create indices, mappings, templates, and lifecycle policies; and the runtime application only performs data operations within its granted permissions. Spring Data Elasticsearch can still generate mappings from annotations, but deciding when to apply mappings must belong to a controlled process.

## 1. Indices, mappings, and entities in Spring Data Elasticsearch

Elasticsearch stores documents in indices. Mappings define data types and how each field is indexed, searched, or aggregated. Spring Data Elasticsearch uses entity metadata to convert between Java objects and Elasticsearch documents.

| Component | Responsibility | Example |
|---|---|---|
| Java Entity | Describes application data structure | `Product`, `Order`, `Customer` |
| Mapping metadata | Maps Java fields to Elasticsearch fields | `String` as `keyword` or `text` |
| Index | Stores documents and inverted indices/doc values | `products-v1` |
| `IndexOperations` | Creates, deletes, checks indices, and reads/writes mappings | `operations.indexOps(Product.class)` |
| Repository/Operations | Reads and writes documents | `ProductRepository`, `ElasticsearchOperations` |
| Schema migration | Deploys versioned index/mapping changes | Create `products-v2`, reindex, and switch alias |

`@Document` identifies the index an entity binds to; `@Id` identifies the document ID; `@Field` controls mapping types and properties. When repositories initialize, Spring Data Elasticsearch can automatically create the index and mapping from metadata if configuration permits. This behavior should be decided intentionally per environment.

## 2. Declaring entities and mappings with annotations

Example product entity:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.annotations.Field;
import org.springframework.data.elasticsearch.annotations.FieldType;
import org.springframework.data.elasticsearch.annotations.InnerField;
import org.springframework.data.elasticsearch.annotations.MultiField;

import java.math.BigDecimal;
import java.time.Instant;

@Document(indexName = "products-v1", createIndex = false)
public class Product {

    @Id
    private String id;

    @MultiField(
        mainField = @Field(type = FieldType.Text, analyzer = "standard"),
        otherFields = {
            @InnerField(suffix = "keyword", type = FieldType.Keyword)
        }
    )
    private String name;

    @Field(type = FieldType.Keyword)
    private String sku;

    @Field(type = FieldType.Keyword)
    private String status;

    @Field(type = FieldType.Scaled_Float, scalingFactor = 100)
    private BigDecimal price;

    @Field(type = FieldType.Date)
    private Instant createdAt;

    // Constructors, getters, and setters omitted.
}
```

Key annotations:

| Annotation | Purpose |
|---|---|
| `@Document` | Binds the entity to an index name and mapping/index creation options |
| `@Id` | Marks the document ID (`_id`) |
| `@Field` | Declares Elasticsearch field type and attributes such as analyzer, format, store |
| `@MultiField` | Creates multiple indexing representations for the same value |
| `@InnerField` | Declares a multi-field subfield, e.g. `name.keyword` |
| `@Setting` | References index settings configuration, such as analyzers |
| `@Mapping` | References a custom JSON mapping when annotations are insufficient |
| `@Dynamic` | Controls dynamic mapping at entity or field level depending on version |
| `@Version` | Supports optimistic locking for documents when using appropriate version metadata |

Annotation attributes can vary across Spring Data Elasticsearch versions. Always use packages and APIs from the same dependency version managed by the Spring Boot BOM; do not mix annotations or client APIs from different major versions.

### Choosing field types based on query patterns

Mappings should not be chosen solely based on Java types. Consider how the application will search and aggregate:

| Requirement | Common Elasticsearch field type | Notes |
|---|---|---|
| Full-text search, analyzer/tokenization | `text` | Do not use directly for regular sorting/terms aggregations |
| Exact match, filter, sort, terms aggregation | `keyword` | Suitable for codes, statuses, normalized emails |
| Price, quantity, score | `integer`, `long`, `float`, `double`, `scaled_float` | Choose appropriate precision and range |
| Time | `date` or `date_nanos` | Standardize time zones and formats |
| IP address | `ip` | Supports IP/range queries |
| Nested objects with independent relationships | `nested` | Preserves relationships between fields within the same object |
| Simple objects | `object` | Child fields are flattened during indexing |

For example, `name` uses a multi-field for both full-text search via `name` and exact filtering/sorting via `name.keyword`. Price uses `scaled_float` with `scalingFactor = 100` to store accurately to two decimal places per application convention; choose the scaling factor based on business units and precision requirements. Do not create multi-fields for every field; only add subfields when a specific use case exists because each subfield increases indexing and storage overhead.

### Object and nested

Elasticsearch flattens object arrays by default. When preserving relationships between fields within each array element is required, use `nested`:

```java
public class Variant {
    @Field(type = FieldType.Keyword)
    private String color;

    @Field(type = FieldType.Keyword)
    private String size;
}

@Document(indexName = "products-v1", createIndex = false)
public class Product {
    @Id
    private String id;

    @Field(type = FieldType.Nested)
    private List<Variant> variants;
}
```

With `nested`, queries need `nested` queries and aggregations need appropriate `nested` aggregations. `nested` has higher storage and query costs than `object`; use it only when business logic needs to preserve relationships between fields of each element.

## 3. Dynamic mapping and controlling new fields

If an incoming document contains a field not yet in the mapping, dynamic mapping can infer its type automatically. This is convenient for experimental data but risky for events or documents with uncontrolled schema changes:

- A field can have its type inferred incorrectly from the first document.
- Dynamic field names can cause mapping explosion.
- Indices created at different times can end up with inconsistent mappings.
- New fields can appear without review for search, aggregations, or sensitive data.

One of the dynamic mapping modes can be selected:

| Mode | Behavior | When suitable |
|---|---|---|
| `true` | Automatically adds new fields to mapping | Flexible, controlled data |
| `false` | Does not add new fields to mapping; fields can still remain in `_source` | Want to retain data without indexing out-of-schema fields |
| `strict` | Rejects documents containing undeclared fields | Schemas requiring strict control |

For entities, the dynamic mode can be declared using the annotation supported in your active version, or configured directly in mapping JSON. Example Elasticsearch mapping:

```json
{
  "dynamic": "strict",
  "properties": {
    "sku": { "type": "keyword" },
    "name": { "type": "text" },
    "price": { "type": "scaled_float", "scaling_factor": 100 }
  }
}
```

`strict` helps detect producers sending invalid schemas early. However, if a system needs to store extensible attributes, allocate a `flattened` field or a well-structured object instead of letting arbitrary top-level fields appear.

## 4. Separating index settings from mappings

Mappings describe fields; index settings configure shard counts, replicas, analyzers, refresh intervals, and other index properties. Spring Data Elasticsearch supports declaring settings via `@Setting` or separate JSON files:

```java
@Document(indexName = "products-v1", createIndex = false)
@Setting(settingPath = "/elasticsearch/settings/products-settings.json")
@Mapping(mappingPath = "/elasticsearch/mappings/products-mapping.json")
public class Product {
    // fields
}
```

The files in the example must be placed in the application's classpath resources. `@Setting` and `@Mapping` help package configuration alongside source code, but do not by themselves resolve schema ownership or deployment ordering. If a platform team manages index templates and migrations, use these files as documentation/schema artifacts or have a migration job read them, rather than letting every application instance overwrite production configurations.

Example settings JSON declaring an analyzer:

```json
{
  "analysis": {
    "analyzer": {
      "product_name": {
        "type": "custom",
        "tokenizer": "standard",
        "filter": ["lowercase", "asciifolding"]
      }
    }
  }
}
```

The mapping for field `name` can reference analyzer `product_name`. The analyzer must exist in settings at index creation time. You cannot arbitrarily change the analyzer of an already indexed field without creating a new index and reindexing the data.

## 5. IndexOperations and ElasticsearchOperations

`ElasticsearchOperations` is the high-level API for entity/document operations. `IndexOperations` manages indices and mappings. Obtain `IndexOperations` from an entity class:

```java
import org.springframework.data.elasticsearch.core.ElasticsearchOperations;
import org.springframework.data.elasticsearch.core.IndexOperations;

public class ProductIndexService {
    private final ElasticsearchOperations operations;

    public ProductIndexService(ElasticsearchOperations operations) {
        this.operations = operations;
    }

    public void inspectIndex() {
        IndexOperations indexOps = operations.indexOps(Product.class);

        boolean exists = indexOps.exists();
        if (exists) {
            Map<String, Object> mapping = indexOps.getMapping();
            // Record or compare mapping against the desired schema.
        }
    }
}
```

Common operations:

| API | Purpose |
|---|---|
| `exists()` | Checks if the index exists |
| `create()` | Creates the index using provided or default settings |
| `createWithMapping()` | Creates the index along with the mapping generated from entity metadata |
| `putMapping()` | Updates the mapping with supported fields/metadata |
| `getMapping()` | Reads the current mapping |
| `getSettings(...)` | Reads index settings |
| `delete()` | Deletes the index |
| `refresh()` | Requests an index refresh |

Method overloads and return types depend on the Spring Data Elasticsearch version. Use the API reference for your installed dependency to confirm exact signatures.

### Creating an index with mapping

In a development environment or a migration job designated as schema owner, an index can be created from entity metadata:

```java
IndexOperations indexOps = operations.indexOps(Product.class);

if (!indexOps.exists()) {
    indexOps.createWithMapping();
}
```

Checking existence and then creating an index can encounter race conditions if multiple instances run concurrently. Therefore, execute this only inside a single migration job or a deployment step with a coordination lock. Do not let every application pod run the same logic on startup.

### Creating an index and applying a separate mapping

If mappings are managed by files or migration artifacts, you can explicitly separate the steps:

```java
IndexOperations indexOps = operations.indexOps(
    IndexCoordinates.of("products-v2")
);

if (!indexOps.exists()) {
    indexOps.create();
    indexOps.putMapping();
}
```

This snippet illustrates the idea of separating index creation and mapping application; when using a separate mapping file, use the overload accepting a mapping appropriate for your version or deploy via a migration REST request. With entity metadata, `createWithMapping()` is usually more concise.

## 6. Do Repositories create indices automatically?

Spring Data Elasticsearch can automatically create indices and mappings when repositories initialize if the entity enables `createIndex` and the index does not yet exist. `@Document` typically defaults to allowing index creation; verify exact behavior for your Spring Data Elasticsearch version.

Example disabling automatic index creation:

```java
@Document(indexName = "products-v1", createIndex = false)
public class Product {
    @Id
    private String id;
}
```

When `createIndex = false`, the application assumes the index has already been created by a migration or the deployment platform. If the index does not exist yet, read/write operations may fail; thus the deployment pipeline must create the schema before opening readiness for the service.

### When to enable auto-creation?

| Environment | Recommended policy |
|---|---|
| Unit tests using mocks or embedded test setups | Create indices via explicit test fixtures |
| Integration tests with real Elasticsearch | Can auto-create indices to reduce boilerplate, then delete in teardown |
| Local development | Can be enabled for quick prototyping |
| Staging/production | Prefer controlled migrations and `createIndex = false` for runtime entities |

Do not rely on successful repository startup to prove production mappings are correct. If the index already exists, Spring Data may not automatically alter all mappings to match a new entity.

## 7. Who owns the schema? Three deployment models

Schema ownership is both an organizational and technical decision: which component holds authority to create indices, update mappings, templates, aliases, and lifecycle policies.

### Model A: Application owns the schema

The application contains entities, mapping/settings artifacts, and migration code. A controlled deployment step runs migrations before the service accepts traffic. The runtime service may be granted document write permissions; index management permissions are granted only to the migration identity.

Suitable when the development team owns both the application and data, releases include a migration step, and schemas can be tested alongside source code.

### Model B: Platform/data team owns the schema

The platform or data team creates index templates, component templates, ILM policies, aliases, and concrete indices. The application only declares expected mappings in entities for data conversion, while using stable aliases for reading/writing.

Suitable when multiple applications share a cluster, centralized governance is required, or index administration permissions must be separated from runtime permissions.

### Model C: Contract-based co-ownership

The application defines schema contracts and versions; the platform team approves and deploys templates/indices/aliases. Both sides coordinate through migration artifacts, mapping diff reviews, and compatibility tests.

Suitable for organizations with multiple teams needing schema change control while still allowing application teams to evolve data proactively.

| Criterion | Application-owned | Platform-owned | Co-owned |
|---|---|---|---|
| Index creation | Application migration | Platform pipeline | Coordinated workflow |
| Mapping updates | Application pull request/release | Platform change | Schema contract and approval |
| Runtime permissions | Usually document read/write only | Document read/write only | Document read/write only |
| Advantages | Code and schema stay synchronized | Centralized control | Balances speed and governance |
| Risks | Application might alter schema unexpectedly | Application releases depend on platform | More complex coordination workflow |

Critically, only one authoritative mechanism should apply schema changes at a time. Avoid having repository auto-create, migration jobs, and operators manually editing mappings without a single source of truth.

## 8. Mapping evolution: which changes are safe?

Elasticsearch mappings have important constraints. Some changes can be appended directly; others cannot be performed on existing fields.

| Change | Can update directly? | Resolution |
|---|---|---|
| Add a new field | Usually yes | Put mapping or create a new index per schema policy |
| Add a multi-field to an existing field | Mapping can be added, but old data needs processing to populate indexed values | Update mapping then reindex/update-by-query as needed |
| Change a `text` field to `keyword` | Cannot change type directly | Create a new field/index and reindex |
| Change `integer` to `long` or another type | Cannot change type directly | Create a new index and reindex |
| Change analyzer of an indexed field | Does not re-analyze existing tokens | Create a new index with the new analyzer and reindex |
| Change `object` to `nested` | Cannot change directly | Create a new index and transform data |
| Change primary shard count of an existing index | Cannot change via standard update settings | Create a new index with desired shard count and reindex |
| Change replica count | Yes | Update index settings per operational policy |

When mappings are incompatible, the standard process is creating a new index version, reindexing data, testing, and switching aliases. Do not delete the old index before confirming data integrity and rollback readiness.

## 9. Versioned indices and aliases for safe schema rollout

Applications should not hardcode physical indices if mappings need to evolve over time. You can use:

- `products-v1`: current physical index.
- `products-v2`: new physical index with updated mapping.
- `products-read`: read alias.
- `products-write`: write alias, with an explicit write index.

Create the new index with a mapping compatible with the new code, then reindex data:

```http
PUT products-v2
{
  "mappings": {
    "properties": {
      "sku": { "type": "keyword" },
      "name": {
        "type": "text",
        "fields": {
          "keyword": { "type": "keyword" }
        }
      },
      "price": { "type": "scaled_float", "scaling_factor": 100 }
    }
  }
}

POST _reindex
{
  "source": { "index": "products-v1" },
  "dest": { "index": "products-v2" }
}
```

After verifying document counts, mappings, queries, and data, switch aliases in a single atomic request:

```http
POST _aliases
{
  "actions": [
    { "remove": { "index": "products-v1", "alias": "products-read" } },
    { "add": { "index": "products-v2", "alias": "products-read" } },
    { "remove": { "index": "products-v1", "alias": "products-write" } },
    { "add": { "index": "products-v2", "alias": "products-write", "is_write_index": true } }
  ]
}
```

This is a simple example when the system can pause writes or already has a mechanism to sync writes arriving during reindexing. For continuously written systems, a dual-write, change-capture, or catch-up pass before cutover is needed so new documents are not lost.

### Spring Data applications using aliases

Entities can point to a stable alias:

```java
@Document(indexName = "products-read", createIndex = false)
public class Product {
    @Id
    private String id;
}
```

For writes, ensure the `products-read` alias has a write index configured if sharing an alias; or use `ElasticsearchOperations` with `IndexCoordinates` pointing to `products-write`. Repositories usually bind a fixed index name from entity metadata; if separate read/write aliases are needed, consider `ElasticsearchOperations` and specify coordinates explicitly.

Example specifying an alias on write:

```java
operations.save(product, IndexCoordinates.of("products-write"));
```

And when searching:

```java
operations.search(query, Product.class,
    IndexCoordinates.of("products-read"));
```

Overloads may vary across versions; the core idea is decoupling physical indices from the logical names the application uses.

## 10. Index templates, component templates, and ILM

Entity annotations describe document mappings; they should not be the sole place managing all production index configuration. For periodically created indices or data streams, use composable index templates to apply settings, mappings, and lifecycle policies to new indices.

Example index template:

```http
PUT _index_template/products-template
{
  "index_patterns": ["products-*"],
  "template": {
    "settings": {
      "number_of_shards": 3,
      "number_of_replicas": 1,
      "index.lifecycle.name": "products-retention"
    },
    "mappings": {
      "dynamic": "strict",
      "properties": {
        "sku": { "type": "keyword" },
        "name": { "type": "text" },
        "created_at": { "type": "date" }
      }
    }
  },
  "priority": 200
}
```

In large systems, split shared parts into component templates and assemble them via `composed_of`. Templates apply when a new index is created; modifying a template does not automatically update mappings of existing indices.

ILM policies manage rollover, retention, and tier migration across an index's lifecycle. Creating or modifying ILM policies, index templates, and aliases usually belongs to migration/platform deployment, not business-request handling.

## 11. Runtime permissions and migration permissions

A key principle of schema ownership is that a runtime service does not need index administration permissions if it only reads and writes documents. Separate identities:

| Identity | Typically required permissions |
|---|---|
| Runtime application | `read`, `write`, or specific privileges on allowed aliases/indices |
| Schema migration job | Permissions to create indices, update mappings, aliases, and required templates |
| Platform operator | Cluster/template/lifecycle management permissions within their scope of responsibility |
| Read-only analytics service | Read and required metadata privileges on granted indices |

Do not grant `manage` or `all` to a service account merely so a repository can auto-create indices. When runtime holds overly broad administrative rights, a code bug or release can delete indices, create wrong mappings, or alter configurations affecting multiple workloads.

With API keys, define role descriptors restricting index patterns and required actions. Test actual permissions using the identity the application uses, not just an admin account.

## 12. Testing schemas and mapping drift

Schemas should be tested before release. Tests should confirm:

- Index templates/mappings can be created on an Elasticsearch test cluster.
- Java entities serialize/deserialize accurately against sample documents.
- Repository queries work with the new mapping.
- Fields used for sorting/aggregations have the right types and doc values.
- Analyzers produce expected tokenization results.
- Dynamic mapping does not create out-of-contract fields.
- Aliases point to the right index with a single write index.
- Migration/reindex preserves document counts and business data.

Mappings can be read via `IndexOperations`:

```java
IndexOperations indexOps = operations.indexOps(Product.class);
Map<String, Object> actualMapping = indexOps.getMapping();
```

In tests, compare the actual mapping structure against the versioned schema contract. Avoid raw JSON string comparison when key ordering or formatting may vary; parse the JSON and compare the required structure.

### Detecting drift

Mapping drift occurs when a production index diverges from the schema declared in repositories/migrations. Causes can include manual interventions, dynamic mapping, differing releases, or out-of-sync template updates.

A drift control workflow:

1. Fetch current mappings/settings from the cluster.
2. Compare against the released schema artifact.
3. Categorize differences: new fields, type conflicts, analyzers, shard/replica settings, or lifecycle.
4. Identify the source of change and its owner.
5. Create a migration to fix it or record an approved exception.
6. Run tests in an equivalent environment before production.

Do not automatically overwrite production mappings simply because drift is detected. Some differences are intentional valid changes; others require creating a new index and reindexing.

## 13. Release-based schema deployment workflow

A release pipeline can be structured as follows:

1. **Schema design:** update entities, mapping/settings artifacts, and schema version.
2. **Review:** check field types, analyzers, dynamic policy, shards/replicas, aliases, and lifecycle.
3. **Test:** create the new index on a test Elasticsearch cluster and run serialization/query tests.
4. **Migration:** run a job with schema-owner permissions to create templates/indices/mappings.
5. **Backfill:** reindex or transform data if the schema change is incompatible.
6. **Validation:** compare document counts, sample data, mappings, and key queries.
7. **Cutover:** switch aliases or application configuration per plan.
8. **Observe:** monitor error rates, search/write latency, shard health, and rejected requests.
9. **Rollback/cleanup:** keep the old index during the rollback window; delete only after confirming safety.

For compatible changes like adding a field, migration can be simpler. For changes to field types, analyzers, object/nested structures, or shard topology, create a new index version and migrate data.

## 14. Common mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Letting every application pod auto-create indices at startup | Race conditions, differing schemas across releases | Use a migration job or separate schema deployment |
| Granting `manage` to the runtime service | Application can alter/delete schemas unintentionally | Separate runtime identity from migration identity |
| Using `text` for every string | Exact filters/sorts/aggregations fail or require memory-heavy fielddata | Choose `keyword`, multi-field, or `text` per use case |
| Changing field types directly | Elasticsearch rejects it or schema becomes incompatible | Create a new index and reindex |
| Changing analyzers on an active index | Old tokens are not re-analyzed | Create a new index, reindex, and cut over |
| Uncontrolled dynamic mapping | Mapping explosion and type conflicts | Use `strict`/`false`, templates, and schema contracts |
| Relying solely on entity annotations | Misses settings, templates, aliases, ILM, and permissions | Manage all schema artifacts via migrations |
| Switching aliases before reindex catches up | Loses documents written during migration | Pause writes, dual-write, or sync deltas |
| Deleting the old index immediately after cutover | Loses fast rollback capability | Retain per retention policy and verify before cleanup |

## 15. Production schema management checklist

- [ ] Entities have `@Document`, `@Id`, and `@Field` matching use cases.
- [ ] Field types clearly distinguish full-text, exact match, numeric, temporal, and nested data.
- [ ] Dynamic mapping is controlled by an explicit policy.
- [ ] Settings, analyzers, and mapping artifacts are versioned.
- [ ] A single schema owner and authoritative migration workflow are established.
- [ ] Runtime entities use `createIndex = false` if schemas are managed by migrations/platform.
- [ ] Runtime services hold only required read/write permissions; migration jobs hold schema management permissions.
- [ ] Versioned indices and aliases are used for incompatible changes.
- [ ] Reindexing plans account for newly arriving documents and rollback.
- [ ] Index templates, component templates, and ILM are deployed via pipeline.
- [ ] Integration tests verify mappings, analyzers, repository queries, and serialization.
- [ ] Mapping drift detection exists and never blindly overwrites production.
- [ ] Old indices are deleted only after cutover and the rollback window are confirmed.

Spring Data Elasticsearch helps keep Java entities synchronized with document mappings, but production schemas require a clear owner and change workflow. By separating entity metadata from index deployment permissions, versioning mappings, using aliases for cutover, and restricting runtime privileges, applications can evolve schemas safely without losing control of cluster indices.
