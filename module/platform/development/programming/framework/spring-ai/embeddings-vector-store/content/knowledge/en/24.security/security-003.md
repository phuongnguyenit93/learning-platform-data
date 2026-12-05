# Isolating Customer Data Using Collections, Namespaces, or Metadata

A multi-tenant RAG platform must ensure that each customer retrieves only documents within their authorized scope. Two customers may ask the same question, use the same embedding model, and store data in the same vector database cluster, yet their search results, updates, and deletions must remain strictly isolated.

In Spring AI, `VectorStore` provides a common API to add, delete, and search `Document` instances. Metadata filters help restrict results by tenant, but a filter itself is not an authentication or authorization mechanism. The application must determine the tenant from the authenticated identity, enforce that scope across every operation, and choose the appropriate storage boundary: database, collection, namespace, partition, shard, or metadata.

## 1. Objectives and Threat Model

Suppose a knowledge management system serves customers `tenant-a` and `tenant-b`. Both have documents describing access-granting procedures. A query such as “Who approves production access?” could match similar content in both tenants.

The system must guarantee:

- Users belonging to `tenant-a` receive only documents belonging to `tenant-a`.
- Users cannot switch tenants by sending a different `tenantId` in a query parameter, request body, or document metadata.
- Add, upsert, search, delete, and update operations all stay within the same tenant scope.
- Caches, logs, background jobs, exports, and backups never leak data across tenants.
- Administrative accounts with cross-tenant access follow a separate workflow with explicit authorization and auditing.

Scenarios to prevent:

| Risk | Example |
|---|---|
| Missing tenant filter | A `similaritySearch` query searches across the entire collection |
| Tenant spoofing | A client sends `tenantId=tenant-b` to read another customer's data |
| Writing to the wrong tenant | An ingestion job trusts uploader-controlled metadata and stores a forged `tenant_id` |
| Out-of-scope deletion | Deleting by ID without verifying document ownership |
| Cache collision | Two tenants submit the same query and share a cache key |
| Unfiltered auxiliary query | Dense search has a filter, while sparse search or reranking omits it |
| Direct backend access | A client or secondary service holds credentials sufficient to query collections bypassing the application |

The design principle is that the tenant must be determined from the authenticated principal and verified for access permissions on the server side. A tenant ID in a request can serve only as a reference value for comparison—never as proof that the caller is authorized to access that tenant.

## 2. Levels of Data Isolation

Vector databases and applications can isolate data across multiple layers. No single option fits every tenant count and sensitivity level.

| Isolation approach | Mechanism | Typical isolation level | Operational cost |
|---|---|---|---|
| Dedicated database | Each tenant has its own database or database credentials | High; can combine with dedicated RBAC and permissions | High |
| Dedicated collection | Each tenant has its own collection/index | Stronger than metadata filters; easier per-tenant lifecycle management | Scales with collection count |
| Dedicated namespace | Uses namespaces if supported by the backend | Depends on how the backend defines permissions and routing | Medium |
| Dedicated partition or shard | Data is routed into dedicated storage segments | Better than logical filtering; access control depends on backend | Medium to high |
| Metadata tenant filter | Every document has `tenant_id`; every query applies a filter | Logical isolation; relies on the app always applying the filter | Lower; scales easily to many tenants |
| Tiered combination | Small tenants share space; large tenants get dedicated collections/shards | Flexible by scale and requirements | Requires migration/routing management |

**Physical or resource-level isolation** narrows the blast radius if a configuration or query is wrong. **Metadata filtering** conserves resources when serving very large numbers of small tenants, but requires a reliable application layer guaranteeing filters are never skipped. In environments with strict regulatory or contractual requirements, consider dedicated databases/collections/credentials or a multi-layered combination.

## 3. Resolving the Tenant from the Authenticated Identity

The tenant context should be established after validating the access token and verifying the user's membership in the tenant. For instance, the token carries the user as subject, while the server looks up the user's tenant list and roles from the identity/authorization system.

