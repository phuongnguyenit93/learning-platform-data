# Pinecone with Service-Managed Indexes and Data Scopes

Pinecone is a cloud-managed vector database service. An application generates embeddings using an **EmbeddingModel**, sends **Document**s with metadata to Pinecone, and executes similarity searches against a pre-created index. The Pinecone service manages infrastructure, index availability, and namespaces; the application manages connection settings, data partitioning, document identifiers, and access rules.

In Spring AI, **PineconeVectorStore** integrates Pinecone into the **VectorStore** abstraction. Applications can add `Document`s, perform similarity search, and filter metadata through a unified API. However, creating indexes, choosing cloud/region, and configuring dimensions and metrics belong to the Pinecone service lifecycle. Namespaces define the data scope targeted by a read or write operation.

For **SPRING_AI_EMBEDDINGS_VECTOR_STORE**, clearly distinguish three layers: an index is the vector structure served by Pinecone; a namespace is a logical partition within an index; `Document` IDs and metadata identify individual records. Designing these three layers properly helps applications avoid querying the wrong namespace, isolate tenant data, and manage updates, deletions, and version transitions cleanly.

## 1. Pinecone in Spring AI Architecture

Pinecone is a vector database as a service. Applications do not install or operate a vector database cluster themselves; instead, they connect to a Pinecone-hosted project and index using an API key and index name.

A typical ingestion and retrieval flow:

~~~mermaid
flowchart TD
    A["Source Documents"] --> B["Chunking and Document Creation"]
    B --> C["EmbeddingModel"]
    C --> D["PineconeVectorStore"]
    B --> D
    D --> E["Pinecone Index"]
    E --> F["Namespace"]
    Q["User Question"] --> M["EmbeddingModel"]
    M --> S["Query Vector"]
    S --> D
    D --> F
    F --> R["Closest Documents"]
~~~

Each component has a distinct responsibility:

| Component | Responsibility |
|---|---|
| `EmbeddingModel` | Converts document contents and queries into vectors |
| `PineconeVectorStore` | Translates `Document`s and `VectorStore` operations into Pinecone API calls |
| Pinecone index | Stores and searches vectors according to declared schema, dimensions, and metric |
| Namespace | Isolates groups of records within the same index |
| `Document` ID | Identifies records for updates or deletions |
| Metadata | Stores attributes for filtering, source attribution, and business rules |
| Spring application | Authenticates users, selects namespaces, controls ingestion, and processes results |

Spring AI handles integration on the data plane via `PineconeVectorStore`. Creating, configuring, checking status, and deleting indexes belong to Pinecone's control plane, typically performed through the Pinecone Console or service administration APIs.

## 2. Indexes and Namespaces Are Two Distinct Management Levels

### 2.1. Index

An index is the vector resource provisioned by Pinecone to store and retrieve data. When creating an index, configure settings matching the embeddings your application will use, including:

- Index name.
- Vector type and schema supported by the index type.
- Vector dimensions.
- Metric used to measure distance or similarity.
- Deployment model, cloud provider, and region for serverless indexes.
- Capacity settings, deletion protection, or operational policies if supported by the index type.

Index dimensions must match the vectors produced by `EmbeddingModel`. The metric must align with how the model was trained and evaluated. You cannot arbitrarily change dimensions or metrics merely by editing Spring Boot application properties; schema changes may require creating a new index and re-ingesting embeddings.

### 2.2. Namespace

A namespace is a logical partition within an index. Records in different namespaces are isolated in standard query operations: querying one namespace does not automatically return records from another namespace.

Common usage patterns:

- Separating data by tenant or customer.
- Separating knowledge bases by product or business domain.
- Separating staging and production environments.
- Separating data by language or version.
- Separating experimental datasets from serving datasets.

Namespaces do not create separate indexes. All namespaces still belong to the same index and share index-level schema settings. If two datasets require different dimensions, metrics, or index configurations, consider two separate indexes rather than two namespaces.

### 2.3. Choosing an Index vs. a Namespace for Partitioning?

| Requirement | Typically Appropriate Organization |
|---|---|
| Same model, dimensions, and metric; differing only by tenant | Single index, multiple namespaces |
| Same vector config; separating knowledge bases | Single index, namespace per knowledge base or tenant-kb |
| Different model or dimensions | Separate index |
| Different metric or vector schema | Separate index |
| Need operational environment isolation | Separate index or separate project depending on requirements |
| Need independent lifecycle and backup control | Consider separate index or project |

