# Declaring Metadata Fields to Match Filtering Needs

A Document in Spring AI has content, an embedding, and metadata. Metadata helps an application restrict search results by tenant, document type, language, status, or time. When using RedisVectorStore, adding a key to a Document's metadata is not enough for that key to participate in every type of query. Redis Search needs to know which fields are indexed and what data type each field has.

Spring AI lets you declare metadata fields via RedisVectorStore.MetadataField. The three main types are TAG, NUMERIC, and TEXT. Choosing the right type enables Redis to create a schema suited to your filtering operations: TAG for categorical values and label matching, NUMERIC for numbers and value ranges, and TEXT for content requiring full-text search. Field declarations should be based on how the application queries the data, not solely on the Java type of the value.

## 1. Storing metadata and indexing it are two different things

Suppose the application stores a Document:

~~~java
Document document = new Document(
    "The refund policy applies within seven days.",
    Map.of(
        "tenantId", "tenant-a",
        "documentType", "policy",
        "language", "vi",
        "year", 2025,
        "description", "Return and refund policy"
    )
);
~~~

The keys above are metadata attached to the Document. RedisVectorStore can store those metadata values alongside the content and vector. However, to use a field in a filter expression, that field must be declared in the metadata schema with the appropriate Redis Search type.

There are two distinct concepts:

- **Stored metadata:** the key/value pairs written alongside the Document in Redis.
- **Declared metadata field:** a field registered in the Redis Search schema to be indexed, filtered, or searched according to its corresponding type.

According to the RedisVectorStore documentation, Redis may store every metadata key written, but search results only return fields declared in metadataFields. Therefore, you must declare both the fields used in filters and the fields the application needs to read back from results. If omitted, metadata may exist in JSON without appearing in Documents returned from queries.

## 2. The three MetadataField types in RedisVectorStore

Spring AI maps metadata fields to Redis Search field types:

| Spring AI type | Redis Search type | Used for | Examples |
|---|---|---|---|
| MetadataField.tag(name) | TAG | Labels, categories, identifiers, categorical values, and exact matching | tenantId, language, documentType, status |
| MetadataField.numeric(name) | NUMERIC | Numbers, ordering, scores, numeric timestamps, and range queries | year, pageNumber, priority, publishedAtEpoch |
| MetadataField.text(name) | TEXT | Text needing full-text search by words or phrases | title, description, summary |

Choose the type according to the desired query operation:

- If you need exact label filtering or `in` conditions, prefer TAG.
- If you need greater-than, less-than, or range comparisons, use NUMERIC.
- If you need to search words and phrases inside text content, use TEXT.

Do not use TEXT simply because the Java value is a String. Most categorical metadata such as tenant, language, status, or documentType are strings, yet they should be declared as TAG because the application filters by label values. Conversely, do not declare a long description paragraph as TAG if the goal is searching for words within that text.

## 3. Choosing TAG for categorical data

TAG fits values with a set of labels or codes that the application wants to match. Common fields include:

- tenantId: restricts data by tenant.
- documentType: policy, faq, manual, technical-guide.
- language: vi, en, ja.
- status: active, draft, archived.
- department: sales, finance, engineering.
- productCode: product code when exact matching is needed.

Example declarations:

~~~java
RedisVectorStore.MetadataField.tag("tenantId");
RedisVectorStore.MetadataField.tag("documentType");
RedisVectorStore.MetadataField.tag("language");
RedisVectorStore.MetadataField.tag("status");
~~~

A filter can require a single value:

~~~java
SearchRequest request = SearchRequest.builder()
    .query("What are the refund conditions?")
    .topK(5)
    .filterExpression("tenantId == 'tenant-a' && status == 'active'")
    .build();
~~~

Or accept one of multiple labels:

~~~java
SearchRequest request = SearchRequest.builder()
    .query("Customer guide documents")
    .topK(5)
    .filterExpression(
        "documentType in ['faq', 'manual'] && language == 'vi'"
    )
    .build();
~~~

The field name in the filter must match the declared name. Label values should be normalized consistently during ingestion—for example, do not store the same status as active, ACTIVE, and enabled if they represent the same business meaning.

For identifiers containing special characters or complex formats, check the escaping and TAG parsing rules of the running Redis Search version. Do not concatenate filter strings directly from untrusted input.

## 4. Choosing NUMERIC for numbers and value ranges

NUMERIC is appropriate when the application needs numeric comparisons instead of label matching:

- Publication year or effective year.
- Page number, numeric version number, or priority order.
- Business-defined ranking score.
- Publication timestamp stored as an epoch number.
- Business quantities, values, or thresholds.

Example declarations:

~~~java
RedisVectorStore.MetadataField.numeric("year");
RedisVectorStore.MetadataField.numeric("pageNumber");
RedisVectorStore.MetadataField.numeric("publishedAtEpoch");
~~~