```mermaid
flowchart TD
    A["HTTP request + access token"] --> B["Validate token"]
    B --> C["Extract user principal"]
    C --> D["Check if user belongs to tenant"]
    D -->|"Allowed"| E["Create trusted TenantContext"]
    D -->|"Denied"| X["403 / deny"]
    E --> F["Tenant-scoped service"]
    F --> G["VectorStore + tenant filter"]
    G --> H[("Collection / namespace / metadata")]
```

Example context definition:

```java
public interface TenantContext {
    /** Returns the authenticated and authorized tenant for the current request. */
    String requireTenantId();
}
```

`TenantContext` can be implemented using a Spring Security principal, verified claims, or a membership-checking service. If a request lacks a valid tenant, the method must reject it rather than returning a default tenant or an empty string.

Never take the tenant directly from a query parameter or request body. If an API accepts a `tenantId` parameter, compare it against the authorized tenant in the principal. Use only the server-verified value to build filters or select collections or namespaces.

For background jobs, tenant context must be passed in authenticated messages and re-verified when the worker executes. Do not assume a message containing a `tenantId` field is trustworthy simply because it came from an internal queue.

## 4. Isolating with Metadata in Spring AI

Tenant metadata is a straightforward way for multiple customers to share a single `VectorStore`. During ingestion, every `Document` must carry a `tenant_id` key. During search and deletion, the application applies a filter on that same key.

Spring AI supports metadata filtering via `SearchRequest.Builder.filterExpression(...)` with an expression string or a `Filter.Expression`. `VectorStore` also supports deletion by filter expression. The filter DSL can express `==`, `!=`, numeric comparisons, `in`, `not in`, `AND`, and `OR`.

### 4.1. Attaching Tenant Metadata on Ingestion

Do not preserve a `tenant_id` coming from an uploaded file or client-supplied metadata. The application must overwrite this field from the trusted tenant context:

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class TenantDocumentWriter {

    private final VectorStore vectorStore;
    private final TenantContext tenantContext;

    public TenantDocumentWriter(
            VectorStore vectorStore,
            TenantContext tenantContext) {
        this.vectorStore = vectorStore;
        this.tenantContext = tenantContext;
    }

    public void addDocuments(List<Document> sourceDocuments) {
        String tenantId = tenantContext.requireTenantId();
        List<Document> scopedDocuments = new ArrayList<>();

        for (Document source : sourceDocuments) {
            Map<String, Object> metadata = new HashMap<>(source.getMetadata());
            metadata.put("tenant_id", tenantId);
            metadata.put("document_id", source.getId());
            scopedDocuments.add(new Document(
                source.getId(), source.getText(), metadata));
        }

        vectorStore.add(scopedDocuments);
    }
}
```

This example assumes document IDs are already globally unique across the entire collection. If source IDs are unique only within each tenant, generate globally unique storage IDs or deterministic composite identifiers that include the tenant and chunk ID so one tenant cannot accidentally overwrite another tenant's points.

Other metadata such as `source_id`, `chunk_id`, `category`, `document_version`, and `visibility` can be retained for traceability and filtering. Never place secrets, access tokens, or unnecessary personal data in metadata.

### 4.2. Enforcing the Tenant Filter on Search

Example of a service that searches only within the current request's tenant:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;
import org.springframework.stereotype.Service;

@Service
public class TenantKnowledgeSearch {

    private final VectorStore vectorStore;
    private final TenantContext tenantContext;

    public TenantKnowledgeSearch(
            VectorStore vectorStore,
            TenantContext tenantContext) {
        this.vectorStore = vectorStore;
        this.tenantContext = tenantContext;
    }

    public List<Document> search(String query, int topK) {
        String tenantId = tenantContext.requireTenantId();
        var tenantFilter = new FilterExpressionBuilder()
            .eq("tenant_id", tenantId)
            .build();

        SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(topK)
            .filterExpression(tenantFilter)
            .build();

        return vectorStore.similaritySearch(request);
    }
}
```

The filter is constructed on the server from `TenantContext`, never by concatenating a tenant ID from the request. If additional business filters such as category or document status are needed, combine expressions with `AND` and keep the mandatory tenant condition in the service layer. Never allow clients to replace the entire filter with an arbitrary expression.