Do not create one index per user if user counts are large and everyone shares the same schema. Namespaces are usually better suited for logical data partitioning. Conversely, namespaces do not replace infrastructure boundaries or administrative isolation when strict separation demands dedicated resources.

## 3. Managing Indexes on the Pinecone Service

### 3.1. Preparing a Project and API Key

Before configuring Spring AI, you need:

1. A Pinecone account and project.
2. An API key with required permissions for the target index.
3. A provisioned index ready to accept data.
4. Expected index name and namespace.
5. Confirmed `EmbeddingModel` and output dimensions.

The API key authenticates your application to the service. Store it in a secret manager or deployment environment variables. Never commit keys into source code, shared configuration files, or logs.

### 3.2. Choosing Dimensions and Metric

Dimensions must match actual vectors. For example, if `EmbeddingModel` returns 1,536 elements, the index vector field must be created with matching dimensions. Do not infer dimensions from a model name if the provider supports configurable output sizes; confirm via model configuration and an actual test call.

Common metrics include cosine, Euclidean, and dot product. Choose a metric based on model recommendations and retrieval evaluation results. Never compare raw scores across indexes using different metrics or models without calibration.

Illustrative example of a serverless vector index using 1,536-dimensional dense vectors and cosine similarity:

~~~text
Index name: support-knowledge
Vector field: dense embedding
Dimension: 1536
Metric: cosine
Deployment: serverless
Cloud: AWS
Region: us-east-1
~~~

This is only an illustrative configuration. Cloud and region must be selected according to where your application runs, latency requirements, data policies, and regions supported by Pinecone for your project.

### 3.3. Waiting for the Index to Be Ready Before Connecting

Index creation is a control-plane operation that can take time. After the creation request is accepted, check index status until the service reports ready. Do not start ingestion immediately just because the index name exists in configuration.

A provisioning workflow should:

- Create the index via the Pinecone Console or admin API.
- Wait for the `ready` status.
- Read back the dimensions, metric, deployment, and endpoint/host settings per service guidance.
- Verify the API key has access to the index.
- Run a lightweight connection or smoke check before starting ingestion.

Spring AI's Pinecone starter expects the index to already exist. `PineconeVectorStore` configuration specifies how to connect to the index; it does not replace index lifecycle management.

### 3.4. Serverless and Capacity

With serverless indexes, Pinecone manages infrastructure provisioning, scaling, and availability under a service model. Costs typically tie to storage volume and read/write operations under current service pricing policies.

Some index types or service plans offer different capacity options. Consult documentation and pricing at deployment time to select the right mode. Do not carry fixed capacity parameters from a test environment straight into production without load testing.

### 3.5. Protecting and Deleting Indexes

An index holds embedded data and metadata. Deleting an index permanently removes all data inside it, affecting every namespace within that index. Therefore:

- Restrict index administrative permissions.
- Enable deletion protection if supported by your service tier and operations workflow.
- Confirm project, index name, and environment before deleting.
- Maintain backup/restore procedures or the ability to regenerate embeddings when needed.
- Never grant standard business endpoints permissions to delete indexes.

Deleting a namespace or vectors within a namespace is a different operation from deleting an entire index. Always verify the exact scope before executing.

## 4. Namespaces and Data Scoping

### 4.1. The Default Namespace

Pinecone has a default namespace with an empty name. If a write omits a namespace, data goes into the default namespace. If a query also omits a namespace, it searches the default namespace.

A common mistake is writing data to a named namespace while querying the default namespace. The query call succeeds technically yet returns an empty list. When this occurs, check the namespace configured for both ingestion and retrieval before concluding data is missing.

### 4.2. Namespace Names Must Be Managed Consistently

Applications should follow a deterministic naming convention, such as:

~~~text
tenant-acme-support
tenant-acme-sales
tenant-contoso-support
staging-support
~~~

Do not build namespace names by concatenating arbitrary request strings. Verify which tenant or knowledge base the user is authorized to access, then map to a server-managed namespace name.

Namespace names must comply with Pinecone's length and character rules. Use a centralized normalization function so case differences, whitespace, or invalid characters do not cause reads and writes to target two different namespaces.

### 4.3. Namespaces Do Not Replace Authentication and Authorization