Filtering by a year range:

~~~java
SearchRequest request = SearchRequest.builder()
    .query("Warranty regulations")
    .topK(10)
    .filterExpression("year >= 2023 && year <= 2025")
    .build();
~~~

Filtering by timestamp:

~~~java
SearchRequest request = SearchRequest.builder()
    .query("Currently effective policies")
    .topK(10)
    .filterExpression("publishedAtEpoch >= 1764547200")
    .build();
~~~

The epoch example only illustrates representing time as a number; the application must convert dates and times using a consistent timezone and unit convention, such as epoch seconds or epoch milliseconds. Do not mix two units in the same field because range conditions will return incorrect results.

Common operators with NUMERIC include equality, greater than, greater than or equal to, less than, less than or equal to, and combined range conditions. Specific filter expression syntax must match the Spring AI version.

## 5. Choosing TEXT for fields needing full-text search

TEXT is intended for content that users search by words or phrases. Examples:

- title: document title.
- description: short description.
- summary: summary section.
- keywordsText: text field containing search phrases.

Declarations:

~~~java
RedisVectorStore.MetadataField.text("title");
RedisVectorStore.MetadataField.text("description");
~~~

TEXT fits Redis Query Engine's full-text search. This mechanism relies on word tokenization and text scoring; it differs from TAG, which filters intact labels, and from NUMERIC, which compares numbers. Full-text search can be affected by tokenizers, stopwords, stemming, or Redis Search language settings. Test with real language and data, especially when searching accented Vietnamese text, proper names, technical codes, or short phrases.

Do not use TEXT for every string metadata entry. For example, tenantId and status usually do not need word tokenization; declaring them as TAG accurately expresses label-based filtering.

## 6. Declaring metadata fields with a Spring Boot bean

With Spring AI auto-configuration, you can provide a `List<RedisVectorStore.MetadataField>` bean. Example:

~~~java
import java.util.List;

import org.springframework.ai.vectorstore.redis.RedisVectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RedisVectorMetadataConfiguration {

    @Bean
    List<RedisVectorStore.MetadataField> redisMetadataFields() {
        return List.of(
            RedisVectorStore.MetadataField.tag("tenantId"),
            RedisVectorStore.MetadataField.tag("documentType"),
            RedisVectorStore.MetadataField.tag("language"),
            RedisVectorStore.MetadataField.tag("status"),
            RedisVectorStore.MetadataField.numeric("year"),
            RedisVectorStore.MetadataField.numeric("publishedAtEpoch"),
            RedisVectorStore.MetadataField.text("title"),
            RedisVectorStore.MetadataField.text("description")
        );
    }
}
~~~

Spring AI uses this list to create the corresponding Redis schema when initializing the index. The bean must be registered in the application context before RedisVectorStore creates the schema.

If configuring RedisVectorStore manually with the builder, pass the same fields to metadataFields(...):

~~~java
RedisVectorStore vectorStore = RedisVectorStore.builder(redisClient, embeddingModel)
    .indexName("knowledge-index")
    .prefix("knowledge:")
    .metadataFields(
        RedisVectorStore.MetadataField.tag("tenantId"),
        RedisVectorStore.MetadataField.tag("documentType"),
        RedisVectorStore.MetadataField.numeric("year"),
        RedisVectorStore.MetadataField.text("description")
    )
    .initializeSchema(true)
    .build();
~~~

These are two alternative configuration approaches: auto-configuration via a bean or manual builder configuration. There is no need to create two RedisVectorStore instances just to declare the same schema. Builder signatures and Redis client types may vary across Spring AI versions; check the API matching your project's BOM.

## 7. Combining metadata fields with filter expressions

Once the fields are declared, you can use filter expressions in SearchRequest:

~~~java
List<Document> results = vectorStore.similaritySearch(
    SearchRequest.builder()
        .query("Product user guide")
        .topK(5)
        .filterExpression(
            "tenantId == 'tenant-a' && " +
            "documentType in ['manual', 'faq'] && " +
            "year >= 2024 && status == 'active'"
        )
        .build()
);
~~~

This example combines:

- TAG tenantId to scope the tenant.
- TAG documentType to select one of the document types.
- NUMERIC year to restrict the time period.
- TAG status to retrieve only active documents.

Spring AI translates the portable filter expression into Redis-specific query syntax. Example:

~~~text
Filter expression:
country in ['UK', 'NL'] && year >= 2020

Redis Search expression:
@country:{UK | NL} @year:[2020 inf]
~~~

Applications should use filter expressions at the Spring AI abstraction layer rather than assembling Redis query strings directly in business logic. This keeps query logic readable and reduces coupling to Redis-specific syntax, though you still need to check which operators the backend supports.

## 8. Declare only one appropriate type per field