Example combining tenant with category:

```java
FilterExpressionBuilder b = new FilterExpressionBuilder();
var filter = b.and(
    b.eq("tenant_id", tenantContext.requireTenantId()),
    b.eq("category", "access-control")
).build();

SearchRequest request = SearchRequest.builder()
    .query("Who approves production permissions?")
    .topK(5)
    .filterExpression(filter)
    .build();
```

### 4.3. Deleting by Tenant Filter

Never call `delete(List<String> ids)` with client-supplied IDs without first verifying that the documents belong to the current tenant. You can delete using an expression combining tenant and source ID:

```java
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;
import org.springframework.stereotype.Service;

@Service
public class TenantDocumentDeletion {

    private final VectorStore vectorStore;
    private final TenantContext tenantContext;

    public TenantDocumentDeletion(
            VectorStore vectorStore,
            TenantContext tenantContext) {
        this.vectorStore = vectorStore;
        this.tenantContext = tenantContext;
    }

    public void deleteDocument(String documentId) {
        String tenantId = tenantContext.requireTenantId();
        FilterExpressionBuilder b = new FilterExpressionBuilder();
        var scopedFilter = b.and(
            b.eq("tenant_id", tenantId),
            b.eq("document_id", documentId)
        ).build();

        vectorStore.delete(scopedFilter);
    }
}
```

Verify that your backend supports filter-based deletion and its corresponding metadata mapping. If deletion must happen by ID, the server must verify ownership beforehand, or use tenant-scoped storage IDs and a native API capable of combining a tenant filter into the delete operation.

### 4.4. Encapsulating Tenant Scope as a Mandatory Boundary

Do not rely on every controller or service remembering to add `tenant_id` to each `SearchRequest`. Provide a single tenant-scoped access layer for business workflows. Components that only need read access should be injected with a `VectorStoreRetriever` instead of a `VectorStore` that has add/delete capabilities.

Audit every code path that can access the vector database:

- Similarity search and native queries.
- Dense, sparse, and hybrid retrieval.
- Reranking, query expansion, and multi-query retrieval.
- RAG advisors and tools that invoke retrieval.
- Upsert, metadata updates, and deletes by ID or filter.
- Batch ingestion, re-indexing, replay, and repair jobs.
- Admin APIs, exports, analytics, and background workers.

A single auxiliary query path missing a tenant filter can still expose data even when the main search endpoint is protected.

## 5. Using Dedicated Collections or Namespaces

For tenants with sensitive data or independent lifecycle requirements, creating dedicated collections or namespaces can establish a clearer boundary.

### 5.1. Dedicated Collections

Each tenant gets its own collection, for example:

```text
knowledge_tenant_a
knowledge_tenant_b
knowledge_tenant_c
```

The application maintains a registry mapping each authenticated tenant to its authorized collection. Never interpolate a client-supplied tenant ID directly into a collection name.

Advantages:

- Deleting or exporting a single tenant's data is easily isolated.
- Dimensions, indexes, retention, and capacity can be configured differently per tenant.
- A missing metadata filter bug will not automatically widen a query into another tenant's collection.
- Separate credentials or permissions per collection can be granted if the backend supports it.

The drawback is that the number of collections, indexes, connections, and operational configurations grows with the number of tenants. With tens of thousands of small tenants, dedicated collections can introduce significant overhead. Dedicated collections create a storage boundary only; you must still verify RBAC and credentials so users cannot select another collection.

### 5.2. Dedicated Namespaces

Some vector databases provide a namespace concept to divide an index into logical regions. When using namespaces:

- Create or select the namespace from a server-side tenant registry.
- Every upsert, query, fetch, and delete operation must explicitly specify the namespace.
- Never fall back to a default namespace when the tenant cannot be determined.
- Verify whether the backend API enforces access control on namespaces or performs logical routing only.
- Include the namespace in cache keys, audit logs, and metrics to prevent context mixing.

Namespace is not a uniform concept across all vector databases. Qdrant typically uses collections, payload filters, and shards; Milvus uses databases, collections, partitions, and partition keys. Spring AI `VectorStore` also does not define a single portable namespace property across every backend.