Namespaces establish a query-level data boundary in Pinecone, yet the application must still authenticate callers and determine which namespaces they may use. Never let clients submit an arbitrary namespace and forward it straight to Pinecone.

Proper flow:

1. Authenticate the user.
2. Extract tenant and permissions from the security context.
3. Determine which knowledge bases the user can access.
4. Map to the namespace on the server side.
5. Execute the query against that namespace.
6. Log the accessed namespace for audit trails per data policy.

If isolation is required at the project, API key, or infrastructure level, use the corresponding mechanisms provided by Pinecone and your deployment platform. Never treat namespaces as a standalone IAM mechanism.

### 4.4. Querying Multiple Namespaces

A standard query targets one namespace. If the application must search across multiple namespaces, explicitly query each namespace or use multi-namespace query features of the native Pinecone client if supported by your SDK version.

When merging results from multiple namespaces:

- Retain the source namespace in result metadata.
- Deduplicate using an appropriate document identifier.
- Handle scores consistently with the metric and ranking strategy.
- Enforce access permissions for each namespace prior to querying.
- Bound the number of namespaces queried to control latency and cost.

Do not assume the `VectorStore` abstraction searches across all namespaces automatically. `PineconeVectorStore`'s configured namespace generally sets the instance's default scope; cross-namespace search requires dedicated design.

## 5. Configuring PineconeVectorStore in Spring AI

### 5.1. Dependency

For Spring Boot auto-configuration in Spring AI 2.1.0, use the starter:

~~~xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-starter-vector-store-pinecone</artifactId>
</dependency>
~~~

The application also requires an **EmbeddingModel** implementation and its corresponding model starter/dependency. Use the Spring AI BOM to manage compatible artifact versions.

### 5.2. Configuring application.yml

Example:

~~~yaml
spring:
  ai:
    vectorstore:
      pinecone:
        api-key: ${PINECONE_API_KEY}
        index-name: support-knowledge
        namespace: tenant-acme-support
        content-field-name: document_content
        distance-metadata-field-name: distance
        server-side-timeout: 20s
~~~

Key properties:

| Property | Meaning |
|---|---|
| `api-key` | API key used to connect to Pinecone |
| `index-name` | Name of the pre-created index in the project |
| `namespace` | Default namespace used by `PineconeVectorStore` |
| `content-field-name` | Metadata field storing original text content; defaults to `document_content` |
| `distance-metadata-field-name` | Metadata field storing distance; defaults to `distance` |
| `server-side-timeout` | Timeout for service-side operations as configured by the adapter |

Never put real API keys into committed configuration files. Use environment variables, a secret manager, or your deployment platform's secure configuration mechanism.

### 5.3. Creating a PineconeVectorStore Bean Manually

If explicit configuration is needed, use the builder:

~~~java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.pinecone.PineconeVectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class PineconeVectorStoreConfiguration {

    @Bean
    VectorStore pineconeVectorStore(EmbeddingModel embeddingModel) {
        return PineconeVectorStore.builder(embeddingModel)
                .apiKey(System.getenv("PINECONE_API_KEY"))
                .indexName("support-knowledge")
                .namespace("tenant-acme-support")
                .contentFieldName("document_content")
                .build();
    }
}
~~~

This example uses a fixed namespace for the bean. In multi-tenant applications, never instantiate a bean whose namespace is controlled arbitrarily by clients. Use a server-side factory and configuration for authorized namespaces, or use the native client when dynamic per-operation namespaces are needed.

### 5.4. Using VectorStore to Add and Search

Once `PineconeVectorStore` is configured, business services can use the common abstraction:

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class SupportKnowledgeService {

    private final VectorStore vectorStore;

    public SupportKnowledgeService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public void ingest() {
        List<Document> documents = List.of(
                new Document(
                        "Customers may request a refund within 30 days.",
                        Map.of(
                                "source_id", "refund-policy",
                                "language", "vi",
                                "category", "policy"
                        )
                ),
                new Document(
                        "Support requests require an order ID and contact details.",
                        Map.of(
                                "source_id", "support-guide",
                                "language", "vi",
                                "category", "guide"
                        )
                )
        );

        vectorStore.add(documents);
    }

    public List<Document> search(String question) {
        SearchRequest request = SearchRequest.builder()
                .query(question)
                .topK(5)
                .build();

        return vectorStore.similaritySearch(request);
    }
}
~~~