A metadata key should have a stable meaning and data type. Do not use the same year field where one Document stores the number 2024 and another stores the string unknown. Do not use the status field sometimes storing the string active and sometimes storing the boolean true, expecting a single TAG schema to interpret every value consistently.

Normalization suggestions:

| Business data | Metadata type to store | Redis field |
|---|---|---|
| Tenant ID | Code string | TAG |
| Document type | Label string | TAG |
| Language | Language code | TAG |
| Active status | active/inactive string | TAG |
| Approved boolean | true/false string if used for label filtering | TAG |
| Year | Integer | NUMERIC |
| Epoch timestamp | Integer in a consistent unit | NUMERIC |
| Title searched by word | Text string | TEXT |
| Description searched by word | Text string | TEXT |

If dates and times are stored as ISO-8601 strings, NUMERIC comparisons cannot be used directly. If time-range filtering is needed, convert them to epoch seconds or milliseconds following an explicit convention and declare NUMERIC.

For metadata that is a list or nested object, determine how to flatten it into explicitly typed fields. Do not assume RedisVectorStore will automatically infer the right schema from any arbitrary Java structure.

## 9. Declare only fields needed for querying

Declared metadata fields can increase schema size and indexing overhead. Select fields based on expected queries:

| Business question | Required field | Type |
|---|---|---|
| Search only data of the logged-in tenant? | tenantId | TAG |
| Search only guide documents? | documentType | TAG |
| Retrieve only Vietnamese content? | language | TAG |
| Retrieve only approved documents? | status | TAG |
| Retrieve documents published from 2024 onward? | year | NUMERIC |
| Find documents whose title contains a phrase? | title | TEXT |
| Search by words in the description? | description | TEXT |

You do not need to declare every metadata field just because it is being stored. Fields used only for display or tracing can be stored without necessarily being search-indexed, depending on RedisVectorStore's metadata return behavior. Conversely, if the application needs that field to appear in the resulting Document, it must be declared according to the integration's behavior.

## 10. Note: fields written but not returned

A common point of confusion is when a Document stores metadata successfully, yet similarity search results omit some keys. RedisVectorStore may store all written metadata keys, but only returns fields declared in metadataFields.

For example, a Document has:

~~~text
tenantId = tenant-a
documentType = policy
language = vi
sourceUri = docs/refund.md
internalBatchId = batch-2026-01
~~~

If only tenantId and documentType are declared, search results might not include language, sourceUri, or internalBatchId. If the application needs to read back sourceUri to display the source, declare this field with an appropriate type, typically TAG if used merely as a label/identifier or TEXT if full-text search is needed.

Spring AI documentation also notes that RedisVectorStore logs a warning the first time a Document is written with an undeclared metadata field. Watch for this warning in logs during development and testing; do not ignore it if the application expects to use that field in filters or returned results.

## 11. Changing the metadata schema after the index already exists

Declaring an additional field in code does not automatically update an existing index. The Redis Search schema is created when the index is initialized. If the index already exists and the application adds a new metadata field, a corresponding schema change procedure is required.

The RedisVectorStore documentation notes that adding fields to a store using an existing index requires recreating the index. Therefore:

1. Identify the new field, its data type, and the queries that will use it.
2. Check whether existing data already has values for that field.
3. Plan index recreation or migration appropriate to the backend.
4. Ensure Document data and vectors are preserved or can be regenerated.
5. Create the new schema with all required metadata fields.
6. Verify filters and returned metadata.
7. Switch the application to the new index after testing.

Locally, you can enable initialize-schema: true to test automatic schema creation. In production, do not drop live indexes or serving data just to test a new field. Have backups, a migration plan, and a rollback strategy. initialize-schema defaults to false in the documented configuration; only enable auto-initialization when the environment and deployment permissions allow.

## 12. Protecting tenants and sensitive data in metadata

Metadata filters are often used to isolate tenants and access permissions. This is a critical part of security design:

- tenantId should be TAG for exact tenant filtering.
- The tenant value must come from an authenticated principal or security context.
- Never accept tenantId directly from a query parameter to use as an authorization basis.
- The tenant filter must be applied to every query accessing multi-tenant data.
- Do not declare or return sensitive metadata if the application does not need it.
- Never put passwords, tokens, API keys, or secrets into metadata.
- Verify permissions at the application layer before returning content and document sources.

Metadata fields only provide filtering and data return capabilities. They do not create an authorization policy on their own. A missing filter or one built from client-supplied data can leak content across tenants even when the schema is declared properly.

## 13. Checking schema and filters on Redis

After initializing RedisVectorStore, verify that the index has the expected fields. You can use the Redis CLI:

~~~bash
redis-cli FT.INFO spring-ai-index
~~~

The index name must match the application's index-name. In the index details, verify that the metadata fields were created with the right TAG, NUMERIC, or TEXT types; also verify the vector field and its dimensions.