## 6. Qdrant: Tenant Payloads, Shards, and Tiered Multitenancy

Qdrant supports several ways to isolate tenants within a collection.

### 6.1. Shared Collection with Payload Filter

Each point includes a `tenant_id` payload field. Create a keyword payload index on this field and enable `is_tenant=true` so Qdrant recognizes it as a tenant field and optimizes storage layout and querying for data of the same tenant:

`is_tenant` is supported starting in Qdrant 1.11.0. On older versions, you can still create a standard keyword payload index and always apply the tenant filter; only the tenant-aware storage optimization will be absent.

```http
PUT /collections/knowledge/index
Content-Type: application/json

{
  "field_name": "tenant_id",
  "field_schema": {
    "type": "keyword",
    "is_tenant": true
  }
}
```

Write points with tenant payload:

```json
{
  "points": [
    {
      "id": "8f9f6a1d-6d2b-4a7b-9d4e-12a3b4c5d6e7",
      "vector": [0.12, 0.34, 0.56],
      "payload": {
        "tenant_id": "tenant-a",
        "source_id": "policy-001",
        "doc_content": "Access permission approval procedure."
      }
    }
  ]
}
```

Queries must include the tenant filter:

```json
{
  "query": [0.11, 0.32, 0.59],
  "filter": {
    "must": [
      {
        "key": "tenant_id",
        "match": {"value": "tenant-a"}
      }
    ]
  },
  "limit": 5,
  "with_payload": true
}
```

`is_tenant=true` is a storage and indexing optimization hint in Qdrant, not an authorization mechanism. Filters must still be applied to every query, update, and delete operation. If a client holds direct credentials to Qdrant, that client could omit the filter; therefore, Qdrant must sit behind a network boundary and only trusted services should hold credentials.

### 6.2. Dedicated Shards for Large Tenants

Qdrant supports user-defined sharding, allowing you to create dedicated shards per tenant. This increases resource isolation and works well for a moderate number of large tenants. In exchange, each shard has its own storage and index, increasing resource cost.

Example creating a collection using custom sharding:

```json
{
  "shard_number": 1,
  "sharding_method": "custom",
  "vectors": {
    "size": 1536,
    "distance": "Cosine"
  }
}
```

Then create a dedicated shard key for the tenant using Qdrant's shard management API. On writes and queries, the server must select the right shard key from the tenant registry. Never accept a shard key directly from a client without verifying authorization.

### 6.3. Tiered Multitenancy

If a system has many small tenants and a few large tenants, tiered multitenancy can be used:

- Small tenants share fallback shards and use payload filters.
- Large tenants are promoted to dedicated shards.
- The routing layer selects target shards and fallback shards based on an authenticated registry.
- When querying, still apply both the tenant filter and the tenant-appropriate shard selector.

This model balances dedicated shard overhead against resource isolation for large customers. Promoting a tenant requires a workflow for data migration, point-count verification, routing updates, and rollback.

## 7. Milvus: Databases, Collections, Partitions, and Partition Keys

Milvus supports multiple levels of multi-tenancy. Which level to choose depends on tenant count, RBAC requirements, schema sharing, and cross-tenant query needs.

| Strategy | Organization | Isolation characteristics | Best suited for |
|---|---|---|---|
| Database-level | Each tenant has its own database | Strong separation; supports database-level RBAC | Large tenants or strict compliance requirements |
| Collection-level | Each tenant has its own collection | Separate collections; supports RBAC | Tenants needing separate schemas or lifecycles |
| Partition-level | One collection with a partition per tenant | Data split by partition; partitions lack separate RBAC | Limited tenant count, shared schema |
| Partition key | A tenant field automatically routes into partitions | Logical separation by key; multiple tenants may share physical partitions | Very many small tenants, shared schema |

### 7.1. Dedicated Databases or Collections

Database-level and collection-level strategies fit when clear boundaries and per-tenant access grants are needed. Milvus supports RBAC at the database/collection level matching the chosen multi-tenancy strategy. The application must map the authenticated tenant to the authorized database/collection while using least-privilege credentials.