`PineconeVectorStore` uses `EmbeddingModel` to compute vectors for `Document`s on write and for queries on search. The index dimensions must match the model; the bean's namespace determines where operations take place.

## 6. Metadata and Filtering Within a Namespace

Namespaces partition data at a coarse level. Metadata filters restrict records within a namespace by finer-grained attributes such as source ID, document type, language, or status.

Example searching within the configured namespace for Vietnamese policy documents only:

~~~java
SearchRequest request = SearchRequest.builder()
        .query("What are the customer refund eligibility conditions?")
        .topK(5)
        .filterExpression("language == 'vi' && category == 'policy'")
        .build();

List<Document> results = vectorStore.similaritySearch(request);
~~~

Spring AI translates portable metadata filters into Pinecone's corresponding filter expressions. You can use string expressions or **FilterExpressionBuilder**:

~~~java
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

FilterExpressionBuilder b = new FilterExpressionBuilder();
Filter.Expression filter = b.and(
        b.eq("language", "vi"),
        b.eq("category", "policy")
).build();
~~~

Metadata fields must be stored with consistent data types. To filter by an attribute, check the index/namespace metadata indexing policy and the adapter's filter support. Do not assume all metadata fields have identical indexing behavior or cost.

Metadata filters do not replace namespaces. A namespace determines which partition is queried; metadata filters further narrow records inside that partition. For multi-tenant data, tenant scope should be resolved server-side and enforced across every query path.

## 7. Managing IDs, Updates, and Document Deletions

### 7.1. Using Deterministic IDs

Every `Document` in Pinecone requires an identifier for updates or deletions. If an application generates random IDs on every ingestion run, re-ingesting the same document creates duplicate records.

Construct deterministic IDs from source identifier and chunk, for example:

~~~text
refund-policy-v3-chunk-0001
refund-policy-v3-chunk-0002
support-guide-v2-chunk-0001
~~~

IDs must be unique within a namespace per application convention. Writing the same ID again within the same namespace updates the corresponding record via Pinecone upsert semantics. Maintain a manifest mapping source IDs to chunk IDs so all chunks of a document can be deleted together.

### 7.2. Updating Documents

When a source document changes:

1. Create a new version of the document.
2. Split into chunks and generate deterministic IDs for that version.
3. Generate embeddings using the same model and settings compatible with the index.
4. Write the chunks into the managed namespace.
5. Verify record counts and retrievability.
6. Transition the old version's status per policy.
7. Delete old chunks once safe to remove.

When changing models or dimensions, do not merely overwrite content in the same index. Plan a new index instead, because vectors from different representation spaces must not be mixed.

### 7.3. Deleting by ID

The `VectorStore` abstraction provides deletion by a list of `Document` IDs. With `PineconeVectorStore`, IDs are deleted within the store's configured namespace. Look up exact IDs from your manifest and confirm the namespace before sending delete requests.

Never pass a source ID in place of chunk IDs when a document was split into multiple `Document`s. Deleting all vectors in a namespace is a broader administrative operation; use the appropriate Pinecone API and double-check the target namespace.

### 7.4. Deleting a Namespace or Index

Deletion scopes carry different blast radii:

| Operation | Scope |
|---|---|
| Delete `Document` by ID | One or a specific group of records |
| Delete all vectors in a namespace | All records in the selected namespace |
| Delete namespace | The namespace and its data per Pinecone API |
| Delete index | All data and all namespaces belonging to the index |

Business applications should generally permit only controlled `Document` or version deletions. Deleting namespaces and indexes should belong to a dedicated administrative workflow with environment confirmation, auditing, and elevated privileges.

## 8. Managing Multiple Tenants and Environments

### 8.1. Choosing a Namespace Model

With a single index shared across tenants, you can create one namespace per tenant:

~~~text
support-index
  ├── tenant-acme
  ├── tenant-contoso
  └── tenant-northwind
~~~

If each tenant owns multiple knowledge bases, use namespaces combining tenant and knowledge base:

~~~text
tenant-acme-support
tenant-acme-product
tenant-contoso-support
~~~

Choose naming conventions so that:

- Names never collide across tenants.
- Names map cleanly back to tenants/knowledge bases in your management system.
- Names comply with Pinecone namespace naming rules.
- Names never expose personal data or secrets.
- Unnecessary namespace proliferation is avoided.

### 8.2. Separating Staging and Production