Run test queries for each type:

| Type | Test | Expected result to verify |
|---|---|---|
| TAG | tenantId == 'tenant-a' | Returns only documents belonging to that tenant |
| TAG + IN | documentType in ['faq', 'manual'] | Returns only the requested labels |
| NUMERIC | year >= 2024 | Does not return documents with earlier years |
| NUMERIC range | year >= 2022 && year <= 2025 | Results fall within the range |
| TEXT | Search words or phrases on a TEXT field via supported API | Results match full-text content |
| Combined | Tenant + status + year | All conditions are applied together |

Check both content and returned metadata. A filter that executes successfully yet leaves a field missing from the returned Document may indicate that the metadata field was not completely declared or was not indexed as intended.

## 14. Common errors when declaring metadata fields

| Symptom | Possible cause | Resolution |
|---|---|---|
| Not allowed filter identifier name | Field used in filter is undeclared | Add MetadataField with exact name and type |
| Filter does not match despite Document having metadata | Wrong field name, wrong type, or unnormalized value | Cross-check schema, keys, and actual values |
| Range filtering fails | Numeric field declared with wrong type | Use NUMERIC and store numeric values |
| Results missing metadata key | Field not included in metadataFields | Declare fields that need to be returned |
| Log warning: metadata field undeclared | Document carries an undeclared key | Check if key is needed for filtering/returning and add to schema if so |
| Field added in code but index unchanged | Existing index still uses the previously created schema | Perform a controlled index migration/recreation |
| TEXT search behaves unexpectedly | Word tokenization, stopwords, or tokenization rules | Check text search configuration and actual data |
| Date filter evaluates wrongly | Mixing epoch seconds, milliseconds, or date strings | Normalize unit and type before ingestion |

When a filter reports an identifier is not allowed, do not remove the filter condition just to make the query run. Especially for tenantId and access scope, fix the schema and keep access control intact.

## 15. Metadata field design workflow

A design workflow can follow this order:

1. List the query questions and business conditions to support.
2. Identify which metadata keys participate in filtering and which are only for returning or tracing.
3. Choose TAG, NUMERIC, or TEXT based on query operations.
4. Standardize field names, data types, and value rules at ingestion time.
5. Declare List<RedisVectorStore.MetadataField> in Spring configuration or the builder.
6. Initialize the schema in an appropriate environment.
7. Write sample Documents and run filter expressions for each type.
8. Inspect returned metadata, undeclared field warnings, and index info.
9. When changing the schema, perform migration with backup and rollback.
10. Re-evaluate performance as field count and data volume grow.

Diagram:

~~~mermaid
flowchart TD
    A["List query requirements"] --> B["Select metadata keys"]
    B --> C{"Query type?"}
    C -->|Labels / exact match| D["TAG"]
    C -->|Comparison / numeric range| E["NUMERIC"]
    C -->|Full-text search| F["TEXT"]
    D --> G["Declare MetadataField"]
    E --> G
    F --> G
    G --> H["Create or migrate Redis Search index"]
    H --> I["Write sample Documents"]
    I --> J["Verify filters and returned metadata"]
    J --> K{"Schema fits requirements?"}
    K -->|No| B
    K -->|Yes| L["Deploy configuration into ingestion pipeline"]
~~~

## 16. Guiding principles for Spring AI RedisVectorStore

When declaring metadata fields, apply these principles:

1. Choose fields based on filtering and querying needs, not arbitrarily.
2. Use TAG for tenant, document type, language, status, and categorical labels.
3. Use NUMERIC for years, quantities, scores, and normalized timestamps.
4. Use TEXT for titles, descriptions, or content requiring full-text search.
5. Declare every field appearing in filter expressions.
6. Also declare metadata fields that need to be read back in similarity search results.
7. Standardize metadata names, types, and values starting at ingestion.
8. Do not assume adding a field in code automatically updates an existing index.
9. Manage schema changes via migration with backup and verification.
10. Build tenant filters from server-side authentication context; metadata schemas do not replace authorization.

In Spring AI, RedisVectorStore.MetadataField bridges a Document's metadata structure with Redis's search schema. When each field is declared with the right type and purpose, the application can filter data by labels, numeric ranges, or text content while receiving the metadata needed to display and trace results.

## References

- [Spring AI Redis Vector Store Reference](https://docs.spring.io/spring-ai/reference/api/vectordbs/redis.html)
- [Redis Search and Query](https://redis.io/docs/latest/develop/ai/search-and-query/)
- [Redis Vector Search](https://redis.io/docs/latest/develop/ai/search-and-query/query/vector-search/)

API names, artifacts, and configurations may change depending on Spring AI and Redis versions. When implementing, cross-reference documentation with your BOM and running Redis server.