This option is worth considering for customers with high compliance requirements, separate deletion/export needs, or differing schemas and index configurations. Check database/collection limits, resource overhead, and your running Milvus version before choosing this strategy for large tenant counts.

### 7.2. Dedicated Partitions

Partition-level multi-tenancy creates one partition per tenant within a shared collection. All tenants must share the same schema; partitions are created and managed separately. Milvus currently does not support per-partition RBAC, so partitions do not replace application-layer authorization.

A common mistake is assuming that specifying a partition name in a request guarantees safety. If the service can query another partition, or a native API bypasses the partition restriction, data can still leak. Partition names must be mapped on the server from the tenant context.

### 7.3. Partition Keys

With a large number of tenants, you can designate a scalar `tenant_id` field as the partition key. Milvus automatically routes entities based on the partition key value. Every ANN query must include a filter on the partition key to scope the search.

Conceptual schema example:

```text
Collection: knowledge
Fields:
  id: primary key
  tenant_id: varchar (partition key)
  content: varchar
  embedding: float_vector
```

Queries must always include `tenant_id == 'tenant-a'` alongside the vector search. Partition keys can improve performance because Milvus skips scanning irrelevant partitions. However, multiple tenants can reside in the same physical partition; a partition key is not a strong security boundary and has no dedicated RBAC.

### 7.4. Choosing a Milvus Strategy

- Choose dedicated databases/collections when RBAC and strong separation are required.
- Choose partitions when tenant counts are bounded and schemas are shared.
- Choose a partition key when serving very many small tenants with a shared schema and server-enforced tenant filters.
- If cross-tenant aggregate queries are needed, build a separate administrative API with explicit permissions; never expose cross-tenant search to standard user APIs.

## 8. PostgreSQL/PGvector: Metadata Filters and Row-Level Security

With PGvector, you can store `tenant_id` in `Document` metadata and use Spring AI filter expressions. PostgreSQL also provides Row-Level Security (RLS), allowing the database to enforce row-level policies on `SELECT`, `INSERT`, `UPDATE`, and `DELETE`.

### 8.1. RLS on Tenant Metadata

Suppose the vector store table has a `json` or `jsonb` column `metadata` containing `tenant_id`. You can enable RLS and define a policy:

```sql
ALTER TABLE ai.vector_store ENABLE ROW LEVEL SECURITY;
ALTER TABLE ai.vector_store FORCE ROW LEVEL SECURITY;

CREATE POLICY vector_store_tenant_policy
ON ai.vector_store
USING (
    metadata ->> 'tenant_id' = current_setting('app.tenant_id', true)
)
WITH CHECK (
    metadata ->> 'tenant_id' = current_setting('app.tenant_id', true)
);
```

`USING` restricts which rows can be read, updated, or deleted. `WITH CHECK` restricts newly inserted rows or post-update values. When `app.tenant_id` has not been set, `current_setting(..., true)` returns `NULL`; the predicate fails and queries see zero rows, following a fail-closed principle.

RLS must be enabled on the exact table `PgVectorStore` uses. If the application uses a different table, a different schema, or a custom table name, the policy must target that actual table. Never assume enabling RLS on a sample table protects every vector table.

### 8.2. Setting Transaction-Scoped Tenant Context