Never place test data and production data in the same namespace. Use separate indexes or separate namespaces depending on isolation, administrative access, and lifecycle requirements. If separate credentials or network policies are required, separate projects may be more appropriate.

### 8.3. Never Search Across All Namespaces Implicitly

Pinecone does not automatically search across all namespaces in a standard query. If an application needs to search multiple scopes, resolve the authorized list of namespaces, execute the corresponding queries, and merge the results. Never use multi-namespace querying to bypass authorization checks.

## 9. Operating and Monitoring Pinecone

### 9.1. Monitoring Indexes and Namespaces

Track:

- Index readiness status.
- Vector count per namespace.
- Storage usage and consumption metrics reported by the service.
- Error rates for upserts, queries, and deletes.
- Query latency and timeouts.
- Empty-result query rates.
- Data growth and costs per index/namespace where service reporting supports it.

When queries return empty even though data is known to exist, check namespaces first. Writing to a named namespace while reading from the default namespace is a common misconfiguration that often produces no exception.

### 9.2. Timeouts and Retries

Because Pinecone is a remote service, requests can encounter timeouts, network errors, or rate/load limits. You should:

- Configure timeouts aligned with your SLA.
- Retry transient errors with backoff and a bounded retry count.
- Use deterministic IDs to make upsert retries idempotent.
- Distinguish ambiguous timeouts from definitive failures.
- Never retry authentication, index configuration, or schema errors indefinitely.
- Log request ID, operation, index, and namespace for traceability.

Never log API keys or sensitive document content. For delete requests, verify status after a client timeout, since the service may have completed the deletion even though the response never reached the application.

### 9.3. Managing Index Changes

Indexes are service-managed resources. When changing models, dimensions, or metrics, create a new index and migrate data step by step:

1. Record the old index configuration.
2. Create the new index with verified dimensions, metric, and deployment settings.
3. Backfill `Document`s and embeddings into the new index.
4. Compare record counts, namespaces, and retrieval quality.
5. Validate against representative queries.
6. Switch application configuration to the new index.
7. Monitor post-cutover and keep a rollback path open.
8. Delete the old index after the retention period and proper approval.

Never update the index name in application configuration before the new index is ready. When running multiple application instances, coordinate cutover timing so some traffic does not write to the old index while other instances read from the new index.

## 10. Accessing Pinecone-Specific Features via the Native Client

The **VectorStore** abstraction provides portable add, similarity search, and delete operations. Certain Pinecone administrative operations or service-specific features may not be fully represented in the common interface.

`PineconeVectorStore` provides **getNativeClient()** to access the underlying Pinecone client when needed. Example:

~~~java
import java.util.Optional;

import org.springframework.ai.vectorstore.pinecone.PineconeVectorStore;
import org.springframework.context.ApplicationContext;

import io.pinecone.clients.Pinecone;

public class PineconeAdministration {

    public Optional<Pinecone> nativeClient(
            ApplicationContext context
    ) {
        PineconeVectorStore store =
                context.getBean(PineconeVectorStore.class);
        return store.getNativeClient();
    }
}
~~~

This illustrates retrieving the client; exact administrative APIs depend on the Pinecone Java SDK version bundled by Spring AI. Use the native client when Pinecone-specific capabilities are needed, but wrap it inside a dedicated adapter/admin service so standard business logic continues using the `VectorStore` abstraction.

Never expose the native client to controllers or allow user requests to invoke index administration operations directly. Operations like creating indexes, deleting namespaces, or altering capacity require dedicated permissions and auditing.

## 11. Example Service Structure for Data Scope Management

An application can separate scope resolution from search logic:

~~~java
public record KnowledgeScope(
        String tenantId,
        String knowledgeBase
) {
}

public interface KnowledgeScopeResolver {
    KnowledgeScope currentScope();
}

public interface ScopedVectorStoreFactory {
    VectorStore forScope(KnowledgeScope scope);
}
~~~

A server-side factory maps the authenticated scope to a `PineconeVectorStore` configured for the corresponding namespace. The factory should reuse instances per namespace rather than creating a new client on every request.