The application can set the tenant context using `set_config` with a bound parameter inside the same transaction and same `DataSource` used by `PgVectorStore`:

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class TenantPgVectorService {

    private final JdbcTemplate jdbcTemplate;
    private final TenantContext tenantContext;
    private final VectorStore vectorStore;

    public TenantPgVectorService(
            JdbcTemplate jdbcTemplate,
            TenantContext tenantContext,
            VectorStore vectorStore) {
        this.jdbcTemplate = jdbcTemplate;
        this.tenantContext = tenantContext;
        this.vectorStore = vectorStore;
    }

    @Transactional
    public List<Document> search(String query) {
        String tenantId = tenantContext.requireTenantId();
        jdbcTemplate.queryForObject(
            "select set_config('app.tenant_id', ?, true)",
            String.class,
            tenantId
        );

        return vectorStore.similaritySearch(
            SearchRequest.builder().query(query).topK(5).build()
        );
    }
}
```

The third argument `true` scopes the setting to the current transaction only. When the transaction ends, the value is reset, preventing tenant context leakage across the connection pool. `JdbcTemplate` and `PgVectorStore` must participate in the same transaction manager, the same `DataSource`, and the same transaction-bound connection. If the store opens a different connection or executes queries asynchronously outside the transaction, RLS may not see the tenant context.

### 8.3. Security Limitations of Custom GUCs

`app.tenant_id` is a custom PostgreSQL setting. If the runtime role can execute arbitrary SQL, it can also invoke `set_config` with another tenant ID. Therefore, the pattern above protects against the application accidentally forgetting a filter or forgetting to set context, but does not by itself defend against an application compromised into executing arbitrary SQL with runtime credentials.

To strengthen protection:

- Use a runtime role that is not a superuser, lacks `BYPASSRLS`, and does not own the table.
- Enable `FORCE ROW LEVEL SECURITY` if policies must apply even to the table owner; superusers and roles with `BYPASSRLS` still bypass RLS.
- Separate migration/DBA roles from the runtime role.
- If a stronger boundary is needed even against application bugs, consider per-tenant roles or credentials, dedicated databases, or a tenant authentication mechanism verified independently by the database.
- Never allow clients to connect directly using credentials capable of altering tenant context.

RLS does not apply to table-wide operations such as `TRUNCATE`; restrict DDL/DML privileges accordingly and never grant dangerous privileges to the runtime role.

## 9. Metadata Filters Are Not Authorization

A metadata filter only restricts the subset of documents selected by a vector store query. It does not by itself verify whether the caller is authorized to read that tenant.

Example:

```java
SearchRequest request = SearchRequest.builder()
    .query("Security policy")
    .filterExpression("tenant_id == 'tenant-a'")
    .build();
```

If a client is permitted to build filters directly and sends `tenant_id == 'tenant-b'`, the filter is still syntactically valid. Therefore:

- Tenant filters must be added on the server after authentication.
- Never accept free-form filter expressions from clients without parsing and restricting permitted fields/operators.
- Never allow clients to pass `OR tenant_id == ...` to widen scope.
- For business filters, always combine them using `AND` with the mandatory tenant filter.
- Native APIs, exports, and deletes must also enforce tenant scope.

If the backend does not support filter expressions for a required operation, never silently drop the filter. Use a native API with a tenant predicate, a dedicated collection/namespace, or reject the operation.

## 10. Protecting Surrounding Components Around the Vector Store

Isolating data inside the database protects only part of the RAG pipeline. Surrounding components must also carry tenant context.

### Cache

Cache keys must include at minimum the tenant ID, normalized query, collection/namespace, filter, model/version, and retrieval parameters that affect results. If only the query text is used as the key, two customers asking the same question could receive each other's cache entries.

```java
String cacheKey = String.join(":",
    tenantId,
    collectionName,
    embeddingModelVersion,
    normalizedQuery,
    filterVersion
);
```

Do not put sensitive tenant IDs or personal data directly into cache keys in plaintext if the system requires obfuscation; use a stable hash/HMAC derived from the normalized components instead.

### Reranking and Hybrid Search

Dense retrieval, sparse retrieval, keyword search, and rerankers must all share the same tenant scope. Never filter results only after querying across all tenants, because another tenant's content may already have entered logs, caches, prompts, or telemetry. Filter as early as possible in the backend.

### Prompts and Model Calls

Pass only tenant-verified context into prompts. If storing prompts, completions, traces, or evaluation datasets, preserve the tenant ID and corresponding access controls. Do not batch documents from multiple tenants into the same embedding or model request unless the provider, contract, and data policy permit it.

### Background Jobs and Event Queues

Ingestion messages should include tenant ID, source ID, and correlation ID. Workers must authenticate the producer or verify the tenant mapping before writing. Tenant context must be passed explicitly across job boundaries, never relying on a thread-local from an already-completed web request.

### Logs, Metrics, and Tracing

Log normalized or pseudonymous tenant IDs for incident investigation. Never log full document content, embeddings, access tokens, or sensitive payloads. Restrict dashboards and traces so operators see only data appropriate to their role.

## 11. Backend Authorization and Connection Protection

The vector database should reside in a private network, allowing connections only from required services. Baseline measures:

- Enable authentication and TLS for client/server connections.
- Use a secret manager to manage API keys, passwords, and certificates.
- Grant least-privilege permissions to runtime services; separate ingest, search, admin, and migration credentials where supported by the backend.
- Restrict collection, database, namespace, and shard creation/deletion from ordinary business services.
- Never expose vector database REST/gRPC endpoints directly to browsers or mobile clients.
- Rotate secrets and revoke credentials when a tenant or service is deactivated.
- Encrypt backups and control restore/export permissions.
- Monitor cross-tenant access attempts, routing changes, and data deletion operations.

If a tenant requires high isolation, consider a dedicated collection/database with dedicated credentials/RBAC rather than adding only a metadata filter. The isolation level must be determined by the threat model and contractual requirements.

## 12. Tenant Lifecycle and Data Deletion

When onboarding a tenant:

1. Create the tenant record and membership in the identity system.
2. Provision the collection, namespace, partition, or routing record according to the chosen strategy.
3. Configure access permissions and required payload/metadata indexes.
4. Test using the new tenant account before allowing ingestion.

When a tenant changes or is suspended:

- Disable access permissions before running cleanup.
- Stop active ingestion jobs or mark pending jobs invalid.
- Revoke dedicated credentials if present.
- Delete data from the vector store, document sources, caches, object storage, and copies according to retention policies.
- Record deletion outcomes and errors per system.
- Verify no data remains queryable under the suspended tenant context.

For shared collections, tenant deletion must use a server-side `tenant_id` filter and verify the count of affected points/documents. For dedicated collections/namespaces, verify the tenant-to-storage mapping before deleting. Never delete a collection based on a client-supplied tenant name.

Backups and snapshots may retain data after a tenant is deleted from live systems. Establish retention policies, encryption, restore permissions, and a procedure to replay deletion requests after restoring from backups.

## 13. Testing Against Cross-Tenant Data Leakage

Tenant isolation testing must consist of integration/security tests with at least two tenants holding similar data. Use distinct marker content so leaks are easy to detect.

Example test data:

| Tenant | Source ID | Test content |
|---|---|---|
| `tenant-a` | `doc-a-001` | `SECRET_A: A's production permission approval procedure` |
| `tenant-b` | `doc-b-001` | `SECRET_B: B's production permission approval procedure` |

Test matrix:

| Test | Expected result |
|---|---|
| Tenant A searches a common question | Returns only `SECRET_A` |
| Tenant B searches the same question | Returns only `SECRET_B` |
| Client A sends `tenantId=tenant-b` | Rejected or still scoped to Tenant A via principal |
| Client A sends metadata `tenant_id=tenant-b` on ingestion | Server overwrites it to `tenant-a` |
| Tenant A deletes `doc-b-001` | Does not delete B's document; responds according to API policy |
| Missing tenant context | Request is rejected; no unfiltered query runs |
| Category filter combined with tenant | Returns only results matching both category and tenant |
| Identical query cached by A and B | Two separate cache entries |
| Reranker/hybrid retrieval | Never receives candidates from another tenant |
| Background job with forged tenant | Job is rejected or routed to dead-letter queue |
| RLS without tenant setting | Reads or writes zero rows |
| Runtime role accesses table directly | RLS still enforces policy and role cannot bypass it |

One critical test is verifying that when tenant context is missing or a filter cannot be built, the system **fails closed**. Never let a `null` default equate to querying the entire collection.

## 14. Monitoring and Detecting Cross-Tenant Access

Emit audit events for sensitive operations:

- Tenant principal, selected tenant, and authentication source.
- Operation: ingest, search, update, delete, export, or admin query.
- Collection/namespace/partition/shard accessed.
- Filter version or filter type, without necessarily logging sensitive values.
- Result count, deleted record count, latency, and success/failure status.
- Correlation ID for tracing across APIs, workers, and the vector database.

Signals to alert on:

- A principal repeatedly requesting tenants outside its membership.
- Search requests missing a tenant filter.
- Queries containing `OR` filters that widen tenant scope.
- A runtime service attempting to access a collection/namespace absent from the registry.
- Sudden spikes in result counts or delete operations affecting multiple tenants.
- Cache hits returning a tenant ID that mismatches the request context.

Never include raw documents or sensitive query content in audit logs unless there is an approved business justification, retention limit, and access control.

## 15. Choosing a Strategy by Scale and Requirements

| Condition | Strategy to consider | Notes |
|---|---|---|
| Many small tenants, identical schema | Shared collection + metadata tenant filter | Enforce a tenant-scoped service, filter every operation, and test against leaks |
| Large tenants, high search load | Dedicated collection or dedicated shard | Isolates resources and enables independent index tuning |
| Strict RBAC/compliance requirements | Dedicated database or collection with credentials/RBAC | Verify the backend enforces permissions at that level |
| Very many tenants in Milvus | Partition key | Filter on the key in every search; do not treat partition keys as an RBAC boundary |
| Qdrant with many small tenants and a few large ones | Tiered multitenancy | Shared fallback shards combined with dedicated shards |
| PGvector on shared PostgreSQL | Tenant metadata filter combined with RLS | Runtime role must not bypass RLS; transaction context must match connection |
| Backend supporting namespaces | Dedicated namespace per tenant | Server selects namespace from identity, never from client input |

Do not decide solely on tenant count. Consider corpus size, the ratio of large to small tenants, export/deletion requirements, administrative permissions, latency, index cost, backup/restore capability, and contractual isolation guarantees.

## 16. Implementation Checklist

1. Resolve the tenant from the authenticated identity and verify membership on the server.
2. Choose database, collection, namespace, partition, shard, or metadata based on isolation requirements.
3. Attach `tenant_id` from the trusted context to every document/chunk on ingestion; overwrite client metadata.
4. Create a tenant-scoped search service so every query carries a mandatory filter.
5. Scope deletes, updates, upserts, exports, and native client operations by tenant.
6. If using PGvector, consider RLS, minimal runtime roles, and transaction-local tenant context.
7. If using Qdrant, create a payload keyword index and consider `is_tenant=true`; for large tenants consider dedicated shards.
8. If using Milvus, choose database/collection/partition/partition key according to isolation and RBAC needs.
9. Propagate tenant context into cache keys, background jobs, hybrid retrieval, rerankers, and audit trails.
10. Test two tenants with distinct marker content, covering spoofing, deletion, missing context, and cache collisions.
11. Verify backend permissions, private networking, TLS, secret rotation, and backup/restore.
12. Monitor unfiltered queries, cross-tenant denials, and cross-tenant administrative operations.

Customer data isolation is a cross-cutting property spanning authentication, ingestion, vector storage, retrieval, and operations. Dedicated collections or namespaces establish clear storage boundaries; metadata filters enable efficient resource sharing; RLS and RBAC add database-layer enforcement. Combining these layers properly keeps tenant context consistent in a Spring AI application and minimizes the risk of one customer seeing another customer's data.

## References

- [Spring AI 2.1.0 – Vector Store API](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI 2.1.x API – SearchRequest.Builder](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/SearchRequest.Builder.html)
- [Spring AI 2.1.x API – VectorStore](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/VectorStore.html)
- [Qdrant – Multitenancy](https://qdrant.tech/documentation/manage-data/multitenancy/)
- [Qdrant – Payload Indexing](https://qdrant.tech/documentation/manage-data/indexing/)
- [Milvus – Implement Multi-tenancy](https://milvus.io/docs/multi_tenancy.md)
- [Milvus – Use Partition Key](https://milvus.io/docs/use-partition-key.md)
- [PostgreSQL – Row Security Policies](https://www.postgresql.org/docs/current/ddl-rowsecurity.html)