Business service example:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class ScopedKnowledgeService {

    private final KnowledgeScopeResolver scopeResolver;
    private final ScopedVectorStoreFactory vectorStoreFactory;

    public ScopedKnowledgeService(
            KnowledgeScopeResolver scopeResolver,
            ScopedVectorStoreFactory vectorStoreFactory
    ) {
        this.scopeResolver = scopeResolver;
        this.vectorStoreFactory = vectorStoreFactory;
    }

    public List<Document> search(String question) {
        KnowledgeScope scope = scopeResolver.currentScope();
        VectorStore scopedStore = vectorStoreFactory.forScope(scope);
        SearchRequest request = SearchRequest.builder()
                .query(question)
                .topK(5)
                .build();

        return scopedStore.similaritySearch(request);
    }
}
~~~

This example highlights resolving scope on the server side. The factory enforces authorization, maps the scope to a namespace, and returns an appropriately configured store. This avoids the mistake of constructing a namespace variable while still invoking a bean pinned to a different fixed namespace.

When an application must pick namespaces dynamically per request, two options exist:

- Use a server-side factory that returns a cached `PineconeVectorStore` configured for the authorized namespace, carefully managing caching and bean lifecycle.
- Use the native Pinecone client through a dedicated adapter to pass the namespace explicitly on each operation.

Never instantiate a new vector store on every request without managing connections, clients, and memory. Likewise, never accept a client-supplied namespace without authorization checks.

## 12. Common Issues

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Connection failed | Invalid API key or insufficient permissions | Check secret, project, and key permissions |
| Index does not exist | Wrong index name or not yet provisioned | Verify index name and status in Pinecone |
| Write succeeded but search returns empty | Writing and reading in different namespaces | Verify the namespace used by both operations |
| Dimension error | Index and `EmbeddingModel` differ in dimensions | Verify actual vector dimensions and recreate matching index |
| Irrelevant results | Wrong metric or inconsistent models | Check embedding profile and evaluate retrieval |
| Metadata filter ineffective | Wrong key name, data type, or metadata indexing policy | Standardize metadata schema and check adapter |
| Wrong data deleted | Wrong namespace or overly broad selector | Verify scope, source ID, and version before deleting |
| Duplicate data after re-ingestion | Non-deterministic `Document` IDs | Generate IDs from source/version/chunk and keep a manifest |
| Timeout during upsert or delete | Network issue or slow service processing | Retry with bounds, verify outcome, and log progress |
| Missing results across namespaces | `VectorStore` queries only its configured namespace | Query each authorized namespace and merge results |

## 13. Implementation Checklist

- Create a Pinecone project and an API key with least-privilege permissions.
- Provision the index before configuring `PineconeVectorStore`.
- Confirm dimensions and metric match `EmbeddingModel`.
- Choose cloud, region, and index type based on application location and operational needs.
- Wait for the index to become ready before starting ingestion.
- Standardize namespace naming by tenant/knowledge base/environment.
- Use the exact same namespace across writes, searches, and deletions.
- Resolve namespaces server-side after checking permissions.
- Maintain deterministic `Document` IDs and a source-to-chunk manifest.
- Standardize metadata fields and test filter behavior.
- Supply the API key via secret management.
- Monitor index status, vector counts, latency, errors, and cost.
- Follow a migration workflow when changing dimensions, metrics, or models.
- Restrict permissions and audit namespace/index deletion operations.

## 14. Conclusion

Pinecone provides a cloud-managed vector database; Spring AI applications connect to a provisioned index through **PineconeVectorStore**. The index defines the schema, dimensions, metric, and where the service operates your data. Namespaces divide an index into logical scopes, typically used to isolate tenants, knowledge bases, environments, or versions.

Spring AI supplies a starter and configuration properties for the API key, index name, namespace, and metadata fields. Once configured, applications can add `Document`s, perform similarity search, and apply metadata filters through the `VectorStore` abstraction. Index administration and Pinecone-specific capabilities may still require the Pinecone Console or the native client.

The key architectural principle is managing indexes in the service lifecycle, resolving namespaces on the server side, and keeping scopes consistent across ingestion, retrieval, updates, and deletions. By combining deterministic IDs, consistent metadata, clear authorization boundaries, and service monitoring, applications can leverage Pinecone as a scalable vector store while retaining strict control over data scope.

## References

- [Spring AI 2.1.0 – Pinecone Vector Store](https://docs.spring.io/spring-ai/reference/api/vectordbs/pinecone.html)
- [Pinecone – Working with serverless indexes](https://sdk.pinecone.io/python/how-to/indexes/serverless.html)
- [Pinecone – Working with namespaces](https://sdk.pinecone.io/python/how-to/vectors/namespaces.html)
